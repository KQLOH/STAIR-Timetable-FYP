"""Explain the completed RQ2 run with a deterministic trace replay of its frozen inputs."""

from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.reconstruction.adapter import canonical_event
from backend.reconstruction.constraints import minutes, timetable_findings
from backend.reconstruction.decoder import decode
from backend.reconstruction.models import digest
from backend.research.matched_search import decode_matched
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.spring2026_execution import project_event
from backend.research.spring2026_venue import bind_matcher
from tools.rq2_deferred_development import METHODS
from tools.rq23_development_inputs import PRIVATE as PREVIOUS, ROOT, native_graph, read, ref, save, sha, spring_inputs
from tools.rq2_search_closure import OUTPUT, PRIVATE
from tools.spring2026_corrected_execution import matcher


def _matches(fields, reference, required, scorer):
    return [name for name in required
            if reference['fields'][name]['state'] != 'UNKNOWN'
            and not (scorer.equal(fields.get(name), reference['fields'][name]['value'])
                     if reference['fields'][name]['state'] == 'PRESENT' else not scorer.present(fields.get(name)))]


def _measure_errors(graph, arm, predictions, reference_by_group, required, scorer):
    if {g.group_id for g in graph.groups} != set(reference_by_group):
        raise ValueError('SOURCE_REGION_LINEAGE_CHANGED')
    counts, field_counts = Counter(), Counter()
    for event, prediction in zip(arm.events, predictions, strict=True):
        reference = reference_by_group[arm.groups[event.candidate_id]]
        fields = prediction['fields']
        differences = _matches(fields, reference, required, scorer)
        field_counts.update(differences)
        if not differences:
            counts['source_region_exact'] += 1
            continue
        clocks = set(differences) & {'start', 'end'}
        counts['groups_with_mismatch'] += 1
        if clocks:
            counts['clock_mismatch'] += 1
            deltas = [minutes(fields[key]) - minutes(reference['fields'][key]['value']) for key in ('start', 'end')]
            if all(delta in (-720, 0, 720) for delta in deltas):
                counts['clock_error_consistent_with_AM_PM_shift'] += 1
            if deltas[0] == deltas[1] and deltas[0]:
                counts['whole_interval_shifted'] += 1
            if deltas[1] != deltas[0]:
                counts['interval_duration_changed'] += 1
        if set(differences) - clocks:
            counts['non_clock_field_mismatch'] += 1
        if clocks and not set(differences) - clocks:
            counts['only_clock_fields_mismatched'] += 1
    return counts, field_counts


def _retained_events(arm, allowed, graph, mode):
    assignments = [(group, choice) for group, choice in arm.assignments
                   if choice.selected is not None and group.group_id in allowed]
    findings = [finding for _, choice in assignments for finding in choice.findings]
    findings.extend(timetable_findings([(group, choice.selected) for group, choice in assignments], graph))
    return [canonical_event(group, choice.selected, graph, mode, findings)
            for group, choice in sorted(assignments, key=lambda row: row[0].group_id)]


