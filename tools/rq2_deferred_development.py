"""Paired R002 development experiment on the existing 20 Spring source schedules."""

from collections import Counter, defaultdict
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.models.event import CanonicalTimetable, FieldState
from backend.reconstruction.constraints import feasible, minutes, timetable_findings, values
from backend.reconstruction.decoder import Budget, SearchIncomplete, _options, decode
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.spring2026_execution import project_event
from backend.research.spring2026_venue import bind_matcher
from tools.rq23_development_inputs import (
    BASE, DEVELOPMENT_CATALOG, DEV, FROZEN_AXES, HISTORICAL, OLD, PHASE2, PRIVATE, PUBLIC, ROOT,
    development_protocol, native_graph, read, ref, save, spring_inputs,
)
from tools.spring2026_corrected_execution import matcher


METHODS = {'P1': 'constrained', 'B3': 'unconstrained'}


def shared_options(graph, settings, gold_fields):
    choices = []
    for group in graph.groups:
        try:
            options = _options(group, graph, settings, Budget(settings, time.monotonic, time.monotonic()))
        except SearchIncomplete:
            return None
        for selection, _, _, tie in options:
            if selection is None or not feasible(timetable_findings([(group, selection)], graph), 'unconstrained'):
                continue
            content = values(selection)
            fields = {name: ((content.get('course_code') or content.get('course_name'))
                             if field == 'course_identity' else content.get(field))
                      for name, field in gold_fields.items()}
            choices.append((group.group_id, tie, fields))
    return choices


def viable_references(graph, settings, refs, projection, scorer):
    options = shared_options(graph, settings, projection['gold_fields'])
    if options is None:
        return None
    required = (*projection['mandatory'], *projection['conditional'])
    return sorted(
        reference['id'] for reference in refs
        if any(all(reference['fields'][name]['state'] == 'UNKNOWN'
                   or (scorer.equal(fields[name], reference['fields'][name]['value'])
                       if reference['fields'][name]['state'] == 'PRESENT' else not scorer.present(fields[name]))
                   for name in required) for _, _, fields in options)
    )


def ffpr(predictions, references):
    def busy(fields):
        return int(fields['weekday']), minutes(fields['start']), minutes(fields['end'])

    pred = [busy(row['fields']) for row in predictions
            if all(row['fields'].get(f) for f in ('weekday', 'start', 'end'))]
    ref = [busy({name: row['fields'][name]['value'] for name in ('weekday', 'start', 'end')})
           for row in references]
    false_free = predicted_free = 0
    for day in range(1, 6):
        day_pred = [(a, b) for d, a, b in pred if d == day and a < b]
        day_ref = [(a, b) for d, a, b in ref if d == day]
        for start in range(480, 1021, 15):
            end = start + 60
            if not any(max(start, a - 15) < min(end, b + 15) for a, b in day_pred):
                predicted_free += 1
                false_free += any(max(start, a - 15) < min(end, b + 15) for a, b in day_ref)
    return false_free, predicted_free


