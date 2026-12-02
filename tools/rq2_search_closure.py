"""One development-only matched search run on the previous 20-page RQ2 frame."""

from collections import Counter
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.reconstruction.constraints import ABLATED, timetable_findings
from backend.reconstruction.models import digest
from backend.research.matched_search import decode_matched
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.spring2026_execution import project_event
from backend.research.spring2026_venue import bind_matcher
from tools.rq2_deferred_development import METHODS, aggregate, ffpr
from tools.rq23_development_inputs import (
    FROZEN_AXES, PRIVATE as PREVIOUS_PRIVATE, PUBLIC as PREVIOUS_PUBLIC, ROOT, native_graph, read, ref, save, sha,
    spring_inputs,
)
from tools.spring2026_corrected_execution import matcher


OUTPUT = ROOT / 'outputs/RQ23_Research_Closure_20261201'
PRIVATE = ROOT / 'data/private_review/RQ23_Research_Closure_20261201'


def _failing_rules(findings, group_ids):
    return sorted({finding.rule_id for finding in findings if finding.rule_id in ABLATED
                   and (finding.passed is False or finding.rule_id == 'R01' and finding.passed is None)
                   and group_ids.intersection(finding.group_ids)})


def _loss_trace(graph, result, previous_viable, summaries):
    p1, b3 = (result.arms[mode] for mode in METHODS.values())
    exact_p1 = {reference for _, reference in summaries['P1']['exact_pairs']}
    b3_choices = {group.group_id: (group, choice) for group, choice in b3.assignments}
    traces = []
    for candidate_id, reference in summaries['B3']['exact_pairs']:
        if reference in exact_p1:
            continue
        if reference not in previous_viable:
            raise ValueError('EXACT_MATCH_MISSING_FROM_SHARED_VIABILITY')
        group_id = b3.groups[candidate_id]
        groups = set(next(row['group_ids'] for row in result.components if group_id in row['group_ids']))
        group, choice = b3_choices[group_id]
        p1_choices = [(g, c) for g, c in p1.assignments if g.group_id != group_id and g.group_id in groups]
        substitute = [(g, c.selected) for g, c in p1_choices if c.selected is not None]
        substitute.append((group, choice.selected))
        old_p1 = next((c for g, c in p1.assignments if g.group_id == group_id), None)
        traces.append({
            'reference_id': reference,
            'shared_group_id': group_id,
            'B3_exact_candidate_id': candidate_id,
            'P1_replacement_rules': _failing_rules(
                [*choice.findings, *timetable_findings(substitute, graph)], {group_id}),
            'B3_component_hard_rules': _failing_rules(b3.findings, groups),
            'P1_objective_change_if_substituted': choice.scores[0] - old_p1.scores[0] if old_p1 else None,
        })
    return traces


def _evaluate(graph, settings, scope, refs, previous, projection, scorer):
    if digest(graph.model_dump(mode='json')) != previous['graph_digest']:
        raise ValueError('SHARED_CANDIDATE_GRAPH_CHANGED')
    result = decode_matched(graph, settings)
    if result.status == 'EXECUTION_ABORTED':
        raise ValueError('MATCHED_SEARCH_WATCHDOG')
    viable = previous['viable_reference_ids']
    if viable is None or not set(viable) <= {row['id'] for row in refs}:
        raise ValueError('SHARED_VIABILITY_RECORD_MISSING')
    summary = {'graph_digest': result.graph_digest, 'base_score_digest': result.base_score_digest,
               'search': result.components, 'mention_groups': len(graph.groups),
               'viable_reference_ids': viable, 'multi_clock_groups': previous['multi_clock_groups'],
               'elapsed_seconds_both_arms': result.elapsed_seconds}
    unknown = {row['id'] for row in refs if row['fields']['location']['state'] == 'UNKNOWN'}
    evaluate = bind_matcher(scorer, unknown) if unknown else scorer.evaluate
    for method, mode in METHODS.items():
        arm = result.arms[mode]
        predictions = [project_event(event, scope, projection['gold_fields']) for event in arm.events]
        scored = evaluate(predictions, refs, projection['mandatory'], projection['conditional'])
        hard = Counter(t.code for e in arm.events for t in e.validation.traces
                       if t.severity == 'HARD' and t.passed is False)
        unknown_hard = Counter(t.code for e in arm.events for t in e.validation.traces
                               if t.severity == 'HARD' and t.passed is None)
        summary[method] = {
            'metrics': scored['exact_event'], 'exact_pairs': scored['exact_pairs'],
            'violating_events': sum(any(t.severity == 'HARD' and t.passed is False for t in event.validation.traces)
                                    for event in arm.events),
            'hard_rules': dict(hard), 'unknown_hard_rules': dict(unknown_hard),
            'duplicates': sum(f.rule_id == 'DUPLICATE_DIAGNOSTIC' and f.passed is False for f in arm.findings),
            'emitted': len(arm.events), 'status': result.status, 'ffpr': ffpr(predictions, refs),
            'objective_units': arm.objective_units,
        }
    prior_complete = previous['gross_loss_trace'] is not None
    if prior_complete:
        fields = ('metrics', 'exact_pairs', 'violating_events', 'hard_rules', 'unknown_hard_rules',
                  'duplicates', 'emitted', 'status', 'ffpr')
        if result.base_score_digest != previous['base_score_digest'] or any(
            digest(summary[m][field]) != digest(previous[m][field]) for m in METHODS for field in fields
        ):
            raise ValueError('PREVIOUSLY_COMPLETE_SEARCH_RESULT_CHANGED')
    summary['prior_complete_conformance'] = prior_complete
    summary['gross_loss_trace'] = (_loss_trace(graph, result, set(viable), summary)
                                   if result.status == 'COMPLETE_FINITE_SEARCH' else None)
    return summary