def main():
    result_path = OUTPUT / 'rq2_search_results.json'
    run = read(result_path)
    for entry in read(ROOT / run['protocol']['path'])['execution_files']:
        if sha(ROOT / entry['path']) != entry['sha256']:
            raise ValueError('FROZEN_SEARCH_CODE_CHANGED')
    trace = ROOT / run['raw_traces']['path']
    if sha(trace) != run['raw_traces']['sha256']:
        raise ValueError('FROZEN_SEARCH_TRACE_CHANGED')
    executed = {row['page']: row for row in read(trace)}
    prior_path = PREVIOUS / 'rq2_page_traces.json'
    old = {name: {row['page']: row for row in rows} for name, rows in read(prior_path).items()}
    frames, (settings, _), projection = spring_inputs()
    scorer = matcher()
    required = (*projection['mandatory'], *projection['conditional'])
    totals = {method: Counter() for method in METHODS}
    field_totals = {method: Counter() for method in METHODS}
    for path in frames:
        page, frame = path.stem, read(path)
        refs = [row for row in projection['rows'] if row['scope']['page_id'] == page]
        resolver, _, _ = native_graph(frame, page, settings)
        resolver = contextualize_graph(resolver, frame['controlled_occurrence'])
        resolved = decode(resolver, settings, 'constrained', include_candidate_groups=True)
        baseline = old['resolved_axis'][page]
        if resolved['canonical_output']['candidate_graph_digest'] != baseline['graph_digest']:
            raise ValueError('RESOLVED_AXIS_TRACE_CHANGED')
        lineage = resolved['execution_metadata']['candidate_groups']
        by_id = {row['id']: row for row in refs}
        reference_by_group = {lineage[candidate]: by_id[ref_id] for candidate, ref_id in baseline['P1']['exact_pairs']}
        if len(reference_by_group) != len(refs):
            raise ValueError('RESOLVED_AXIS_REFERENCE_LINK_IS_NOT_ONE_TO_ONE')

        deferred, _, _ = native_graph(frame, page, settings, defer_clock=True)
        deferred = contextualize_graph(deferred, frame['controlled_occurrence'])
        matched = decode_matched(deferred, settings)
        previous = old['deferred_domains'][page]
        captured = executed[page]
        if (matched.graph_digest != captured['graph_digest'] or matched.base_score_digest != captured['base_score_digest']
                or digest(matched.components) != digest(captured['search'])):
            raise ValueError('FROZEN_SEARCH_TRACE_NOT_REPRODUCED')
        allowed = {group for component in previous['search'] if component['status'] == 'OPTIMAL_IN_RETAINED_DOMAIN'
                   for group in component['group_ids']}
        unknown = {r['id'] for r in refs if r['fields']['location']['state'] == 'UNKNOWN'}
        evaluate = bind_matcher(scorer, unknown) if unknown else scorer.evaluate
        for method, mode in METHODS.items():
            arm = matched.arms[mode]
            predicted = [project_event(event, frame['scope'], projection['gold_fields']) for event in arm.events]
            scored = evaluate(predicted, refs, projection['mandatory'], projection['conditional'])
            if digest(scored['exact_pairs']) != digest(captured[method]['exact_pairs']):
                raise ValueError('FROZEN_RQ2_OUTPUT_NOT_REPRODUCED')
            retained = _retained_events(arm, allowed, deferred, mode)
            retained_pred = [project_event(event, frame['scope'], projection['gold_fields']) for event in retained]
            preserved = evaluate(retained_pred, refs, projection['mandatory'], projection['conditional'])
            violations = sum(any(t.severity == 'HARD' and t.passed is False for t in e.validation.traces)
                             for e in retained)
            if (digest(preserved['exact_pairs']) != digest(previous[method]['exact_pairs'])
                    or len(retained) != previous[method]['emitted'] or violations != previous[method]['violating_events']):
                raise ValueError('OLD_COMPLETE_COMPONENT_OUTPUT_CHANGED')
            counts, fields = _measure_errors(deferred, arm, predicted, reference_by_group, required, scorer)
            totals[method].update(counts)
            field_totals[method].update(fields)

    save(OUTPUT / 'rq2_diagnostics.json', {
        'scope': 'DETERMINISTIC_TRACE_AUDIT_OF_SAME_DEVELOPMENT_ROWS', 'new_evaluation_samples': 0,
        'source_region_reference_alignment': 'Same group identity and an exact one-to-one match in the resolved-axis control.',
        'old_completed_components_consistent_pages': len(frames), 'shared_search_trace_reproduced_pages': len(frames),
        'by_method': {method: {'groups': dict(totals[method]), 'field_mismatches': dict(field_totals[method])}
                      for method in METHODS},
        'legacy_work_counter_disclosure': 'Old logs measured visits, operations and cap reasons. Zeros under '
                                          'the other legacy work keys are placeholders for unavailable counters.',
        'captured_results': ref(result_path), 'script': ref(Path(__file__)),
    })
    print('Trace reproduced on', len(frames), 'pages.', {m: dict(totals[m]) for m in METHODS}, flush=True)


if __name__ == '__main__':
    main()