def measure(graph, settings, scope, refs, projection, scorer):
    outputs = {name: decode(graph, settings, mode, include_candidate_groups=True) for name, mode in METHODS.items()}
    canonical = [outputs[name]['canonical_output'] for name in METHODS]
    if any(value is None for value in canonical):
        raise ValueError('PAIRED_DECODER_EXECUTION_ABORTED')
    p1, b3 = canonical
    def search_signature(run):
        return [{k: component[k] for k in ('group_ids', 'status', 'reason', 'assignments_visited', 'operations')}
                for component in run['components']]

    parity = (all(p1[key] == b3[key] for key in ('candidate_graph_digest', 'base_score_digest'))
              and search_signature(p1) == search_signature(b3))
    if not parity:
        raise ValueError('PAIRED_DECODER_PARITY_FAILED')
    reference_ids = viable_references(graph, settings, refs, projection, scorer)
    unknown_venues = {row['id'] for row in refs if row['fields']['location']['state'] == 'UNKNOWN'}
    evaluate = bind_matcher(scorer, unknown_venues) if unknown_venues else scorer.evaluate
    summary = {'parity': parity, 'graph_digest': p1['candidate_graph_digest'],
               'base_score_digest': p1['base_score_digest'], 'search': search_signature(p1),
               'mention_groups': len(graph.groups), 'viable_reference_ids': reference_ids,
               'multi_clock_groups': sum(
                   any(sum(n.state == FieldState.PRESENT for n in g.domains[field]) > 1
                       for field in ('start_time', 'end_time')) for g in graph.groups)}
    for method, output in outputs.items():
        run = output['canonical_output']
        events = CanonicalTimetable.model_validate(run['packet']).events
        predictions = [project_event(event, scope, projection['gold_fields']) for event in events]
        score = evaluate(predictions, refs, projection['mandatory'], projection['conditional'])
        hard = Counter(trace.code for event in events for trace in event.validation.traces
                       if trace.severity == 'HARD' and trace.passed is False)
        unknown = Counter(trace.code for event in events for trace in event.validation.traces
                          if trace.severity == 'HARD' and trace.passed is None)
        summary[method] = {
            'metrics': score['exact_event'], 'exact_pairs': score['exact_pairs'],
            'violating_events': sum(any(t.passed is False and t.severity == 'HARD'
                                        for t in event.validation.traces) for event in events),
            'hard_rules': dict(hard), 'unknown_hard_rules': dict(unknown),
            'duplicates': sum(f['rule_id'] == 'DUPLICATE_DIAGNOSTIC' and f['passed'] is False
                              for f in run['findings']),
            'emitted': len(events), 'status': run['status'],
            'ffpr': ffpr(predictions, refs),
        }
    left = {ref_id for _, ref_id in summary['P1']['exact_pairs']}
    right = {ref_id for _, ref_id in summary['B3']['exact_pairs']}
    summary['gross_loss_trace'] = [
        {'reference_id': ref_id, 'B3_exact_candidate_id': candidate_id,
         'reason': 'Exact B3 assignment displaced with the registered constraint switches applied.'}
        for candidate_id, ref_id in summary['B3']['exact_pairs'] if ref_id in right - left
    ] if all(run['status'] == 'COMPLETE_FINITE_SEARCH' for run in canonical) else None
    return summary


def aggregate(rows, scorer):
    groups = sorted({row['dependency_group'] for row in rows})
    by_group = defaultdict(list)
    for row in rows:
        by_group[row['dependency_group']].append(row)
    indices = np.random.Generator(np.random.PCG64(20260905)).integers(0, len(groups), (10000, len(groups)))
    result, recalls = {}, {}
    n = sum(r['mention_groups'] for r in rows)
    for method in METHODS:
        counts = np.array([[sum(row[method]['metrics'][metric] for row in by_group[g])
                            for metric in ('tp', 'fp', 'fn')] for g in groups])
        tp, fp, fn = counts[indices].sum(axis=1).T
        recalls[method] = np.divide(tp, tp + fn, out=np.full(len(indices), np.nan), where=tp + fn != 0)
        violations = sum(row[method]['violating_events'] for row in rows)
        emitted = sum(row[method]['emitted'] for row in rows)
        ff, pf = (sum(row[method]['ffpr'][i] for row in rows) for i in range(2))
        hard, unknown = Counter(), Counter()
        for row in rows:
            hard.update(row[method]['hard_rules'])
            unknown.update(row[method]['unknown_hard_rules'])
        result[method] = {
            **scorer.rates(*(int(n) for n in counts.sum(axis=0))), 'violations': violations, 'emitted': emitted,
            'CVR': violations / emitted if emitted else None, 'hard_rules': dict(hard),
            'unknown_hard_rules': dict(unknown), 'duplicates': sum(row[method]['duplicates'] for row in rows),
            'coverage': emitted / n if n else None,
            'FFPR': {'false_free': ff, 'predicted_free': pf, 'rate': ff / pf if pf else None},
        }
    complete = all(row['gross_loss_trace'] is not None and row['viable_reference_ids'] is not None for row in rows)
    viable = sum(len(r['viable_reference_ids']) for r in rows) if complete else None
    lost = sum(len(r['gross_loss_trace']) for r in rows) if complete else None
    lo = float(np.nanquantile(recalls['P1'] - recalls['B3'], .05))
    p1, b3 = (result[mode] for mode in METHODS)
    precision_gap = b3['precision'] - p1['precision'] if None not in (b3['precision'], p1['precision']) else None
    f1_gap = b3['f1'] - p1['f1'] if None not in (b3['f1'], p1['f1']) else None
    guards = {
        'strict_CVR_improvement': None not in (p1['CVR'], b3['CVR']) and p1['CVR'] < b3['CVR'],
        'recall_lower_bound': lo >= -.02, 'group_coverage': p1['coverage'] is not None and p1['coverage'] >= .95,
        'precision_loss_guard': precision_gap is not None and precision_gap <= .02,
        'f1_loss_guard': f1_gap is not None and f1_gap <= .02,
        'gross_constraint_loss_guard': bool(viable) and lost / viable <= .02,
        'FFPR_development_diagnostic': None not in (p1['FFPR']['rate'], b3['FFPR']['rate'])
                                       and p1['FFPR']['rate'] <= b3['FFPR']['rate'],
        'FFPR_registered_held_out': 'NOT_RUN_NO_ELIGIBLE_SEAL',
    }
    return {'methods': result, 'total_mention_groups': n, 'dependency_groups': len(groups),
            'multi_clock_groups': sum(r['multi_clock_groups'] for r in rows),
            'recall_lower_bound': lo, 'precision_gap_B3_minus_P1': precision_gap, 'f1_gap_B3_minus_P1': f1_gap,
            'viable_references': viable, 'gross_constraint_losses': lost, 'criteria': guards,
            'complete_search_pages': sum(row['gross_loss_trace'] is not None for row in rows)}


