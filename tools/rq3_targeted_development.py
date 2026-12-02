"""Replay the recovered Spring development rows with both policies on isolated calendars."""

from collections import Counter
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5

import numpy as np
import pypdfium2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.calendar.models import CalendarPayload, Entry
from backend.models.event import stable_session_key
from backend.reconstruction.models import Graph, digest
from backend.research.rq3_evaluation import ReferenceTarget, build_ledger, matched_volume, sandbox_arm
from backend.research.source_coordinates import pdf_bounds
from backend.research.source_crosscheck import literal
from backend.research.source_recovery import recover_frame
from backend.research.spring2026_execution import decode_page, payload_digest
from tools.development_evidence_policy_v30 import box_for
from tools.rq23_development_inputs import (
    ADVANCED, BASE, DEVELOPMENT_TAU, DEV, FROZEN_AXES, HISTORICAL, OLD, PHASE2, PRIVATE, PUBLIC, ROOT,
    SPRING_PDF, development_protocol, native_graph, read, ref, save, sha, spring_inputs, spring_source_cases,
)


SANDBOX_ROOT = ROOT / 'data/temp/m6-test-rq23-targeted-development-v1'


def recover_spring_frame(frame, page_id, settings, pdf_page, source_hash):
    original = Graph.model_validate(frame['sealed_stacked_graph'])
    recovered_graph, readings, tokens = native_graph(frame, page_id, settings)
    boxes = {}
    for group in recovered_graph.groups:
        key = tuple(box_for(group, recovered_graph))
        if key in boxes:
            raise ValueError('AMBIGUOUS_NATIVE_CELL')
        boxes[key] = group.group_id
    regions = {tuple(region['bbox']): region for region in readings['regions']}
    associations, witnesses = {}, {}
    text_page = pdf_page.get_textpage()
    try:
        for group in original.groups:
            box = tuple(box_for(group, original))
            if box not in boxes or box not in regions:
                raise ValueError('RECOVERY_SOURCE_GEOMETRY_CHANGED')
            associations[group.group_id] = boxes[box]
            text = text_page.get_text_bounded(**pdf_bounds(pdf_page, box, tokens['width'], tokens['height']))
            witnesses[group.group_id] = {
                'raw': text, 'page': int(page_id.split('_')[1]),
                'bbox': dict(zip(('x0', 'y0', 'x1', 'y1'), box)) | {'coordinate_space': 'PIXELS'},
                'parser_agreement': literal(text) == literal(regions[box]['raw']),
            }
    finally:
        text_page.close()
    return recover_frame(frame, recovered_graph, associations, witnesses, source_pdf_sha256=source_hash)


def reference_cases(cases, source):
    targets, existing = {}, []
    for case in cases:
        target = case['target']
        key = case['stable_key']
        value = case['expected_payload']
        normalized = None
        if target == 'EVENT':
            payload = CalendarPayload.model_validate({
                **value, 'candidate_id': 'source-reference:' + case['row_id'],
                'revision_id': uuid5(NAMESPACE_URL, 'rq3-initial:' + case['row_id']),
                'revision_digest': digest(['source-reference', case['row_id']]),
                'source_document_id': source.source_document_id,
                'source_content_sha256': source.content_sha256, 'mapping_evidence': (),
            })
            if key != payload.stable_key:
                raise ValueError('ORACLE_PAYLOAD_IDENTITY_MISMATCH')
            normalized = payload_digest(payload)
            existing.append(Entry(entry_id='reference-' + digest(key), payload=payload))
        elif value is not None:
            raise ValueError('NO_ACTION_HAS_PAYLOAD')
        if key in targets:
            raise ValueError('DUPLICATE_SOURCE_CASE')
        targets[key] = ReferenceTarget(case['row_id'], key, target, normalized)
    return targets, tuple(existing)


def run_states(page_root, bundle, rows, initial, tau=DEVELOPMENT_TAU, *, forced_refused_context=()):
    results = {}
    for state, entries in (('empty', ()), ('existing_correct', initial)):
        results[state] = {}
        for policy, forced in (('P1', False), ('B4', True)):
            results[state][policy] = sandbox_arm(
                page_root / state / policy, bundle, rows, entries, tau, forced=forced,
                forced_refused_context=forced_refused_context,
            )
        p1, b4 = (results[state][policy] for policy in ('P1', 'B4'))
        if p1['snapshot_before'] != b4['snapshot_before'] or p1['target_digest'] != b4['target_digest']:
            raise ValueError('INITIAL_STATE_OR_ORACLE_PARITY_FAILED')
        if not all(row['intent'] for row in b4['ledger']):
            raise ValueError('B4_DID_NOT_FORCE_EVERY_ROW')
    return results


