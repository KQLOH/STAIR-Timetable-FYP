"""Create one restricted, source-only primary review package for exposed pages."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

import pdfplumber
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
HANDOVER = ROOT / 'outputs/Chapter56_Experiment_Handover'
PRIVATE = ROOT / 'data/private_review/Spring2026_development_reference'
DAY_LABELS = ('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su')
TYPE = re.compile(r'^(Lab|Lecture|Tutorial|Practical|Online|Lec)\s*[-–:]\s*', re.I)
ROOM = re.compile(r'(?:[A-Z]{1,4}\s*[-–]\s*\d{1,3}[A-Z]?|[A-Z]-?\d{1,3}|[A-Z][\w-]*-Lab|[\w .&()/\-]{2,60}\s+Lab(?:[- ]\d+)?)', re.I)
CLOCK = re.compile(r'\d{1,2}:\d{2}')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def native_axis(words):
    buckets = defaultdict(list)
    for word in words:
        if 75 < word['top'] < 115 and CLOCK.fullmatch(word['text']):
            buckets[round(word['top'])].append(word)
    rows = [sorted(row, key=lambda w: w['x0']) for _, row in sorted(buckets.items()) if len(row) == 24]
    if len(rows) != 2:
        return None
    def unwrap(row, expected):
        output = []
        for k, word in enumerate(row):
            hr, minute = map(int, word['text'].split(':'))
            value = hr * 60 + minute
            # Validate the printed axis against a consecutive half-hour daytime sequence.
            target = expected + 30 * k
            if value % 720 != target % 720:
                return None
            output.append(f'{target // 60:02d}:{target % 60:02d}')
        return output
    start = unwrap(rows[0], 510)
    end = unwrap(rows[1], 540)
    return (start, end) if start and end else None


def point(word):
    return (word['x0'] + word['x1']) / 2, (word['top'] + word['bottom']) / 2


def unbound_grid_words(words, regions):
    # The archived edition has a fixed points frame for the body of the grid.
    for word in words:
        x, y = point(word)
        if x <= 75 or not 114 < y < 582:
            continue
        for row in regions:
            left, top, right, bottom = row['source_box_pdf_points']
            if left - .8 <= x <= right + .8 and top - .8 <= y <= bottom + .8:
                break
        else:
            yield word


def write_csv(path, rows, header):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    boundary = json.loads((HANDOVER / 'data_boundary.json').read_text(encoding='utf-8-sig'))
    source_hash = sha(args.source)
    if source_hash != boundary['source_pdf_sha256']:
        raise ValueError('Original source differs from the development boundary')
    draft = PRIVATE / 'Source_Linked_Development_Draft.jsonl'
    by_page = defaultdict(list)
    for line in draft.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        by_page[row['page']].append(row)
    if set(by_page) != set(boundary['pages']) or len(by_page) != 20 or sum(map(len, by_page.values())) != 217:
        raise ValueError('Development-only source coverage mismatch')

    return_fields = dict.fromkeys(('reviewer', 'review_date', 'review_decision', 'source_session_id', 'corrections_or_additions', 'evidence_or_reason'), '')
    references, pages, gaps = [], [], []
    counts = Counter()
    with pdfplumber.open(args.source) as document:
        for packet_page, (number, regions) in enumerate(sorted(by_page.items()), 1):
            page = document.pages[number - 1]
            words = page.extract_words()
            days = {word['text']: point(word)[1] for word in words if word['x0'] < 75 and word['text'] in DAY_LABELS}
            axis = native_axis(words)
            unbound = list(unbound_grid_words(words, regions))
            for word in unbound:
                gaps.append({'pdf_page': number, 'packet_page': packet_page, 'word': word['text'],
                             'pdf_box': json.dumps([word['x0'], word['top'], word['x1'], word['bottom']]), **return_fields})
            pages.append({'pdf_page': number, 'packet_page': packet_page, 'candidate_regions': len(regions),
                          'day_labels_seen': len(days), 'stacked_clock_rows_resolved': bool(axis),
                          'unbound_body_words': len(unbound),
                          'task': 'Verify full source page including blank days, omissions, split/merged or linked sessions.', **return_fields})
            for row in regions:
                box = row['source_box_pdf_points']
                raw = page.crop(tuple(box)).extract_text() or ''
                if ' '.join(raw.split()) != ' '.join(row['native_text'].split()):
                    raise ValueError(f'Source crop changed: {row["id"]}')
                lines = [line.strip() for line in raw.splitlines() if line.strip()]
                fields = row['observations']
                first, last = fields['source_axis_slots']
                listed_day = fields['day'][:2]
                located_day = min(days, key=lambda label: abs(days[label] - (box[1]+box[3])/2)) if days else None
                time_match = bool(axis and axis[0][first-1] == fields['start_time'] and axis[1][last-1] == fields['end_time'])
                reasons = []
                if located_day != listed_day or not time_match:
                    reasons.append('Reconcile printed grid day or clock association')
                else:
                    counts['native_weekday_and_clock_agreement'] += 1
                venue = lines[-1] if len(lines) > 1 and not TYPE.match(lines[-1]) and ROOM.fullmatch(lines[-1]) else None
                course = ' '.join(lines[:-1] if venue else lines)
                type_match = TYPE.match(course)
                label = type_match[1].lower() if type_match else None
                if label:
                    course = course[type_match.end():]
                if venue:
                    reasons.append('Standalone room-shaped final line separated from course')
                    counts['venue_proposals'] += 1
                elif len(lines) > 1:
                    reasons.append('Wrapped or unclassified tail. Check ownership and any venue in source')
                if label == 'online':
                    reasons.append('Online is a mode cue. Class type still unresolved')
                if any(';' in line or ' / ' in line for line in lines):
                    reasons.append('Check separator for split/combined sessions')
                    counts['split_review_flags'] += 1
                class_type = {'lab':'Practical','lec':'Lecture','lecture':'Lecture','tutorial':'Tutorial','practical':'Practical'}.get(label)
                if class_type:
                    counts['session_type_proposals'] += 1
                references.append({'record_id': row['id'], 'pdf_page': number, 'packet_page': packet_page,
                                   'pdf_box': json.dumps(box), 'native_source': raw, 'proposed_course_name': course,
                                   'course_code_state': 'UNRESOLVED_VERIFY_OFFICIAL_CODE_OR_SOURCE_ABSENCE',
                                   'weekday': fields['day'], 'start_time': fields['start_time'], 'end_time': fields['end_time'],
                                   'native_axis_check': 'MATCH' if located_day == listed_day and time_match else 'REVIEW',
                                   'room_value': venue or '', 'room_state': 'PROPOSED_PRESENT' if venue else 'UNRESOLVED',
                                   'type_value': class_type or '', 'type_state': 'PROPOSED_PRESENT' if class_type else 'UNRESOLVED',
                                   'lecturer_state': 'NO_EXPLICIT_ATTRIBUTION_IN_CROP_VERIFY_SOURCE_ABSENCE',
                                   'timetable_cohort': row['cohort'], 'class_section_state': 'UNRESOLVED_COHORT_IS_NOT_CLASS_SECTION',
                                   'date_recurrence_weeks_exclusions_state': 'UNRESOLVED_EDITION_AND_COHORT_AUTHORITY',
                                   'segmentation_proposal': 'REVIEW_SPLIT_OR_MERGE' if any('separator' in why for why in reasons) else 'ONE_CANDIDATE_REGION_VERIFY_SESSION_COUNT',
                                   'proposed_reason': '. '.join(reasons) or 'Native cell and printed row/axis support the proposal', **return_fields})
            page.close()

    target = PRIVATE / 'primary_review_v1'
    target.mkdir()
    with pdfium.PdfDocument(args.source) as original, pdfium.PdfDocument.new() as subset:
        subset.import_pages(original, [page - 1 for page in sorted(by_page)])
        subset.save(target / 'Original_Development_Pages.pdf')
    write_csv(target/'Review_217.csv', references, list(references[0]))
    write_csv(target/'Full_Page_Completeness.csv', pages, list(pages[0]))
    write_csv(target/'Unbound_Native_Body_Words.csv', gaps, ['pdf_page', 'packet_page', 'word', 'pdf_box', *return_fields])
    (target/'Read_First.txt').write_text('Primary verification only. Review all original pages including omitted, linked, merged and empty-day cases. Record observed fields or source-backed absence, correct proposed values, and keep unresolved authority explicit. These AI-assisted drafts have no verified Gold status. Use PDF crop coordinates and original page number. Do not assume 217 final events. Separate independent audit applies only where required.\n', encoding='utf-8')
    files = {file.name: sha(file) for file in sorted(target.iterdir())}
    with ZipFile(target/'Development_Primary_Review.zip', 'x', ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(target/name, name)
    with ZipFile(target/'Development_Primary_Review.zip') as archive:
        assert archive.testzip() is None
    result = {'development_pages': len(pages), 'review_rows': len(references), 'source_sha256': source_hash,
              'full_page_scans': len(pages), 'unbound_native_body_words': len(gaps), 'field_proposals': counts,
              'independently_verified': 0, 'primary_confirmation': None, 'formal_gold': False,
              'package_path': (target/'Development_Primary_Review.zip').relative_to(ROOT).as_posix(),
              'package_sha256': sha(target/'Development_Primary_Review.zip'), 'member_hashes': files}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
