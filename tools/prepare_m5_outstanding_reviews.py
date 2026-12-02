"""Build portable review packets from the exact previously authorised M5 output."""

import csv
import hashlib
import html
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.analysis.grounded import validate_output
from backend.analysis.local_choice import feasible_slot_exists
from backend.reconstruction.models import digest
from tools.rq23_development_inputs import ROOT, read


H = ROOT / 'outputs/Chapter56_Experiment_Handover'
P = ROOT / 'data/private_review'
OUT = P / 'Formal_Research_Closure_20261202'
PACK = OUT / 'Review_Package'
PHASE3 = P / 'Research_Phase3_20261201'
PHASE4 = P / 'Research_Phase4_20261201/Claim_Review'
FROZEN = P / 'Spring2026_Formal_v1/r005/frozen_requests.json'
SCHEDULES = H / 'PRE01_Final_Closure/complete_schedule_manifest_v1.json'
SPRING = P / 'Spring2026_PRE02_Binding/original_comsats.pdf'
APPLICATION = H / 'Research_Final_Freeze_20261201/Prospective_Execution_v1'
ADOPTION = APPLICATION / 'Confirmed_Amendment_Agreement.json'
CLAIM_PROVENANCE = H / 'Research_Phase4_20261201/claim_consolidation.json'
SOURCE_SHA = '33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c'


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def write_json(path, obj):
    with path.open('x', encoding='utf-8') as output:
        json.dump(obj, output, indent=2)
        output.write('\n')


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


def write_csv(path, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def page(title, content):
    safe = html.escape(title)
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{safe}</title><style>'
            'body{font:1rem/1.6 system-ui,sans-serif;margin:2rem auto;padding:0 1rem;max-width:52rem}'
            'h1{line-height:1.2}li{margin:.55rem 0}a{color:#145098}small{color:#454b53}'
            '</style><body>' + f'<h1>{safe}</h1>{content}</body></html>')


def check_bound(item):
    path = ROOT / item['path']
    if sha(path) != item['sha256']:
        raise ValueError(f'FROZEN_INPUT_CHANGED: {path.name}')
    return path


def scoring_input_digests():
    files = [
        PHASE3 / 'condition_key_researcher_only.csv',
        PHASE4 / 'Unique_Claim_Review.csv',
        PHASE4 / 'Occurrence_Map.csv',
    ]
    return {file.relative_to(ROOT).as_posix(): sha(file) for file in files}


def eligibility(directory, role, binding):
    write_csv(directory / 'Role_Eligibility.csv', [{
        'role': role, 'assignment_digest': binding, 'actual_reviewer': '',
        'review_date_iso': '', 'eligibility_statement_confirmed_yes': '',
    }])


def pack_zip(directory):
    archive = directory.with_suffix('.zip')
    with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as output:
        for file in sorted(directory.iterdir()):
            output.write(file, arcname=file.name)
    return archive


def copy_asset(name, directory):
    source = PHASE3 / 'Human_Review' / name
    with (directory / name).open('xb') as output:
        output.write(source.read_bytes())


