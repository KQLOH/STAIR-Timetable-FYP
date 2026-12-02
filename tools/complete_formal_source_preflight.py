"""Carry printed-source adjudications into the pending release and authority forms."""

from collections import Counter, defaultdict
from pathlib import Path
import sys
from urllib.parse import urlencode

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.prepare_m5_outstanding_reviews import (
    APPLICATION, OUT, P, PACK, ROOT, check_bound, csv_rows, read, sha, write_csv, write_json,
)


def spring():
    source = read(PACK / 'Spring_Link_Evidence.json')
    assert sha(Path(source['source']['local_pdf'])) == source['source']['sha256']
    pairs = source['evidence']
    prior = read(ROOT / 'outputs/RQ_Development_20261201/source_dependency_preflight.json')
    assert [(r['candidate_page'], r['in_scope_archived_page']) for r in pairs] == [
        (r['candidate_page'], r['in_scope_archived_page'])
        for r in prior['weak_eligible_scope_cross_frame_pairs']]
    worklist = Path(prior['source_worklist']['path'])
    assert sha(worklist) == prior['source_worklist']['sha256']
    members = defaultdict(list)
    for row in csv_rows(worklist):
        if row['cohort_id']:
            members[int(row['provisional_dependency_component'])].append(int(row['pdf_page_1_based']))
    grouped = defaultdict(list)
    for pair in pairs:
        grouped[pair['candidate_provisional_group']].append(pair)
    groups = []
    needed = []
    excluded = []
    for group, edges in sorted(grouped.items()):
        states = {r['source_disposition'] for r in edges}
        pages = sorted(members[group])
        if 'PUBLISHED_OCCURRENCE_OVERLAP' in states:
            disposition = 'EXCLUDE_ENTIRE_COMPONENT_FROM_NEW_INDEPENDENT_FRAME'
            excluded.extend(pages)
        elif 'ATTENDANCE_UNRESOLVED' in states:
            disposition = 'HOLD_PENDING_ATTENDANCE_AND_SOURCE_CUSTODY'
            for p in edges:
                if p['source_disposition'] != 'ATTENDANCE_UNRESOLVED':
                    continue
                locators = [f'{m["weekday"]}/{m["first_slot"]}-{m["last_slot"]}: {" ".join(m["candidate_print"])}'
                            for m in p['matches'] if m['same_full_print']]
                needed.append({
                    'link_id': p['link_id'], 'component': group, 'candidate_group_pages': ' '.join(map(str, pages)),
                    'candidate_page': p['candidate_page'], 'candidate_class': p['candidate_heading'],
                    'released_page': p['in_scope_archived_page'], 'released_class': p['released_heading'],
                    'source_locator_weekday_slash_slots': ' | '.join(locators),
                    'shared_or_separate_or_unresolved': '', 'issuer_record_or_statement': '',
                    'effective_scope_and_version': '', 'custodian_name_and_role': '', 'response_date_iso': '',
                })
        else:
            disposition = 'PRINTED_OVERLAP_FLAG_CLEARED_SOURCE_CUSTODY_PENDING'
        groups.append({'provisional_group': group, 'all_candidate_pages': pages,
                       'pair_ids': [p['link_id'] for p in edges], 'disposition': disposition})
    total = sum(map(len, members.values()))
    assert len(pairs) == 34 and len(groups) == 20 and total == 79 and len(members) == 73
    write_csv(PACK / 'Spring_Custodian_Return.csv', needed)
    remaining = total - len(excluded)
    return {
        'pair_counts': dict(Counter(row['source_disposition'] for row in pairs)),
        'cross_frame_group_findings': groups, 'exclude_candidate_pages': sorted(excluded),
        'provisional_pages_after_exclusions_before_holds': remaining,
        'provisional_groups_after_exclusions_before_holds': len(members) - sum(
            row['disposition'].startswith('EXCLUDE') for row in groups),
        'additional_pages_needed_at_least_for_fresh_29_plus_65': 94 - remaining,
    }


