"""Read-only audit of the archived RQ3 contrasts and recovered development floor."""

from collections import Counter
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.calendar.models import CalendarPayload
from backend.research.spring2026_execution import payload_digest
from tools.rq23_development_inputs import DEVELOPMENT_CATALOG, HISTORICAL, PUBLIC, ROOT, read, ref, save, sha


CORRECTED = ROOT / 'data/private_review/Spring2026_Corrected_v1'
OUTPUT = ROOT / 'outputs/RQ23_Research_Closure_20261201'
PRIVATE = ROOT / 'data/private_review/RQ23_Research_Closure_20261201'
OLD_R003 = HISTORICAL / 'Post_Exposure_Correction_20261129'
PROVENANCE_FIELDS = {'candidate_id', 'revision_id', 'revision_digest', 'source_document_id',
                     'source_content_sha256', 'mapping_evidence'}


def checked(path, preserved):
    key = path.relative_to(ROOT).as_posix()
    if sha(path) != preserved[key]:
        raise ValueError('ARCHIVED_RQ3_INPUT_CHANGED')
    return read(path)


def load_pairs(directory, preserved):
    paired = {}
    for path in sorted((CORRECTED / directory).glob('*.json')):
        record = checked(path, preserved)
        key = (record['page'], record['policy'])
        if key in paired or record['external_writes']:
            raise ValueError('INVALID_HISTORICAL_CALENDAR_RECORD')
        paired[key] = record
    return paired


def rows(archive):
    result = {row['row_id']: row for row in archive['common_rows']}
    if len(result) != len(archive['common_rows']) or any(
        row['harmful'] != (row['expected_entries'] != row['observed_entries']) for row in result.values()
    ):
        raise ValueError('HISTORICAL_ORACLE_PARITY_FAILURE')
    return result


def confirmed_mutation(archive, row, action):
    operation, = (op for op in archive['preview']['operations'] if op['candidate_id'] == row['ledger_id'])
    if operation['action'] != action:
        raise ValueError('HISTORICAL_MUTATION_TYPE_MISMATCH')
    for field in ('outcomes', 'reconciliation'):
        records = [item for item in archive[field] if item['operation_key'] == operation['operation_key']]
        if len(records) != 1 or records[0]['status'] != 'CONFIRMED':
            raise ValueError('HISTORICAL_MUTATION_NOT_CONFIRMED')
    after = payload_digest(CalendarPayload.model_validate(operation['after']))
    if row['observed_entries'] != {operation['entry_id']: after}:
        raise ValueError('HISTORICAL_AFTER_DIGEST_MISMATCH')
    return operation


def trace_difference(page, kept, overwritten, missing, created, archives, tau, preserved):
    """Verify the same policy fork in both calendar state classes."""
    existing_p1, existing_b4, empty_p1, empty_b4 = archives
    route, = (row for row in checked(CORRECTED / 'test' / page / 'decoded.json', preserved)['routing']
              if row['ledger_id'] == kept['ledger_id'])
    if not (route['gate_passed'] and route['unresolved_soft_issue'] and route['score'] >= tau
            and not route['hard_violation'] and not route['exact_event_correct']):
        raise ValueError('HISTORICAL_ROUTE_DOES_NOT_EXPLAIN_THE_WITHHOLDING')
    matched_entry_ids = set(kept['expected_entries'])
    held, = (op for op in existing_p1['preview']['operations'] if op['entry_id'] in matched_entry_ids)
    if held['action'] != 'MISSING_OBSERVATION' or held['after'] is not None:
        raise ValueError('HISTORICAL_CORRECT_EVENT_WAS_NOT_PRESERVED')
    update = confirmed_mutation(existing_b4, overwritten, 'UPDATE')
    create = confirmed_mutation(empty_b4, created, 'CREATE')
    before = payload_digest(CalendarPayload.model_validate(update['before']))
    if kept['expected_entries'] != {update['entry_id']: before}:
        raise ValueError('HISTORICAL_PRE_EXISTING_EVENT_WAS_NOT_CORRECT')
    if (not missing['harmful'] or missing['observed_entries'] or not created['harmful']
            or any(op['candidate_id'] == kept['ledger_id'] for op in empty_p1['preview']['operations'])
            or sorted(overwritten['observed_entries'].values()) != sorted(created['observed_entries'].values())):
        raise ValueError('HISTORICAL_EMPTY_IMPORT_MECHANISM_MISMATCH')
    if update['stable_key'] != create['stable_key']:
        raise ValueError('HISTORICAL_IDENTITY_CHANGED_BETWEEN_STATES')
    return {
        'page': page, 'row_id': kept['row_id'], 'score': route['score'], 'threshold': tau,
        'withhold_reason': 'unresolved_soft_issue', 'missing_accept_fields': route['missing_accept_fields'],
        'source_reason_codes': route['source_reason_codes'],
        'changed_semantic_fields': sorted(set(update['changed_fields']) - PROVENANCE_FIELDS),
        'preexisting_P1': 'correct_entry_preserved', 'preexisting_B4': 'incorrect_update_confirmed',
        'empty_P1': 'harmful_required_entry_missing', 'empty_B4': 'harmful_incorrect_create_confirmed',
    }