def main():
    frames, (settings, _), projection = spring_inputs()
    scorer = matcher()
    development_only = {
        row['page_id']: row['dependency_group'] for row in read(DEVELOPMENT_CATALOG)['pages']
        if row['partition'] == 'development'
    }
    if set(development_only) != {path.stem for path in frames}:
        raise ValueError('DEVELOPMENT_PARTITION_MISMATCH')
    files = [*frames, DEVELOPMENT_CATALOG, DEV / 'reference_projection.json', BASE / 'd5_runtime_cached_v2.json',
             DEV.parent / 'strict_matcher.py', Path(__file__), Path(__file__).with_name('rq23_development_inputs.py'),
             ROOT / 'config/m4_constraint_registry.json']
    files.extend((OLD / p.stem / 'fused_readings.json') for p in frames)
    files.extend((PHASE2 / 'native_v2' / (p.stem + '.json')) for p in frames)
    for name in ('research/stacked_grid_ocr.py', 'research/deferred_axis.py', 'layout/clock_axis.py',
                 'research/native_source.py', 'reconstruction/decoder.py', 'reconstruction/constraints.py',
                 'reconstruction/scoring.py', 'research/spring2026_controlled_occurrence.py',
                 'research/spring2026_venue.py'):
        files.append(ROOT / 'backend' / name)
    protocol = development_protocol('rq2_v2', files, {
        'fixed_axes': FROZEN_AXES, 'pages': len(frames), 'bootstrap_seed': 20260905,
        'conditions': ['historical resolved-axis shared input', 'shared measured raw clock boundary domains'],
        'FFPR_scope': 'Same 20 development schedules, source-local controlled week; diagnostic only.',
        'decoder_switches': 'B3 disables T01/R01/C01 and timetable-dependent P01/P02 only.',
        'reference_mask': 'Reuse the same two authorised UNKNOWN venue fields as Phase 2.',
    })
    rows = {label: [] for label in ('resolved_axis', 'deferred_domains')}
    for path in frames:
        page, frame = path.stem, read(path)
        refs = [row for row in projection['rows'] if row['scope']['page_id'] == page]
        for label in rows:
            graph, _, _ = native_graph(frame, page, settings, defer_clock=label == 'deferred_domains')
            graph = contextualize_graph(graph, frame['controlled_occurrence'])
            result = measure(graph, settings, frame['scope'], refs, projection, scorer)
            rows[label].append({'page': page, 'dependency_group': development_only[page], **result})
            print(label, page, tuple((result[m]['emitted'], result[m]['violating_events']) for m in METHODS),
                  flush=True)
    save(PRIVATE / 'rq2_page_traces.json', rows)
    save(PUBLIC / 'rq2_results.json', {
        'scope': 'PAIRED_DEVELOPMENT_ONLY', 'protocol': ref(protocol), 'formal_H2': 'NOT_RUN_NO_ELIGIBLE_SEAL',
        'results': {label: aggregate(records, scorer) for label, records in rows.items()},
        'historical_gate': ref(HISTORICAL / 'R002_FFPR_v1/h2_gate_final.json'),
    })


if __name__ == '__main__':
    main()