def documented_fall_blocks(row, rank):
    path = check_bound(row['source'])
    soup = BeautifulSoup(path.read_text(encoding='utf-8-sig'), 'html.parser')
    grid = soup.select_one('table.grid')
    times = [part.get_text(' ', strip=True) for part in grid.select('thead th.ptime')]
    assert len(times) == 24 and soup.select_one('div.cls').get_text(strip=True) == row['source_class']
    active = [0] * len(times)
    day = None
    for row_index, tr in enumerate(grid.tbody.find_all('tr', recursive=False)):
        cursor = 0
        for cell in tr.find_all('td', recursive=False):
            if 'daycol' in cell.get('class', []):
                day = cell.get_text(' ', strip=True)
                continue
            while cursor < len(active) and active[cursor] > row_index:
                cursor += 1
            width = int(cell.get('colspan', 1))
            assert cursor + width <= len(active)
            assert all(active[i] <= row_index for i in range(cursor, cursor + width))
            for i in range(cursor, cursor + width):
                active[i] = row_index + int(cell.get('rowspan', 1))
            tag = cell.select_one('span.grp')
            if tag and tag.get_text(' ', strip=True).removeprefix('-').strip() == 'Deff':
                course = cell.select_one('span.code').get_text(' ', strip=True).split()[0]
                assert course in row['tagged_courses']
                room = cell.select_one('span.room')
                yield {
                    'reserve_rank': rank[0], 'within_group_priority': rank[1],
                    'class_id': row['source_class'], 'course': course, 'printed_tag': 'Deff',
                    'weekday': day, 'first_period': cursor + 1, 'last_period': cursor + width,
                    'raw_first_period_clock': times[cursor], 'raw_last_period_clock': times[cursor + width - 1],
                    'printed_room': room.get_text(' ', strip=True) if room else '',
                    'archived_source_sha256': row['source']['sha256'],
                    'issuer_url': 'https://sfs.cuilahore.edu.pk/schedule/Public/Timetable?' + urlencode({
                        'Kind': 'class', 'Who': row['source_class']}),
                    'attending_class_or_subgroup': '', 'untagged_session_applicability': '',
                    'issuer_record_or_statement': '', 'effective_scope_and_version': '',
                    'custodian_name_and_role': '', 'response_date_iso': '',
                }
            cursor += width


def fall():
    result = read(APPLICATION / 'Confirmed_Source_Release_v1/Source_Complete_Cohort_Eligibility.json')
    reserve = read(APPLICATION / 'Candidate_Review_Scope_and_Release.json')['RQ4_source_only_reserve_priority']
    mixed = read(APPLICATION / 'Compatibility_Execution_v2/Mixed_Section_Source_Findings.json')['sources']
    ranks = {name: (i + 1, j + 1) for i, group in enumerate(reserve)
             for j, name in enumerate(group['source_priority'])}
    rows = [block for source in mixed for block in documented_fall_blocks(source, ranks[source['source_class']])]
    assert {r['class_id'] for r in rows} == {r['source_class'] for r in mixed}
    write_csv(PACK / 'Fall_Attendance_Return.csv', sorted(
        rows, key=lambda r: (r['reserve_rank'], r['within_group_priority'], r['weekday'], r['first_period'])))
    assert result['eligible_group_representatives'] == 18 and result['missing_groups'] == 2
    return {'eligible_schedule_groups': 18, 'missing': 2, 'marked_source_blocks': len(rows),
            'tagged_class_pages': len(mixed), 'group_ranks_pending': sorted({row['reserve_rank'] for row in rows})}


def calendar_rank_check():
    counts = Counter()
    records = sorted((P / 'RQ23_Targeted_20261201/rq3_spring').glob('page_*.json'))
    for path in records:
        for state, pair in read(path).items():
            p1, b4 = pair['P1'], pair['B4']
            assert p1['snapshot_before'] == b4['snapshot_before'] and p1['target_digest'] == b4['target_digest']
            for row in b4['ledger']:
                assert row['intent'] is True
                eligibility = 'eligible' if row['operation'] in {'CREATE', 'UPDATE', 'NO_OP'} else 'guard_refusal'
                counts[(state, eligibility, row['reference_target'], row['error'])] += 1
    assert len(records) == 20 and sum(counts.values()) == 434
    return [{'state': state, 'shared_guard_disposition': stage, 'target': target, 'error': error,
             'rows': n} for (state, stage, target, error), n in counts.items()]


def main():
    status = {
        'readiness': 'NO_NEW_ELIGIBLE_FROZEN_COHORT', 'registered_experiments_run': 0,
        'new_held_out_predictions_opened_or_generated': False,
        'spring': spring(), 'fall': fall(), 'new_gold_verified': 0, 'new_schedules_released': 0,
        'rq3_ranking': calendar_rank_check(),
        'rq3_selection': 'All safety-eligible source proposals are correct in this frame. Ranking discrimination among these rows is unassessable. Retain the existing routing.',
        'existing_validation_scope': 'M1 historical post-exposure operating-point selection applies only to its recorded scope. No new independent PRE-03 is claimed.',
        'prospective_ambiguity_reporting_rule': 'Before decoder selection, flag a mention when multiple source-compatible literal start or end values survive the shared printed-axis check. Keep unreadable or unsupported readings separate and retain the full eligible cohort for the primary comparison.',
        'dpapi_probe': {'synthetic_encrypt_decrypt_round_trip': True,
                         'protected_creation': 'CreateDirectoryW returned Win32 5',
                         'precreated_test_directory': 'CreateFileW for ACL access returned Win32 5',
                         'actual_protected_grounded_tests_still_blocked': 2,
                         'production_controls_changed': False},
    }
    write_json(OUT / 'closure_execution_status.json', status)
    print(status['spring']['pair_counts'], status['fall'])


if __name__ == '__main__':
    main()