def _summary_intervals(rows, previous):
    groups = sorted({row['dependency_group'] for row in rows})
    indices = np.random.Generator(np.random.PCG64(20260905)).integers(0, len(groups), (10000, len(groups)))

    def pool(frame, get_counts):
        by_group = [np.sum([get_counts(row) for row in frame if row['dependency_group'] == group], axis=0)
                    for group in groups]
        return np.array(by_group)[indices].sum(axis=1).T

    def divide(a, b):
        return np.divide(a, b, out=np.full(len(a), np.nan), where=b != 0)

    method_draws = {}
    for method in METHODS:
        def counts(row):
            arm = row[method]
            return [*(arm['metrics'][k] for k in ('tp', 'fp', 'fn')),
                    arm['violating_events'], arm['emitted'], *arm['ffpr']]

        tp, fp, fn, violations, emitted, ff, pf = pool(rows, counts)
        method_draws[method] = {'CVR': divide(violations, emitted), 'F1': divide(2 * tp, 2 * tp + fp + fn),
                                'recall': divide(tp, tp + fn), 'FFPR': divide(ff, pf)}

    def coverage(frame):
        emitted, mentions = pool(frame, lambda row: [row['P1']['emitted'], row['mention_groups']])
        return divide(emitted, mentions)

    differences = {name + '_P1_minus_B3': method_draws['P1'][name] - method_draws['B3'][name]
                   for name in method_draws['P1']}
    differences['coverage_deferred_after_minus_before'] = coverage(rows) - coverage(previous)
    return {'groups': len(groups), 'replicates': 10000, 'seed': 20260905,
            'method': 'Descriptive percentile intervals. Resample the same dependency groups for both arms.',
            'paired_95_percent_CI': {name: np.nanquantile(values, [.025, .975]).tolist()
                                     for name, values in differences.items()}}


def _work_summary(components):
    fields = ('operations', 'assignments_visited', 'legacy_cartesian_leaves', 'catalogue_pair_evaluations',
              'pair_cache_hits', 'search_branch_attempts', 'constraint_prunes', 'bound_prunes', 'complete_prefixes')
    return {
        **{key: sum(row.get(key, 0) for row in components) for key in fields},
        'coarse_components': len(components),
        'effective_components': sum(len(row.get('independent_group_sizes', ())) for row in components),
        'peak_operations': max(row['operations'] for row in components),
        'cap_reasons': dict(Counter(row['reason'] for row in components if row['reason'])),
    }