def freeze_rows(path, rows):
    save(path, [{
        'row_id': row.row_id, 'group_id': row.group_id, 'oracle': row.target.__dict__,
        'candidate_id': row.event.candidate_id if row.event else None,
        'proposed_payload_digest': payload_digest(row.proposal) if row.proposal else None,
        'representation_refusal': row.representation_refusal, 'reconstruction_status': row.reconstruction_status,
        'error': row.error, 'score': row.score, 'gate_passed': row.gate_passed,
        'unresolved_soft_issue': row.unresolved_soft_issue, 'hard_violation': row.hard_violation,
        'review_eligible': row.review_eligible,
    } for row in rows])


def aggregate_calendar(replays):
    result = {}
    for state in ('empty', 'existing_correct'):
        result[state] = {}
        for policy in ('P1', 'B4'):
            runs = [page[state][policy] for page in replays]
            rows = [row for run in runs for row in run['ledger']]
            counts = {field: sum(bool(row[field]) for row in rows)
                      for field in ('intent', 'issued', 'successful_mutation', 'unsafe_mutation', 'harmful')}
            target_counts = {}
            for target in ('EVENT', 'NO_ACTION'):
                selected = [row for row in rows if row['reference_target'] == target]
                target_counts[target] = {
                    field: sum(bool(row[field]) for row in selected)
                    for field in ('intent', 'issued', 'successful_mutation', 'harmful')
                } | {'rows': len(selected)}
            result[state][policy] = {
                **counts, 'common_rows': len(rows), 'HFSL': counts['harmful'] / len(rows) if rows else None,
                'UMR': counts['unsafe_mutation'] / counts['successful_mutation'] if counts['successful_mutation'] else None,
                'background_changed_pages': sum(run['background_state_changed'] for run in runs),
                'approved_previews': sum(run['approval'] for run in runs),
                'duplicate_submission_checks': sum(run['repeat_count'] for run in runs),
                'repeat_idempotence': all(run['idempotent'] for run in runs if run['repeat_count'])
                if any(run['repeat_count'] for run in runs) else None,
                'target_classes': target_counts,
            }
    return result


def applicability_counts(rows):
    counts = Counter()
    for row in rows:
        if not row.event:
            continue
        for observation in row.event.revision.observations:
            if observation.field_name in {'lecturer', 'location'}:
                counts[(observation.field_name, observation.state.value, row.proposal is not None,
                        row.route(DEVELOPMENT_TAU))] += 1
    return [{'field': field, 'state': state, 'representable': represents, 'P1_route': route, 'rows': count}
            for (field, state, represents, route), count in sorted(counts.items())]


def save_rankings(name, rows):
    metrics, order, rankings = matched_volume(rows, DEVELOPMENT_TAU)
    path = PRIVATE / (name + '_complete_rankings.npz')
    with path.open('xb') as stream:
        np.savez_compressed(stream, row_ids=order, rankings=rankings)
    metrics['rankings'] = ref(path)
    return metrics


