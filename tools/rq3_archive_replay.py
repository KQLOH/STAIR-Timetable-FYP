"""Reconstruct the exact six archived page contexts for the eight jointly filtered rows."""

from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.calendar.models import CalendarContext, CalendarInput
from backend.models.event import CanonicalEvent, CanonicalTimetable
from backend.models.evidence import EvidenceSpan
from backend.reconstruction.decoder import decode
from backend.reconstruction.models import digest
from backend.research.native_source import bind_native_routes
from backend.research.rq3_evaluation import build_ledger
from backend.research.source_field_acquisition import acquire_fields
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.stacked_grid_ocr import stacked_graph
from tools.rq23_development_inputs import (
    HISTORICAL, PRIVATE, PUBLIC, ROOT, development_protocol, read, ref, save, sha, spring_inputs,
)
from tools.rq3_targeted_development import SANDBOX_ROOT, freeze_rows, reference_cases, run_states


COMBINED = HISTORICAL / 'Combined_Field_Recovery_20261201'
CONDITION = {'week': ['2026-12-07', '2026-12-13'], 'timezone': 'Asia/Karachi'}


def checked(record):
    path = ROOT / record['path']
    if sha(path) != record['sha256']:
        raise ValueError('ARCHIVED_INPUT_HASH_MISMATCH')
    return path


def archived_context(archive, old, source_file, settings, labels):
    packet = CanonicalTimetable.model_validate(old['P1_bundle']['packet'])
    packet = packet.model_copy(update={
        'events': (), 'issues': (), 'evidence': tuple(e for e in packet.evidence if e.evidence_id.startswith('ev-')),
    })
    readings = old['readings']
    readings = {**readings, 'day_crops': {int(k): v for k, v in readings['day_crops'].items()}}
    graph = bind_native_routes(stacked_graph(packet, readings, settings, source_field_segmentation=True))
    graph, _ = acquire_fields(graph, readings, source_file.read_bytes())
    graph = contextualize_graph(graph, CONDITION)
    cached = archive['result']
    events = tuple(CanonicalEvent.model_validate(row) for row in cached['events'])
    candidate_run = decode(graph, settings, 'constrained', include_candidate_groups=True)
    canonical = candidate_run['canonical_output']
    if canonical is None or canonical['status'] != cached['status']:
        raise ValueError('ARCHIVED_SEARCH_STATUS_CHANGED')
    groups = candidate_run['execution_metadata']['candidate_groups']
    emitted = {event.candidate_id for event in events}
    reproduced = {event['candidate_id'] for event in canonical['packet']['events']}
    if emitted | set(cached['exclusions']) != reproduced:
        raise ValueError('ARCHIVED_CANDIDATE_IDENTITIES_CHANGED')

    extras = {}
    for event in events:
        sid = event.identity.stable_source_session_id
        for evidence_id in event.identity.evidence_ids:
            if evidence_id.startswith('exploratory:source-identity:'):
                extras[evidence_id] = EvidenceSpan(
                    evidence_id=evidence_id, source_document_id=graph.source.source_document_id,
                    route='authority', raw_text='Source identity/absence only; no source-present values supplied. ' + sid,
                    locator=labels[sid]['source_evidence']['selector'],
                )
    evidence = (*graph.evidence, *extras.values())
    bundle = CalendarInput(
        packet=CanonicalTimetable(source=graph.source, events=events, evidence=evidence),
        reconstruction_status=canonical['status'],
        context=CalendarContext(timezone_evidence_ids=graph.context.timezone_authority_ids),
    )
    return {
        'events': events, 'routing': cached['routing'], 'status': cached['status'], 'bundle': bundle,
        'predecision': {
            'group_ids': tuple(group.group_id for group in graph.groups), 'candidate_groups': groups,
            'group_status': {group: component['status'] for component in canonical['components']
                             for group in component['group_ids']},
        },
    }


