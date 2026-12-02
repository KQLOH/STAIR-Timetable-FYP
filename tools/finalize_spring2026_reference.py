"""Bind the approved COMSATS development cells and compile the controlled oracle."""

import csv
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models.event import stable_session_key
from backend.research.integrity import file_sha256
from backend.research.spring2026_oracle import VERSION, compile_oracle
from backend.research.spring2026_release import FileEvidence

HANDOVER = ROOT / 'outputs/Chapter56_Experiment_Handover'
REVIEW = ROOT / 'data/private_review/Spring2026_development_reference/primary_review_v1'
OUTPUT = REVIEW / 'controlled_finalization'
SOURCE_FAMILY = 'comsats-lahore-spring2026'
SINGLE = {'DEV-012-01', 'DEV-012-02'}
ROOM = re.compile(r'(?:[A-Z]+-\d+(?:-?[A-Z])?|(?:[\w-]+ )*Lab(?:-[\w]+)?(?: \([A-Z]+-\d+\))?)')


def ref(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': file_sha256(path)}


def save(path, content):
    with path.open('x', encoding='utf-8') as fp:
        json.dump(content, fp, indent=2, ensure_ascii=False)
        fp.write('\n')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as fp:
        reader = csv.DictReader(fp)
        return list(reader), reader.fieldnames


def finalize(rows, pdf, source_sha):
    labels = {}
    with pdfplumber.open(pdf) as document:
        for row in rows:
            ident = row['record_id']
            box = json.loads(row['pdf_box'])
            page = document.pages[int(row['packet_page']) - 1]
            raw = page.crop(tuple(box)).extract_text()
            if raw != row['native_source'] or row['native_axis_check'] != 'MATCH':
                raise ValueError(f'Original source or axis differs for {ident}')
            token = json.dumps([source_sha, int(row['pdf_page']), box], separators=(',', ':'))
            session = 'cui-sp26-' + hashlib.sha256(token.encode()).hexdigest()
            lines = raw.splitlines()
            venue = row['room_value'] or (lines[-1] if len(lines) > 1 and ROOM.fullmatch(lines[-1]) else '')
            if venue and venue != lines[-1]:
                raise ValueError(f'Venue source ownership differs for {ident}')
            prefix = re.match(r'^(Lab|Online|Hybrid)-', lines[0])
            marker = prefix[1] if prefix else None
            course = ' '.join(lines[:-1] if venue else lines)
            if prefix:
                course = course[prefix.end():]
            if ident in SINGLE:
                # The supplied decision settles cell segmentation. The printed lab label
                # doesn't establish which of the slash-separated venues is assigned.
                row['segmentation_proposal'] = 'SINGLE_SESSION_USER_DISPOSITION'
                row['room_value'] = ''
                row['room_state'] = 'UNRESOLVED_PRINTED_ALTERNATIVES'
            else:
                row['segmentation_proposal'] = 'ONE_SOURCE_CELL_ONE_REFERENCE_SESSION'
                row['room_value'] = venue
                if venue:
                    row['room_state'] = 'PRESENT'
                elif marker in {'Online', 'Hybrid'}:
                    row['room_state'] = 'SOURCE_ABSENT'
                else:
                    row['room_state'] = 'UNRESOLVED'
            row.update(source_session_id=session, proposed_course_name=course,
                       course_code_state='SOURCE_ABSENT', lecturer_state='SOURCE_ABSENT',
                       class_section_state='SOURCE_ABSENT', type_value='Practical' if marker == 'Lab' else '',
                       type_state='PRESENT' if marker == 'Lab' else 'SOURCE_ABSENT',
                       evidence_or_reason='Original cell and reviewed grid rechecked. Absence is scoped to this printed timetable. Edition dates and exceptions remain unknown.')
            row['corrections_or_additions'] = 'Source-bound technical finalization; prior human approval retained on the original package.'
            labels[ident] = {'record_id': ident, 'source_session_id': session, 'source_page': int(row['pdf_page']),
                             'timetable_id': row['timetable_cohort'], 'native_cell': raw, 'region': box,
                             'course_name': course, 'location': row['room_value'] or None,
                             'location_state': row['room_state'], 'session_type': row['type_value'] or None}
    if len(labels) != 217 or len({row['source_session_id'] for row in labels.values()}) != 217:
        raise ValueError('Original 217 distinct source cells required')
    return labels


def source_cases(labels, clock, authority, frozen, pdf):
    by_page = defaultdict(list)
    for row in clock:
        source = labels[row['record_id']]
        if source['source_page'] != row['source_pdf_page']:
            raise ValueError('Controlled interval refers to a different source page')
        by_page[source['source_page']].append((source, row))
    pages, reasons = [], Counter()
    for page, slots in sorted(by_page.items()):
        conflicts = set()
        for (left, a), (right, b) in itertools.combinations(slots, 2):
            if max(a['utc_start'], b['utc_start']) < min(a['utc_end'], b['utc_end']):
                conflicts.update((left['record_id'], right['record_id']))
        cases = []
        for source, row in slots:
            ident, session, timetable = source['record_id'], source['source_session_id'], source['timetable_id']
            key = stable_session_key(SOURCE_FAMILY, timetable, session)
            reason = ('UNRESOLVED_VENUE' if source['location_state'].startswith('UNRESOLVED')
                      else 'UNRESOLVED_SAME_COHORT_OVERLAP' if ident in conflicts else 'SINGLE_CONTROLLED_OCCURRENCE')
            reasons[reason] += 1
            expected = None
            if reason == 'SINGLE_CONTROLLED_OCCURRENCE':
                expected = {
                    'schema_version': 'm6-local-v1', 'stable_key': key, 'source_family_id': SOURCE_FAMILY,
                    'timetable_id': timetable, 'source_session_id': session,
                    'title': ' · '.join(v for v in (source['course_name'], source['session_type']) if v),
                    'source_timezone': 'Asia/Karachi', 'location': source['location'], 'course_code': None,
                    'course_name': source['course_name'], 'session_type': source['session_type'], 'section': None,
                    'cohort_id': timetable, 'lecturer': None, 'location_detail': None, 'source_class_status': None,
                    'recurrence': None, 'teaching_weeks': None, 'excluded_weeks': None, 'excluded_dates': [],
                    'occurrences': [{'source_local_date': row['controlled_local_date'],
                                     'start': row['utc_start'], 'end': row['utc_end']}],
                }
            cases.append({'row_id': f'calendar:{ident}', 'stable_key': key, 'reference_event_id': ident,
                          'target': 'EVENT' if expected is not None else 'NO_ACTION',
                          'expected_payload': expected, 'evidence_ids': ['cells', 'labels', 'scenario'],
                          'reference_reason': reason})
        pages.append({'page_id': f'page_{page:03d}', 'initial_snapshot': [], 'cases': cases,
                      'authority': {'edition_effective_interval': 'scenario', 'timezone': 'scenario',
                                    'class_exceptions': 'scenario', 'independent_reference': 'labels'}})
    return {'schema_version': VERSION, 'basis': 'INDEPENDENT_SOURCE_REFERENCE',
            'gold_sha256': file_sha256(frozen), 'evidence': {'cells': ref(pdf), 'labels': ref(frozen),
                                                           'scenario': ref(authority)}, 'pages': pages}, reasons


def main():
    manifest = json.loads((HANDOVER / 'development_primary_review_manifest.json').read_bytes())
    review = REVIEW / 'Review_217.csv'
    if file_sha256(review) != manifest['working_csv_returns']['Review_217.csv']['sha256']:
        raise ValueError('Run against the exact prior team-approved review CSV')
    pdf = REVIEW / 'Original_Development_Pages.pdf'
    if file_sha256(pdf) != manifest['member_hashes'][pdf.name]:
        raise ValueError('Run against the exact original development-only source PDF')
    authority = HANDOVER / 'COMSATS_Controlled_Calendar/result.json'
    time_ref = REVIEW.parent / 'controlled_calendar_week.json'
    if file_sha256(time_ref) != json.loads(authority.read_bytes())['controlled_reference_sha256']:
        raise ValueError('The controlled interval projection changed')
    clock = json.loads(time_ref.read_bytes())['rows']
    rows, columns = read_csv(review)
    labels = finalize(rows, pdf, manifest['source_sha256'])
    if set(labels) != {r['record_id'] for r in clock}:
        raise ValueError('Controlled interval coverage differs from source coverage')
    OUTPUT.mkdir()
    approved = OUTPUT / 'Review_217_HS_KQ_Approved.csv'
    with approved.open('xb') as fp:
        fp.write(review.read_bytes())
    frozen = OUTPUT / 'source_reference_labels.json'
    save(frozen, {'scope': 'SOURCE_RECHECKED_DEVELOPMENT_LABELS', 'approvals_apply_to': ref(approved),
                  'source': ref(pdf), 'controlled_dates_are_not_institutional_facts': True,
                  'rows': list(labels.values())})
    source = OUTPUT / 'controlled_calendar_cases.json'
    cases, reasons = source_cases(labels, clock, authority, frozen, pdf)
    save(source, cases)
    oracle = compile_oracle(ROOT, FileEvidence.model_validate(ref(source)))
    compiled = OUTPUT / 'controlled_calendar_oracle.json'
    save(compiled, oracle)
    revised = OUTPUT / 'Review_217_final.csv'
    with revised.open('x', encoding='utf-8-sig', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    if read_csv(revised)[0] != rows or len(oracle['rows']) != 237 or len(oracle['initial_snapshots']) != 20:
        raise ValueError('Final reference or compiled oracle coverage failed')
    revised.replace(review)
    report = {'source_sessions': len(labels), 'pages': len(oracle['initial_snapshots']),
              'controlled_reference_case_counts': dict(reasons), 'no_action_page_remainders': 20,
              'review': ref(review), 'approved_review_before_finalization': ref(approved),
              'frozen_source_labels': ref(frozen), 'source_cases': ref(source), 'controlled_oracle': ref(compiled),
              'formal_pre01_gold_manifest': False, 'system_predictions_read': False}
    save(OUTPUT / 'freeze.json', report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