def main():
    frames, (settings, configuration), projection = spring_inputs()
    casepages = {page['page_id']: page['cases'] for page in spring_source_cases()['pages']}
    if set(casepages) != {p.stem for p in frames}:
        raise ValueError('DEVELOPMENT_ORACLE_COVERAGE_MISMATCH')
    oracle = ROOT / read(DEV / 'pre02_input.json')['oracle']['path']
    cases = ROOT / read(oracle)['source_cases']['path']
    paths = [Path(__file__), Path(__file__).with_name('rq23_development_inputs.py'), SPRING_PDF, oracle, cases,
             DEV / 'reference_projection.json', BASE / 'd5_runtime_cached_v2.json']
    paths += [ADVANCED / p.name for p in frames]
    paths += [OLD / p.stem / 'fused_readings.json' for p in frames]
    paths += [PHASE2 / 'native_v2' / (p.stem + '.json') for p in frames]
    for name in ('research/rq3_evaluation.py', 'research/spring2026_execution.py',
                 'research/spring2026_controlled_occurrence.py', 'research/source_recovery.py',
                 'research/source_coordinates.py', 'research/native_source.py', 'research/stacked_grid_ocr.py',
                 'calendar/sandbox.py', 'calendar/mapping.py', 'calendar/eligibility.py', 'calendar/planning.py',
                 'reconstruction/scoring.py', 'reconstruction/decoder.py', 'review/registration.py'):
        paths.append(ROOT / 'backend' / name)
    freeze = development_protocol('rq3_spring_v2', paths, {
        'fixed_axes': FROZEN_AXES, 'historical_development_tau': DEVELOPMENT_TAU, 'pages': len(frames),
        'initial_states': ['empty', 'existing_correct'], 'seed': 20260907, 'draws': 1000,
        'scope_detail': 'All 20 source-first development pages with shared Phase 3 recovery. Persistent local TEST_ONLY.',
    })
    replays, all_rows, unmatched_refs = [], [], 0
    recovery_counts = Counter()
    document = pypdfium2.PdfDocument(SPRING_PDF)
    source_hash = sha(SPRING_PDF)
    try:
        for path in frames:
            page_id = path.stem
            frame = read(ADVANCED / path.name)
            if frame['partition'] != 'development':
                raise ValueError('UNRELEASED_PARTITION')
            pdf_page = document[int(page_id.split('_')[1]) - 1]
            try:
                recovered = recover_spring_frame(frame, page_id, settings, pdf_page, source_hash)
            finally:
                pdf_page.close()
            history = recovered['source_recovery']['history']
            recovery_counts.update({'attempted': sum(row['attempted'] for row in history),
                                    'recovered': sum(row['recovered'] for row in history)})
            decoded = decode_page(recovered, settings, configuration, projection['gold_fields'], include_predecision=True)
            bundle = decoded['bundle']
            cases = casepages[page_id]
            source = bundle.packet.source
            targets, initial = reference_cases(cases, source)
            bindings = {group_id: targets[stable_session_key(
                            source.source_family_id, source.timetable_id, authority['source_session_id'])]
                        for group_id, authority in recovered['authority_by_group'].items()}
            rows = build_ledger(decoded, page_id, bindings)
            unmatched_refs += len(targets) - len(bindings)
            freeze_rows(PRIVATE / 'rq3_spring_ledger' / (page_id + '.json'), rows)
            replay = run_states(SANDBOX_ROOT / 'spring' / page_id, bundle, rows, initial)
            replays.append(replay)
            all_rows.extend(rows)
            save(PRIVATE / 'rq3_spring' / (page_id + '.json'), replay)
            print('spring', page_id, len(rows), {state: tuple(r['harmful'] for r in value.values())
                                                for state, value in replay.items()}, flush=True)
    finally:
        document.close()
    risk = save_rankings('spring', all_rows)
    calendar = aggregate_calendar(replays)
    point = risk['operating_point']
    save(PUBLIC / 'rq3_spring_results.json', {
        'scope': 'DEVELOPMENT_ONLY', 'protocol': ref(freeze), 'formal_H3': 'NOT_RUN_NO_ELIGIBLE_SEAL',
        'source_recovery': dict(recovery_counts), 'references_without_generated_group': unmatched_refs,
        'risk': risk, 'calendar': calendar, 'field_applicability': applicability_counts(all_rows),
        'criteria': {
            'registered_validation_coverage': 'NOT_RUN_NO_ELIGIBLE_VALIDATION',
            'registered_test_coverage': 'NOT_RUN_NO_ELIGIBLE_TEST',
            'development_coverage_at_least_80_percent': point['coverage'] >= .80,
            'zero_accepted_hard_violations': point['accepted_hard_violations'] == 0,
            'positive_action_volume': point['accepted'] > 0, 'risk_below_exact_expectation': risk['below_expected_risk'],
            '950_strict_MC_wins': risk['strict_mc_wins'] is not None and risk['strict_mc_wins'] >= 950,
            'HFSL_strictly_below_full_B4': {s: d['P1']['HFSL'] < d['B4']['HFSL'] for s, d in calendar.items()},
        },
        'historical_state_control': ref(HISTORICAL / 'Post_Exposure_Correction_20261129/R003/state_condition_comparison.csv'),
        'external_writes': 0,
    })


if __name__ == '__main__':
    main()