def main():
    manifest = read(PRIVATE / 'preservation/manifest.json')
    preserved = manifest['historical_files']
    archive_paths = {
        'empty': load_pairs('calendar', preserved),
        'existing_correct': load_pairs('existing_state', preserved),
    }
    pages = sorted({page for page, _ in archive_paths['existing_correct']})
    expected = {(page, arm) for page in pages for arm in ('P1', 'B4')}
    if len(pages) != 65 or any(set(frame) != expected for frame in archive_paths.values()):
        raise ValueError('HISTORICAL_FRAME_INCOMPLETE')

    tau_path = OLD_R003 / 'PRE03/pre03_selection.json'
    tau = checked(tau_path, preserved)['selected_tau']
    cluster_catalogue = {row['page_id']: row['dependency_group'] for row in read(DEVELOPMENT_CATALOG)['pages']}
    grouped = Counter()
    discordance, details = {state: Counter() for state in archive_paths}, []
    for page in pages:
        arms = {state: tuple(frame[page, policy] for policy in ('P1', 'B4'))
                for state, frame in archive_paths.items()}
        snapshots = {state: {arm['preview']['snapshot_digest'] for arm in pair} for state, pair in arms.items()}
        if any(len(hashes) != 1 for hashes in snapshots.values()):
            raise ValueError('ARCHIVED_ARMS_DID_NOT_SHARE_INITIAL_STATE')
        per_state = {state: tuple(rows(arm) for arm in pair) for state, pair in arms.items()}
        for state, (p1, b4) in per_state.items():
            if set(p1) != set(b4) or set(p1) != set(per_state['existing_correct'][0]):
                raise ValueError('ARCHIVED_COMMON_LEDGER_CHANGED')
            for key, left in p1.items():
                right = b4[key]
                if left['ledger_id'] != right['ledger_id'] or left['expected_entries'] != right['expected_entries']:
                    raise ValueError('ARCHIVED_ORACLE_OR_LINEAGE_CHANGED')
                if sorted(left['expected_entries'].values()) != sorted(
                    per_state['existing_correct'][0][key]['expected_entries'].values()
                ):
                    raise ValueError('ARCHIVED_TARGET_CHANGED_BETWEEN_STATES')
                harmful = (left['harmful'], right['harmful'])
                discordance[state][harmful] += 1
                if state == 'existing_correct':
                    grouped[cluster_catalogue[page]] += int(harmful[0]) - int(harmful[1])
                    if harmful == (False, True):
                        details.append(trace_difference(page, left, right, per_state['empty'][0][key],
                                                       per_state['empty'][1][key],
                                                       (*arms[state], *arms['empty']), tau, preserved))
    groups = sorted(grouped)
    sizes = Counter()
    for page in pages:
        sizes[cluster_catalogue[page]] += len(archive_paths['existing_correct'][page, 'P1']['common_rows'])
    rng = np.random.Generator(np.random.PCG64(20260905))
    draws = rng.integers(0, len(groups), size=(10000, len(groups)))
    differences = np.array([grouped[key] for key in groups])[draws].sum(axis=1)
    denominators = np.array([sizes[key] for key in groups])[draws].sum(axis=1)
    interval = np.quantile(differences / denominators, [.025, .975]).tolist()
    published_path = OLD_R003 / 'R003/existing_correct_state_results.json'
    published = checked(published_path, preserved)
    if len(groups) != published['groups'] or not np.allclose(interval, published['paired_95_group_bootstrap_CI']):
        raise ValueError('ARCHIVED_PAIRED_INTERVAL_MISMATCH')
    counts = {
        state: {'both_correct': values[False, False], 'both_harmful': values[True, True],
                'P1_only_harmful': values[True, False], 'B4_only_harmful': values[False, True],
                'common_rows': sum(values.values())}
        for state, values in discordance.items()
    }
    for state in counts.values():
        if state['common_rows'] != 716:
            raise ValueError('HISTORICAL_ORACLE_DENOMINATOR_CHANGED')
    spring_path = PUBLIC / 'rq3_spring_results.json'
    spring = checked(spring_path, preserved)
    attribution_path = HISTORICAL / 'Research_Phase4_20261201/safety_attribution.json'
    cached = checked(attribution_path, preserved)['results']
    audit = PRIVATE / 'rq3_archived_discordance_traces.json'
    save(audit, details)
    save(OUTPUT / 'rq3_attribution.json', {
        'scope': 'ARCHIVE_AUDIT_ONLY', 'historical_pairs': counts, 'page_pairs_per_state': len(pages),
        'historical_keep_correct_delta_P1_minus_B4': sum(grouped.values()) / sum(sizes.values()),
        'paired_95_percent_CI': interval, 'dependency_groups': len(groups), 'resamples': len(draws), 'seed': 20260905,
        'discordant_rows_traced': len(details), 'historical_threshold': tau,
        'outcome_independent_scores': dict(Counter(str(row['score']) for row in details)),
        'withholding_gate': dict(Counter(row['withhold_reason'] for row in details)),
        'semantic_fields_changed_by_B4': dict(Counter(field for row in details
                                                      for field in row['changed_semantic_fields'])),
        'recovered_development_context': {state: {
            'common_rows': arms['P1']['common_rows'], 'P1_harmful': arms['P1']['harmful'],
            'B4_harmful': arms['B4']['harmful'], 'strict_superiority_headroom': arms['B4']['harmful'],
        } for state, arms in spring['calendar'].items()},
        'same_development_frame_older_comparisons_with_remainder_checks': [
            row for row in cached if row['contrast'] in ('selectivity_given_recovery', 'selectivity_without_recovery')
        ],
        'trace_artifact': ref(audit), 'historical_summary': ref(published_path),
        'recovered_run': ref(spring_path), 'archived_recovery_attribution': ref(attribution_path),
        'new_calendar_executions': 0, 'external_writes': 0, 'formal_H3': 'NOT_RUN_NO_ELIGIBLE_SEAL',
    })
    print(counts, 'traced', len(details), 'historic paired 95% CI', interval, flush=True)


if __name__ == '__main__':
    main()