def main():
    seal = COMBINED / 'Exposed_Execution_Freeze_v2.json'
    archive_index = COMBINED / 'Actual_Exposed_Results.json'
    record = read(seal)
    oracle_path = checked(record['oracle'])
    annotations_path = checked(record['source_labels'])
    cases = {page['page_id']: page['cases'] for page in read(oracle_path)['pages']}
    labels = {row['record_id']: row for row in read(annotations_path)['records']}
    _, (settings, _), _ = spring_inputs()
    fixtures = []
    files = [seal, archive_index, oracle_path, annotations_path, Path(__file__),
             ROOT / 'tools/rq23_development_inputs.py', ROOT / 'tools/rq3_targeted_development.py',
             ROOT / 'backend/research/rq3_evaluation.py', ROOT / 'backend/calendar/sandbox.py',
             ROOT / 'backend/calendar/eligibility.py', ROOT / 'backend/calendar/mapping.py',
             ROOT / 'backend/calendar/planning.py', ROOT / 'backend/research/stacked_grid_ocr.py',
             ROOT / 'backend/research/native_source.py', ROOT / 'backend/reconstruction/decoder.py',
             ROOT / 'backend/research/spring2026_controlled_occurrence.py',
             ROOT / 'backend/research/source_field_acquisition.py',
             ROOT / 'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json']
    for index_row in read(archive_index)['records']:
        path = checked(index_row['file'])
        archive = read(path)
        affected = {row['ledger_id'] for row in archive['result']['routing']
                    if row['gate_passed'] and row['unresolved_soft_issue']}
        if affected:
            old_path = checked(archive['original_record'])
            old = read(old_path)
            source = checked(old['inputs']['source'])
            fixtures.append((archive, old, source, affected))
            files.extend((path, old_path, source))
    if len(fixtures) != 6 or sum(len(entry[-1]) for entry in fixtures) != 8:
        raise ValueError('ARCHIVED_DEFECT_SCOPE_CHANGED')
    protocol = development_protocol('rq3_archive', files, {
        'scope_detail': 'Six exposed page contexts selected solely for the identified eight-row gate defect.',
        'targeted_rows': 8, 'controlled_occurrence': CONDITION,
        'settings_digest': digest(settings.model_dump(mode='json')),
        'execution': 'Reuse archived canonical proposals. Rerun source-bound group keys to verify lineage only.',
    })
    counts = Counter()
    observations = {}
    for index, (archive, old, source_file, affected) in enumerate(fixtures, 1):
        label = f'context_{index:02d}'
        decoded = archived_context(archive, old, source_file, settings, labels)
        targets, initial = reference_cases(cases[archive['source_class']], decoded['bundle'].packet.source)
        groups = decoded['predecision']['candidate_groups']
        excluded = {groups[cid] for cid in archive['result']['exclusions']}
        bound = {groups[event.candidate_id]: targets[event.identity.stable_key] for event in decoded['events']
                 if event.identity.stable_key and event.identity.stable_key in targets}
        unbound = tuple(event for event in decoded['events'] if groups[event.candidate_id] not in bound)
        unresolved_groups = {groups[event.candidate_id] for event in unbound}
        if any(event.identity.stable_key for event in unbound):
            raise ValueError('UNJOINED_REPRESENTABLE_PROPOSAL')
        if affected & {event.candidate_id for event in unbound}:
            raise ValueError('DEFECT_ROW_HAS_NO_INDEPENDENT_TARGET')
        rows = build_ledger(decoded, label, bound, excluded_groups=excluded | unresolved_groups)
        focus = {row.row_id for row in rows if row.event and row.event.candidate_id in affected}
        freeze_rows(PRIVATE / 'rq3_fall_ledger' / (label + '.json'), rows)
        replay = run_states(SANDBOX_ROOT / 'archive' / label, decoded['bundle'], rows, initial,
                            forced_refused_context=unbound)
        observations[label] = {state: {policy: [row for row in record['ledger'] if row['row_id'] in focus]
                                      for policy, record in policies.items()}
                               for state, policies in replay.items()}
        counts.update({'contexts': 1, 'targeted_rows': len(focus), 'bound_context_rows': len(rows),
                       'unbound_context_rows': len(unbound), 'source_cases_without_binding': len(targets) - len(bound)})
        for state, policies in observations[label].items():
            for policy, records in policies.items():
                for row in records:
                    for metric in ('intent', 'issued', 'successful_mutation', 'harmful'):
                        counts[(state, policy, metric)] += row[metric]
                    if row['operation'] == 'BLOCKED' and 'UNRESOLVED_FIELD:location' in row['adapter_reasons']:
                        counts[(state, policy, 'venue_refusal')] += 1
        save(PRIVATE / 'rq3_fall' / (label + '.json'), replay)
        print(label, len(focus), 'unbound_context', len(unbound), flush=True)
    save(PRIVATE / 'rq3_fall_defect_rows.json', observations)
    save(PUBLIC / 'rq3_archive_results.json', {
        'scope': 'EXPOSED_CONFORMANCE_ONLY', 'protocol': ref(protocol),
        'counts': {key: value for key, value in counts.items() if isinstance(key, str)},
        'targeted_rows': {state: {policy: {metric: counts[state, policy, metric]
                                        for metric in ('intent', 'issued', 'successful_mutation', 'harmful', 'venue_refusal')}
                                  for policy in ('P1', 'B4')} for state in ('empty', 'existing_correct')},
        'HFSL_scope': 'Eight selected EVENT rows are refusal diagnostics. Incomplete context lineage is not an H3 denominator.',
        'external_writes': 0,
    })


if __name__ == '__main__':
    main()
