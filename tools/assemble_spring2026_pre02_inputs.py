"""Materialize the available Spring 2026 PRE-02 inputs without granting release."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.research.integrity import file_sha256, safe_path
from backend.research.models import Artifact, ResearchBundle, SourcePage, SourceTimetable
from backend.research.spring2026_pre02 import documented_axes
from backend.research.spring2026_release import DEVELOPMENT_PAGES, FileEvidence, SPRING2026_SOURCE_SHA256
from backend.research.workflow import REGISTERED_CONDITIONAL_FIELDS
from backend.review.selection import REQUIRED_ARTIFACTS, TAU_GRID

HANDOVER = ROOT / 'outputs/Chapter56_Experiment_Handover'
EXECUTION = HANDOVER / 'Final_Research_Execution'


def read(path):
    return json.loads(path.read_bytes())


def table(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def save(path, content):
    with path.open('x', encoding='utf-8') as file:
        json.dump(content, file, indent=2, ensure_ascii=False)
        file.write('\n')
    return evidence(path)


def evidence(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': file_sha256(path)}


def checked(record):
    item = FileEvidence.model_validate(record)
    item.verify(ROOT)
    return safe_path(ROOT, item.path)


def artifact(ident, kind, item):
    return Artifact(artifact_id=ident, kind=kind, relative_path=item['path'],
                    sha256=item['sha256'], origin='AUTHENTIC')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--original-source', required=True, type=Path)
    parser.add_argument('--matcher', required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(ROOT / 'data/private_review'):
        parser.error('Source and reference artifacts require private custody')
    intake = read(EXECUTION / 'dataset_configuration_seal_intake.json')
    finalized = intake['verified_development_input_freeze']['finalized_source_reference']
    csv_path = checked(finalized['review'])
    labels_path = checked(finalized['frozen_source_labels'])
    oracle_path = checked(finalized['controlled_oracle'])
    venue_policy = EXECUTION / 'pre02_unknown_venue_policy.json'
    decision_file = EXECUTION / 'supervisor_confirmed_decisions.json'
    decisions = read(decision_file)
    partition_file = HANDOVER / 'Spring2026_Dataset_Preparation/partition_proposal.csv'
    allocation = table(partition_file)
    indexed = {int(r['page']): r for r in allocation}
    source_hash = file_sha256(args.original_source)
    if source_hash != SPRING2026_SOURCE_SHA256:
        raise ValueError('Original PDF identity differs from the reviewed COMSATS source')
    gold = {r['record_id']: r for r in read(labels_path)['rows']}
    review = table(csv_path)
    if len(gold) != 217 or set(gold) != {r['record_id'] for r in review}:
        raise ValueError('The exact reviewed 217-session frame is required')
    counts = Counter(int(r['pdf_page']) for r in review)
    if set(counts) != DEVELOPMENT_PAGES:
        raise ValueError('The exact 20-page development frame is required')
    oracle = read(oracle_path)
    if len(oracle['rows']) != 237 or set(oracle['initial_snapshots']) != {f'page_{p:03d}' for p in counts}:
        raise ValueError('Controlled oracle coverage differs from the source frame')
    out.mkdir()
    original = out / 'original_comsats.pdf'
    shutil.copyfile(args.original_source, original)
    if file_sha256(original) != source_hash:
        raise ValueError('Preserved source bytes differ')
    matcher = out / 'strict_matcher.py'
    shutil.copyfile(args.matcher, matcher)
    if file_sha256(args.matcher) != file_sha256(matcher):
        raise ValueError('Preserved scoring module differs')
    frozen_matcher = evidence(matcher)

    capture_seal = HANDOVER / 'field_binding_final/inference_seal.json'
    entries = sorted(read(capture_seal)['files'], key=lambda r: r['page'])
    if [r['page'] for r in entries] != sorted(counts):
        raise ValueError('The sealed capture list does not match development')
    captures = []
    for entry in entries:
        page = entry['page']
        bound = checked({'path': (HANDOVER / entry['path'].replace('\\', '/')).relative_to(ROOT).as_posix(),
                         'sha256': entry['sha256']})
        raw = HANDOVER / f'extraction/captures/page_{page:03d}.json'
        packet = read(raw)['packet']
        raster = HANDOVER / f'inputs/page_{page:03d}.png'
        if file_sha256(raster) != packet['source']['content_sha256']:
            raise ValueError(f'Capture and raster provenance differs on page {page}')
        measured = read(bound)['readings']
        if measured['status'] != 'COMPLETED' or len(measured['regions']) != counts[page]:
            raise ValueError(f'Candidate acquisition does not cover source page {page}')
        captures.append({'page_id': f'page_{page:03d}', 'partition': 'development',
                         'source_pdf_sha256': source_hash, 'raster': evidence(raster),
                         'raw_capture': evidence(raw), 'stacked_capture': evidence(bound)})
    frame = save(out / 'development_capture_index.json', {'pages': captures, 'stacked_seal': evidence(capture_seal)})
    artifacts = {
        'source': ('original_source', evidence(original)), 'decision_receipt': ('approval_receipt', evidence(decision_file)),
        'partition_proposal': ('split_proposal', evidence(partition_file)),
        'approved_review': ('historical_review', finalized['approved_review_before_finalization']),
        'finalized_csv': ('source_reference', finalized['review']), 'reference_labels': ('source_reference', finalized['frozen_source_labels']),
        'oracle': ('controlled_calendar_oracle', finalized['controlled_oracle']),
        'venue_exception': ('protocol_amendment', evidence(venue_policy)), 'matcher': ('scorer', frozen_matcher),
        'capture_index': ('capture_index', frame),
    }
    pages = []
    for page in sorted(counts):
        row = indexed.get(page)
        dept = row['programme'] if row else next(r['timetable_cohort'].split('-')[1] for r in review if int(r['pdf_page']) == page)
        group = row['group'] if row else None
        pages.append(SourcePage(page_id=f'page_{page:03d}', source_id='comsats-sp26-edition',
                                source_document_id='comsats-sp26-classes-20260413-1730', page_number=page,
                                partition='development', timetable_bearing=True, dependency_group=group,
                                programme_family=dept, timetable_id=next(x['timetable_cohort'] for x in review
                                                                        if int(x['pdf_page']) == page),
                                metadata_evidence_ids=('source', 'reference_labels')))
    candidate_bundle = ResearchBundle(
        origin='AUTHENTIC',
        sources=(SourceTimetable(source_id='comsats-sp26-edition', source_document_id='comsats-sp26-classes-20260413-1730',
                                 institution='COMSATS University Islamabad Lahore', programme='Multiple',
                                 semester='Spring 2026', academic_year='2026', original_filename=args.original_source.name,
                                 source_path=evidence(original)['path'], original_sha256=source_hash,
                                 source_format='PDF', page_count=270, template_family='COMSATS stacked clock',
                                 acquisition_channel='Official COMSATS Lahore website', metadata_evidence_ids=('source',)),),
        pages=tuple(pages), artifacts=tuple(artifact(name, kind, item) for name, (kind, item) in artifacts.items()))
    bundle = save(out / 'pre01_evidence_bundle.json', candidate_bundle.model_dump(mode='json'))
    settings = {'max_field_spans': 12, 'max_field_values': 8, 'max_edges_per_group': 64,
                'max_component_groups': 12, 'max_assignments': 250000, 'max_operations': 2000000,
                'watchdog_seconds': 30.0, 'route_support_tables': {'ocr': [(u, u) for u in range(0, 10001, 500)]},
                'provenance_min_support_units': 5000, 'typical_relation_min_units': 5000}
    binds = {'evidence': frame, 'scoring': frozen_matcher,
             'candidates': evidence(ROOT / 'backend/research/stacked_grid_ocr.py'),
             'rules': evidence(ROOT / 'config/m4-development.json'),
             'routing': evidence(ROOT / 'backend/review/registration.py'),
             'calendar': finalized['controlled_oracle'],
             'baselines': evidence(HANDOVER / 'baselines/plan.json')}
    axes = documented_axes()
    field_gate = sorted(REGISTERED_CONDITIONAL_FIELDS | {'start_time', 'end_time', 'source_timezone'})
    # Validate the approved settings and full registry without creating hashes for
    # missing release artifacts or instantiating formal run configurations.
    from backend.reconstruction.models import development_settings
    for wx, wr, wc, omission, p01, p02, wp in axes:
        if wp != 10000:
            raise ValueError('D5 routing penalty changed')
        development_settings(**settings, base_weights=dict(extraction=wx, relations=wr, completeness=wc),
                             omission_cost_units=omission, soft_weights={'P01': p01, 'P02': p02})
    spec = save(out / 'd5_production_specification.json', {
        'status': 'EXISTING_INPUTS_BOUND_FORMAL_RELEASE_INCOMPLETE',
        'decision_receipt': evidence(decision_file), 'bundle': bundle, 'development_capture_index': frame,
        'source_reference': finalized['frozen_source_labels'], 'oracle': finalized['controlled_oracle'],
        'unknown_venue_policy': evidence(venue_policy), 'matcher': frozen_matcher,
        'settings': settings, 'required_accept_fields': field_gate, 'tau_grid': TAU_GRID,
        'registered_configuration_count': len(axes), 'artifact_bindings': binds,
        'unbound_configuration_artifacts': sorted(REQUIRED_ARTIFACTS - binds.keys()),
        'authoritative_gold': None, 'pre01_closure': None, 'approved_amendment': None,
        'd2_recorded_staged_scope': decisions['decisions']['D2']['development_only_closure_explicitly_selected'],
        'd2_recorded_audit_frame': decisions['decisions']['D2']['audit_frame_explicitly_selected'],
    })
    print(json.dumps({'pre01_evidence_bundle': bundle, 'd5_specification': spec, 'development_pages': len(pages),
                      'sessions_bound': len(gold), 'settings_tuples_validated': len(axes),
                      'formal_configurations_executed': 0, 'formal_thresholds_evaluated': 0}))


if __name__ == '__main__':
    main()
