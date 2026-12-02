"""Project the reviewed COMSATS development cells into a controlled calendar week."""

import argparse
from calendar import day_name
from collections import Counter
import csv
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pdfplumber


START = date(2026, 5, 4)
END = date(2026, 5, 10)
ZONE = 'Asia/Karachi'
FLAGGED = {'DEV-012-01', 'DEV-012-02'}


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def save(path, data):
    with path.open('x', encoding='utf-8') as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write('\n')


def build(source, authority):
    review = source / 'Review_217.csv'
    completeness = source / 'Full_Page_Completeness.csv'
    pdf = source / 'Original_Development_Pages.pdf'
    term = json.loads(authority.read_bytes())
    if not date.fromisoformat(term['class_start']) <= START <= END <= date.fromisoformat(term['class_last_day']):
        raise ValueError('Controlled period must be within the published semester anchors')
    reviewed = read_csv(review)
    inventory = read_csv(completeness)
    by_page = Counter(row['packet_page'] for row in reviewed)
    if (len(reviewed) != 217 or len({row['record_id'] for row in reviewed}) != 217 or len(inventory) != 20
            or by_page != {row['packet_page']: int(row['candidate_regions']) for row in inventory}):
        raise ValueError('Original exposed development frame required')
    oracle, dispositions = [], []
    zone = ZoneInfo(ZONE)
    study_dates = {day_name[(START + timedelta(days=i)).weekday()]: START + timedelta(days=i)
                   for i in range((END - START).days + 1)}
    with pdfplumber.open(pdf) as document:
        for row in reviewed:
            page = document.pages[int(row['packet_page']) - 1]
            record = row['record_id']
            if record in FLAGGED:
                text = page.crop(tuple(json.loads(row['pdf_box']))).extract_text()
                lines = text.splitlines()
                if (text != row['native_source'] or len(lines) != 2
                        or not lines[0].startswith('Lab-') or '/' not in lines[1] or not lines[1].endswith(' Lab')):
                    raise ValueError(f'Original segmentation source changed for {record}')
                dispositions.append({'record_id': record, 'source_lines': lines, 'pdf_box': json.loads(row['pdf_box']),
                                     'recommendation': 'ONE_PRINTED_SESSION; PRESERVE_UNRESOLVED_EXACT_VENUE',
                                     'reason': 'One course line and one slash-containing lab line in one timed cell.',
                                     'human_adjudication_recorded': False})
            day = study_dates[row['weekday']]
            local = [datetime.combine(day, time.fromisoformat(row[field]), zone) for field in ('start_time', 'end_time')]
            utc = [value.astimezone(timezone.utc) for value in local]
            if (utc[0] >= utc[1] or any(value.astimezone(zone).date() != day for value in utc)
                    or any(value.utcoffset() != timedelta(hours=5) for value in local)):
                raise ValueError(f'Invalid controlled calendar occurrence for {record}')
            oracle.append({'record_id': record, 'source_pdf_page': int(row['pdf_page']),
                           'source_box': json.loads(row['pdf_box']), 'printed_weekday': row['weekday'],
                           'controlled_local_date': day.isoformat(), 'utc_start': utc[0].isoformat(),
                           'utc_end': utc[1].isoformat(), 'source_local_start': row['start_time'],
                           'source_local_end': row['end_time'], 'proposed_course_name': row['proposed_course_name'],
                           'source_room_state': row['room_state'], 'source_type_state': row['type_state'],
                           'segmentation_needs_adjudication': record in FLAGGED})
    report = {
        'scope': 'COMSATS_SPRING2026_EXPOSED_DEVELOPMENT_CONTROLLED_TEMPORAL_REFERENCE',
        'registered_formal_oracle': False, 'formal_gold_frozen': False,
        'official_semester_anchors': [term['class_start'], term['class_last_day']],
        'authority_record_sha256': file_digest(authority), 'published_edition': term['edition'],
        'actual_edition_effective_dates': [term['effective_from'], term['effective_until']],
        'institution_confirmed_exceptions': term['cohort_exceptions'],
        'assumed_week': [START.isoformat(), END.isoformat()], 'assumed_timezone': ZONE,
        'assumption': 'One printed weekly slot per cell, observed only in the controlled week. No claim that the edition was effective or that classes took place. No replacement, cancellation or additional occurrence is inferred.',
        'development_pages': len(inventory), 'candidate_printed_intervals': len(oracle),
        'validated_utc_intervals': len(oracle), 'pending_segmentation_dispositions': len(dispositions),
        'by_printed_day': dict(Counter(row['printed_weekday'] for row in oracle)),
        'input_sha256': {path.name: file_digest(path) for path in (review, completeness, pdf)},
    }
    return report, {'scope': report['scope'], 'rows': oracle, 'source_dispositions': dispositions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-directory', type=Path, required=True)
    parser.add_argument('--authority', type=Path, required=True)
    parser.add_argument('--cohort-intake', type=Path, required=True)
    parser.add_argument('--source-reference', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    args = parser.parse_args()
    report, private = build(args.review_directory, args.authority)
    # Check source-completeness metadata only. No OCR, predictions, generation or
    # calendar state is read for any reserve candidate.
    cohort = read_csv(args.cohort_intake)
    if any(row['eligibility_decision'] or row['completeness_decision'] or row['independent_inventory_digest']
           for row in cohort):
        raise ValueError('New eligibility records exist; apply the approved selection protocol to their adjudicated frame')
    report['formal_cohort'] = {'candidate_pages': len(cohort),
                               'source_groups': len({row['candidate_group'] for row in cohort}),
                               'prior_prechecks': sum(bool(row['precheck_id']) for row in cohort),
                               'verified_eligible': 0, 'selected': 0, 'required': 20,
                               'intake_sha256': file_digest(args.cohort_intake)}
    save(args.source_reference, private)
    report['controlled_reference_sha256'] = file_digest(args.source_reference)
    save(args.summary, report)
    print(json.dumps({key: report[key] for key in ('development_pages', 'validated_utc_intervals',
                                                   'pending_segmentation_dispositions', 'formal_cohort')}))


if __name__ == '__main__':
    main()