def main():
    frames, (settings, _), projection = spring_inputs()
    scorer = matcher()
    previous_run = PREVIOUS_PUBLIC / 'rq2_results.json'
    previous_trace = PREVIOUS_PRIVATE / 'rq2_page_traces.json'
    previous_protocol = PREVIOUS_PUBLIC / 'rq2_v2_protocol.json'
    preservation = read(PRIVATE / 'preservation/manifest.json')['historical_files']
    for path in (previous_run, previous_trace, previous_protocol):
        if sha(path) != preservation[path.relative_to(ROOT).as_posix()]:
            raise ValueError('PRESERVED_RQ2_EVIDENCE_CHANGED')
    for file in read(previous_protocol)['inputs_and_execution_files']:
        if sha(ROOT / file['path']) != file['sha256']:
            raise ValueError('PRIOR_FROZEN_RQ2_INPUT_CHANGED')
    previous = {row['page']: row for row in read(previous_trace)['deferred_domains']}
    if set(previous) != {path.stem for path in frames}:
        raise ValueError('DEVELOPMENT_PARTITION_CHANGED')
    budgets = {key: getattr(settings, key) for key in (
        'max_field_spans', 'max_field_values', 'max_edges_per_group', 'max_component_groups',
        'max_assignments', 'max_operations', 'watchdog_seconds',
    )}
    protocol = OUTPUT / 'rq2_search_protocol.json'
    details = {
        'scope': 'PAIRED_DEVELOPMENT_ONLY', 'execution': 'One fixed pass on the previous 20 deferred pages.',
        'frozen_numeric_budgets': budgets, 'fixed_axes': FROZEN_AXES,
        'operation_units': 'Same numeric limits for both arms. Count actual cached factor and shared search work.',
        'qualification': 'Group cap applies to proven dependency components. Coarse preparation and their searches share one budget.',
        'preserved_evidence': [ref(path) for path in (previous_run, previous_trace, previous_protocol)],
        'execution_files': [ref(Path(__file__)), ref(ROOT / 'backend/research/matched_search.py'),
                            ref(ROOT / 'backend/research/spring2026_execution.py')],
        'comparisons': 'Keep all candidate domains and scores. Reuse complete historical resolved-axis and earlier deferred results.',
        'criteria_changed': False, 'formal_release': False,
    }
    if protocol.exists():
        if digest(read(protocol)) != digest(details):
            raise ValueError('CLOSURE_PROTOCOL_CHANGED')
    else:
        save(protocol, details)

    rows = []
    for frame_path in frames:
        page, frame = frame_path.stem, read(frame_path)
        refs = [row for row in projection['rows'] if row['scope']['page_id'] == page]
        graph, _, _ = native_graph(frame, page, settings, defer_clock=True)
        graph = contextualize_graph(graph, frame['controlled_occurrence'])
        outcome = _evaluate(graph, settings, frame['scope'], refs, previous[page], projection, scorer)
        rows.append({'page': page, 'dependency_group': previous[page]['dependency_group'], **outcome})
        print(page, 'emitted', outcome['P1']['emitted'], outcome['B3']['emitted'],
              'violations', outcome['P1']['violating_events'], outcome['B3']['violating_events'], flush=True)
    new_components = [component for row in rows for component in row['search']]
    old_components = [component for row in previous.values() for component in row['search']]
    previously_capped = {tuple(component['group_ids']) for component in old_components if component['reason']}
    recovered = [row for row in new_components
                 if tuple(row['group_ids']) in previously_capped and row['status'] == 'OPTIMAL_IN_RETAINED_DOMAIN']
    aggregate_result = aggregate(rows, scorer)
    traces = PRIVATE / 'rq2_shared_search_page_traces.json'
    save(traces, rows)
    save(OUTPUT / 'rq2_search_results.json', {
        'scope': 'PAIRED_DEVELOPMENT_ONLY', 'formal_H2': 'NOT_RUN_NO_ELIGIBLE_SEAL',
        'protocol': ref(protocol), 'raw_traces': ref(traces),
        'unchanged_graph_pages': len(rows),
        'previously_complete_pages_reproduced': sum(row['prior_complete_conformance'] for row in rows),
        'previously_capped_components_recovered': len(recovered),
        'groups_in_recovered_components': sum(len(row['group_ids']) for row in recovered),
        'prior_exhaustive_per_arm_work': _work_summary(old_components),
        'shared_search_work_for_both_arms': _work_summary(new_components),
        'elapsed_seconds_for_both_arms_excluding_scoring': sum(row['elapsed_seconds_both_arms'] for row in rows),
        'gross_loss_replacement_rules': dict(Counter(rule for row in rows for trace in row['gross_loss_trace'] or ()
                                                     for rule in trace['P1_replacement_rules'])),
        'statistics': _summary_intervals(rows, list(previous.values())),
        'result': aggregate_result,
    })


if __name__ == '__main__':
    main()