def prepare():
    check_bound(read(ADOPTION)['amendment'])
    claim = read(CLAIM_PROVENANCE)
    for bound in [claim['original'], *claim['files']]:
        check_bound(bound)
    units = csv_rows(PHASE4 / 'Unique_Claim_Review.csv')
    mapping = csv_rows(PHASE4 / 'Occurrence_Map.csv')
    if len(units) != 517 or len(mapping) != 1474 or any(row['actual_label'] for row in units):
        raise ValueError('EXISTING_CLAIM_RETURNS_REQUIRE_RECONCILIATION')
    key = csv_rows(PHASE3 / 'condition_key_researcher_only.csv')
    if len(key) != 60 or len({(x['masked_id'], x['label']) for x in key}) != 60:
        raise ValueError('FROZEN_MASK_KEY_CHANGED')
    for row in key:
        name = f"Case_{row['masked_id']}_{row['label']}.html"
        if sha(PHASE3 / 'Human_Review' / name) != row['output_sha256']:
            raise ValueError('FROZEN_MASKED_OUTPUT_CHANGED')
    ratings = csv_rows(PHASE3 / 'Human_Review/Ratings_Blank.csv')
    if len(ratings) != 120 or any(row['usefulness_1_to_5'] for row in ratings):
        raise ValueError('EXISTING_RATINGS_REQUIRE_RECONCILIATION')
    schedules = {row['schedule_id']: row for row in read(SCHEDULES)['schedules']}
    requests = {row['masked_id']: row for row in read(FROZEN)}
    contexts = read(H / 'Research_Phase3_20261201/human_context_manifest.json')['contexts']
    if {check_bound(entry).name for entry in contexts} != {f'Context_{case}.html' for case in requests}:
        raise ValueError('FROZEN_CONTEXT_CHANGED')
    if (sha(SPRING) != SOURCE_SHA or len(requests) != 20 or len(schedules) != 20
            or set(schedules) != {item['source_schedule'] for item in requests.values()}):
        raise ValueError('M5_SOURCE_BINDING_CHANGED')

    PACK.mkdir(parents=True, exist_ok=False)
    claims_folder = PACK / 'Claim_Checker'
    claims_folder.mkdir()
    # Use the exact authorised source pages only. The composite is a review
    # convenience, independently linked to the numbered issuer PDF pages.
    import pypdfium2
    issuer = pypdfium2.PdfDocument(SPRING)
    folios = pypdfium2.PdfDocument.new()
    case_links = []
    objective = []
    try:
        for case, request in sorted(requests.items()):
            schedule = schedules[request['source_schedule']]
            if not schedule['eligible'] or not schedule['source_complete']:
                raise ValueError('M5_INELIGIBLE_EXISTING_CASE')
            pages = [int(p.split('_')[1]) for p in schedule['source_page_ids']]
            first = len(folios) + 1
            folios.import_pages(issuer, [p - 1 for p in pages])
            case_links.append({
                'case': case, 'original_pdf_pages': pages,
                'review_pdf_pages': list(range(first, len(folios) + 1)),
            })
            copy_asset(f'Context_{case}.html', claims_folder)
            record = read(PHASE3 / 'cohort' / f'{case}.json')
            ref = check_bound(request['reference_binding'])
            if (check_bound(record['reference_binding']).resolve() != ref.resolve()
                    or record['payload_digest'] != digest(request['provider_payload'])
                    or record['payload'] != request['provider_payload']):
                raise ValueError('M5_EXACT_OUTPUT_OR_INPUT_CHANGED')
            result = record['model']
            raw = {'claims': [{k: row[k] for k in ('fact_id', 'value')} for row in result['claims']],
                   'recommendations': [{k: row[k] for k in ('window_id', 'activity')}
                                       for row in result['recommendations']],
                   'no_window': result['no_window']}
            checked = validate_output(raw, record['payload'])
            if checked != result:
                raise ValueError('M5_SAVED_OUTPUT_VALIDATION_DIFFERS')
            objective.append({'case': case, 'feasible': feasible_slot_exists(record['payload']),
                              'validated_actionable_windows': len(checked['recommendations']),
                              'body_bound_to_source_sha256': SOURCE_SHA,
                              'phase3_output_sha256': sha(PHASE3 / 'cohort' / f'{case}.json')})
        folios.save(claims_folder / 'Source_Folios.pdf')
    finally:
        folios.close()
        issuer.close()

    claims = [{**{k: row[k] for k in ('review_unit_id', 'case_id', 'semantic_type', 'value')},
               'actual_label': '', 'adjudication': ''} for row in units]
    write_csv(claims_folder / 'Claim_Checks.csv', claims)
    claim_binding = digest([claims, case_links, claim['files'], SOURCE_SHA])
    eligibility(claims_folder, 'CHECKER', claim_binding)
    links = ''.join(
        f'<li>{c["case"]} · <a href="Context_{c["case"]}.html">frozen assessment context</a> · '
        f'<a href="Source_Folios.pdf#page={c["review_pdf_pages"][0]}">printed source '
        f'{html.escape(", ".join(map(str, c["original_pdf_pages"])))}</a></li>'
        for c in case_links
    )
    (claims_folder / 'Start.html').write_text(page('Independent claim and window review',
        '<p>Accept this role only if you were independent of configuring the generator and '
        'did not prepare the claims you will judge. You cannot also supply usefulness ratings '
        'for this study. If eligible, confirm the statement in Role_Eligibility.csv with '
        'your actual identity and review date.</p>'
        '<p>Open <a href="Claim_Checks.csv">Claim_Checks.csv</a> and use the case references below. '
        'Judge each distinct unit as SUPPORTED, CONTRADICTED, or UNVERIFIABLE. Use direct '
        'source derivation and the controlled availability, occurrence dates and buffer in the case. '
        'For a recommendation, verify the time bounds and the printed schedule. Record the '
        'evidence used or the reason it was insufficient in adjudication. Machine proposals '
        'are withheld from the checker.</p>'
        '<p>Return the completed claim and eligibility CSV files. Unfinished rows can be left '
        'blank and will remain missing.</p><ol>' + links + '</ol>'), encoding='utf-8')

    files = {'CHECKER': pack_zip(claims_folder)}
    assignment = {}
    for role in ('R1', 'R2'):
        directory = PACK / f'Usefulness_{role}'
        directory.mkdir()
        primary = {(r['masked_id'], r['label']): r for r in key if r['condition'] in {'AI', 'C1'}}
        rows = [r for r in ratings if r['rater_id'] == role and (r['case_id'], r['output_label']) in primary]
        if len(rows) != 40 or len({r['case_id'] for r in rows}) != 20:
            raise ValueError('EXPECTED_EXACT_40_MASKED_RATINGS')
        rows.sort(key=lambda r: (r['case_id'], r['output_label']))
        binding = digest([[r['case_id'], r['output_label'], primary[r['case_id'], r['output_label']]['output_sha256']]
                          for r in rows])
        assignment[role] = {'assignment_digest': binding,
                            'expected_rows': [[row['case_id'], row['output_label']] for row in rows]}
        eligibility(directory, role, binding)
        form = [{k: row[k] for k in ('case_id', 'output_label', 'file', 'usefulness_1_to_5',
                                    'reason', 'condition_guess', 'guess_confidence_1_to_5')} for row in rows]
        write_csv(directory / 'Ratings.csv', form)
        for row in rows:
            expected = f'Case_{row["case_id"]}_{row["output_label"]}.html'
            if row['file'] != expected:
                raise ValueError('MASKED_RATING_FILE_CHANGED')
            copy_asset(expected, directory)
        for case in sorted(requests):
            copy_asset(f'Context_{case}.html', directory)
        links = ''.join(
            f'<li>{case} · <a href="Context_{case}.html">context</a> · ' +
            ' · '.join(f'<a href="{row["file"]}">Output {row["output_label"]}</a>'
                       for row in rows if row['case_id'] == case) + '</li>'
            for case in sorted(requests)
        )
        (directory / 'Start.html').write_text(page('Independent masked usefulness review',
            '<p>Accept this role only if you are a current or former university student, '
            'have used a weekly academic timetable for at least one completed semester, '
            'can interpret class identity and timed entries, and did not implement the '
            'system, annotate the corpus, verify its schedules or check its claims. '
            'Work independently and confirm eligibility with your name and date.</p>'
            '<p>Read each context and the two outputs in the listed mask order. Use '
            '<a href="Ratings.csv">Ratings.csv</a> to record your own score and a short reason. '
            'Guess whether the response is facts-only or includes analysis assistance. '
            'Use UNSURE when needed and enter guess confidence from 1 to 5.</p>'
            '<ol><li>Misleading or unusable.</li><li>Materially unclear or weakly relevant.</li>'
            '<li>Understandable but generic or weakly actionable.</li>'
            '<li>Clear, relevant and actionable, with minor limitations.</li>'
            '<li>Exceptionally clear, directly actionable and free of unsupported content.</li></ol>'
            '<p>Return Ratings.csv and Role_Eligibility.csv. Leave unavailable responses blank.</p>'
            '<h2>Twenty paired cases</h2><ol>' + links + '</ol>'), encoding='utf-8')
        files[role] = pack_zip(directory)

    write_json(OUT / 'm5_review_binding.json', {
        'scope': 'M5_EXACT_EXISTING_20_OUTPUTS_POST_EXPOSURE',
        'registered_formal_release': False, 'case_sources': case_links,
        'source_folios_sha256': sha(claims_folder / 'Source_Folios.pdf'),
        'manifest': {'checker_digest': claim_binding, 'raters': assignment},
        'claim_units': len(units), 'mapped_occurrences': len(mapping),
        'primary_ratings_due': sum(len(a['expected_rows']) for a in assignment.values()),
        'independent_reviews_received': 0, 'exact_objective_precheck': objective,
        'zip_sha256': {role: sha(path) for role, path in files.items()},
        'scoring_inputs': scoring_input_digests(),
        'source_file_sha256': sha(SPRING), 'release_authority_sha256': sha(ADOPTION),
    })
    print('Created three outstanding independent review packets', len(units), len(mapping), '80 primary ratings')


if __name__ == '__main__':
    prepare()
