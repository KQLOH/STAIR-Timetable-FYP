"""Freeze the explicitly confirmed development reference and assemble PRE-02."""

import csv
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models.evidence import EvidenceSpan
from backend.models.event import EventContent, EventRevision, FieldObservation
from backend.research.integrity import file_sha256
from backend.research.models import (
    Artifact, Assignment, Attestation, FreezeRecord, PageInventory, PageWorkflow,
    Person, ProvisionalAnnotation, ReconciliationLink, ResearchBundle, SessionLabel,
    SourceRegion, SourceSession, Submission,
)
from backend.research.readiness import REQUIRED_FREEZE_KINDS
from backend.research.spring2026_release import verify_pre01
from backend.research.workflow import (
    REGISTERED_CONDITIONAL_FIELDS, assign_roles, export_gold_manifest, submit, verify_reference,
)
from backend.review.selection import REQUIRED_ARTIFACTS
from tools.spring2026_evaluation import checked, read

BASE = ROOT / 'data/private_review/Spring2026_PRE02_Binding'
HANDOVER = ROOT / 'outputs/Chapter56_Experiment_Handover'
INTAKE = HANDOVER / 'Final_Research_Execution/dataset_configuration_seal_intake.json'
ORIGINAL_CAPTURE = Path(r'C:/Users/Asus/Documents/FYP/outputs/Chapter56_CUI_Spring2026_Reserve/CUI_Lahore_Spring2026_Classes.pdf')
TEAM = 'HS-KQ-team-as-reported-by-project-owner'
OWNER = 'project-owner-via-chat'


def ref(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': file_sha256(path)}


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    return ref(path)


def artifact(name, kind, binding):
    return Artifact(artifact_id=name, kind=kind, relative_path=binding['path'], sha256=binding['sha256'], origin='AUTHENTIC')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def wire(row, span, registry_hash):
    weekday = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
    content = EventContent(course_name=row['proposed_course_name'],
                           day_of_week=weekday.index(row['weekday']) + 1, start_time=row['start_time'],
                           end_time=row['end_time'], session_type=row['type_value'] or None,
                           cohort_id=row['timetable_cohort'], location=row['room_value'] or None)
    observations = []
    scoped_absence = {
        'course_code', 'lecturer', 'section', 'recurrence', 'teaching_weeks', 'excluded_weeks',
        'session_type', 'location',
    }
    for name in EventContent.model_fields:
        value = getattr(content, name)
        if value is not None:
            observations.append(FieldObservation(field_name=name, state='PRESENT', evidence_ids=(span.evidence_id,)))
        elif name == 'location' and row['room_state'] == 'UNRESOLVED_PRINTED_ALTERNATIVES':
            observations.append(FieldObservation(field_name=name, state='UNRESOLVED', evidence_ids=(span.evidence_id,),
                                                  raw_value=row['native_source'].splitlines()[-1]))
        elif name in scoped_absence:
            observations.append(FieldObservation(field_name=name, state='SOURCE_ABSENT', evidence_ids=(span.evidence_id,),
                justification='No explicit value in the reviewed printed timetable. This makes no claim about actual institutional occurrences.'))
        else:
            observations.append(FieldObservation(field_name=name, state='MISSING'))
    return EventRevision(
        revision_id=uuid5(NAMESPACE_URL, f'{row["source_session_id"]}:{registry_hash}'),
        source_document_id=span.source_document_id, method_id='source_backed_human_correction_m2',
        configuration_digest=registry_hash, content=content, observations=tuple(observations))


def main():
    intake = read(INTAKE)
    amendment_path = checked(ROOT, intake['approved_scope']['amendment'])
    amendment_sha = file_sha256(amendment_path)
    spec = read(BASE / 'd5_production_specification.json')
    old = ResearchBundle.model_validate(read(BASE / 'pre01_evidence_bundle.json'))
    past = intake['verified_development_input_freeze']['finalized_source_reference']
    rows = read_csv(checked(ROOT, past['review']))
    original = checked(ROOT, {'path': old.sources[0].source_path, 'sha256': old.sources[0].original_sha256})
    if file_sha256(ORIGINAL_CAPTURE) != file_sha256(original):
        raise ValueError('Archived original PDF changed')
    capture_date = datetime.fromtimestamp(ORIGINAL_CAPTURE.stat().st_mtime, ZoneInfo('Asia/Kuala_Lumpur')).date()
    out = BASE / 'authorized_development_v2'
    out.mkdir()
    recorded = datetime.now(timezone.utc)

    def att(actor, *ids):
        return Attestation(actor_id=actor, recorded_at=recorded, evidence_ids=ids, origin='AUTHENTIC')

    user_record = save(out/'project_owner_confirmation.json', {
        'recorded_at': recorded.isoformat(), 'channel': 'project owner in this chat',
        'post_review_statement': 'HS and KQ confirm and approve all post-review label changes, including the 37 title corrections, 31 newly identified venue values and absent-field dispositions.',
        'source_use_statement': 'I also confirm that the COMSATS PDF may be used for our academic research.',
        'authorized_stage': 'PRE-01 development closure and PRE-02',
        'reviewers': ['HS', 'KQ'], 'individual_confirmation_dates': None,
        'external_permission_claimed': False, 'authorized_source': ref(original), 'finalized_label_csv': past['review'],
        'post_review_changes': ref(BASE/'post_review_label_changes.csv'), 'recorded_history': 'Preserve indexed development history; undocumented access unknown.',
    })
    proof_types = {
        'team-identity': 'identity_confirmation', 'team-role': 'role_approval', 'review-verification': 'verification_record',
        'owner-academic-use': 'source_use_permission', 'owner-development-freeze': 'gold_freeze_approval',
        'owner-development-closure': 'pre01_closure_approval', 'development-access-review': 'access_history_review',
    }
    proofs = [artifact(key, kind, user_record) for key, kind in proof_types.items()]
    review = att(TEAM, 'review-verification', 'registered-field-registry', 'venue_exception', 'finalized_csv')
    assign = att(OWNER, 'team-role', 'approved-spring26-amendment')
    person = Person(actor_id=TEAM, identity_evidence_ids=('team-identity',), origin='AUTHENTIC')
    roles = (Assignment(role='PRIMARY', actor_id=TEAM, approved_by=assign),)
    source = old.sources[0].model_copy(update={
        'captured_on': capture_date, 'usage_permission': 'RESTRICTED_ACADEMIC',
        'permission_evidence_ids': ('owner-academic-use',),
        'metadata_evidence_ids': ('source', 'spring26-access-provenance'),
    })
    metadata = save(out/'capture_metadata.json', {
        'date': capture_date.isoformat(), 'basis': 'Last-write date of the digest-matched original archived PDF; no separate HTTP retrieval timestamp supplied.',
        'source': ref(original),
    })
    proofs.append(artifact('archive-capture-metadata', 'source_metadata', metadata))
    source = source.model_copy(update={'metadata_evidence_ids': (*source.metadata_evidence_ids, 'archive-capture-metadata')})
    registry = next(a for a in old.artifacts if a.artifact_id == old.field_registry_artifact_id)
    workflows, reconciliations, prior = [], [], []
    for page in old.pages:
        sessions, regions, spans, labels = [], [], [], []
        for row in rows:
            if int(row['pdf_page']) != page.page_number:
                continue
            tag, sid = row['record_id'], row['source_session_id']
            x0, y0, x1, y1 = json.loads(row['pdf_box'])
            span = EvidenceSpan(evidence_id=f'cell:{tag}', source_document_id=source.source_document_id,
                route='native_pdf', raw_text=row['native_source'], page=page.page_number,
                bbox={'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 'coordinate_space': 'PDF_POINTS'})
            spans.append(span)
            sessions.append(SourceSession(session_id=sid, region_id=tag, page_id=page.page_id, evidence_ids=(span.evidence_id,)))
            regions.append(SourceRegion(region_id=tag, kind='SESSION', evidence_ids=(span.evidence_id,), session_ids=(sid,)))
            label = SessionLabel(label_id=tag, session_id=sid, revision=wire(row, span, registry.sha256))
            labels.append(label)
            prior.append(ProvisionalAnnotation(annotation_id=tag, page_id=page.page_id, original_artifact_id='approved_review'))
            reconciliations.append(ReconciliationLink(session_ids=(sid,), annotation_ids=(tag,), disposition='CORRESPONDENCE',
                recorded_by=review, reason='Original approved cell ID retained; post-review corrections confirmed by owner on behalf of HS/KQ.'))
        inv = PageInventory(page_id=page.page_id, source_sha256=source.original_sha256, evidence=tuple(spans),
                            regions=tuple(regions), sessions=tuple(sessions), recorded_by=review, coverage_attestation=review)
        workflow = PageWorkflow(page_id=page.page_id, source_id=source.source_id, source_sha256=source.original_sha256, origin='AUTHENTIC')
        workflow = assign_roles(workflow, (person,), roles, assign)
        workflow = submit(workflow, Submission(submission_id=f'confirmed-team:{page.page_id}', role='PRIMARY',
                                                inventory=inv, labels=tuple(labels), submitted_by=review))
        workflows.append(verify_reference(workflow, inv, tuple((r.label_id, r.session_id) for r in labels), review,
            field_registry_artifact_id=registry.artifact_id, conditional_fields=tuple(sorted(REGISTERED_CONDITIONAL_FIELDS)),
            independently_audited=False, unknown_venue_policy_artifact_id='venue_exception'))
    workflows = tuple(workflows)
    gold = export_gold_manifest(workflows)
    if gold['verified_event_count'] != 217 or len(workflows) != 20:
        raise ValueError('Confirmed development Gold coverage mismatch')
    def dumped(values):
        return [v.model_dump(mode='json') for v in values]
    frozen_bodies = {
        'gold_manifest': gold, 'source_manifest': dumped((source,)), 'source_inventory': dumped(w.final_inventory for w in workflows),
        'raw_labels': [{'page_id': w.page_id, 'submissions': dumped(w.submissions)} for w in workflows],
        'reconciliation': dumped(reconciliations),
        'adjudication': [{'page_id': w.page_id, 'adjudications': []} for w in workflows],
        'exclusions': [], 'split_manifest': dumped(old.pages),
        'role_access_manifest': {'basis': 'AI-assisted team review confirmed by project owner', 'primary_team': ['HS','KQ'],
                                 'independent_validation_or_test_review_claimed': False, 'indexed_history': dumped(old.history_access),
                                 'unindexed_access': 'UNKNOWN', 'confirmation': user_record},
    }
    frozen = [artifact(f'frozen-{kind}', kind, save(out/f'{kind}.json', body)) for kind, body in frozen_bodies.items()]
    frozen.extend(a for a in old.artifacts if a.kind in {'annotation_guide','field_registry'})
    if {a.kind for a in frozen} != REQUIRED_FREEZE_KINDS - {'audit_sample', 'agreement'}:
        raise ValueError('Development freeze is incomplete')
    gold_binding = ref(out/'gold_manifest.json')
    bundle = old.model_copy(update={
        'sources': (source,), 'artifacts': (*old.artifacts, *proofs), 'inventories': tuple(w.final_inventory for w in workflows),
        'provisional_annotations': tuple(prior), 'reconciliation': tuple(reconciliations), 'workflows': workflows,
        'access_history_review': att(OWNER, 'development-access-review', 'spring26-access-provenance'),
        'gold_freeze': FreezeRecord(version='spring2026-dev-gold-v1', artifacts=tuple(frozen), dataset_digest=gold_binding['sha256'],
                                    frozen_by=att(OWNER,'owner-development-freeze','finalized_csv')),
        'closure_attestation': att(OWNER,'owner-development-closure','approved-spring26-amendment'),
    })
    _, report = verify_pre01(bundle, ROOT, amendment_path, amendment_sha, stage='development')
    save(out/'pre01_gate_report.json', report.model_dump(mode='json'))
    if report.status != 'READY':
        raise ValueError(', '.join(report.reason_codes))
    bundle_ref = save(out/'pre01_gold_bundle.json', bundle.model_dump(mode='json'))

    # Keep the calendar source/workflow scope independent from predictions. Score
    # the registered weekday alternative on the printed schedule, not scenario dates.
    fields = {'course_identity':'course_identity', 'weekday':'day_of_week', 'start':'start_time', 'end':'end_time',
              **{name:name for name in sorted(REGISTERED_CONDITIONAL_FIELDS)}}
    mandatory = ['course_identity','weekday','start','end']
    pages = {p.page_id:p for p in old.pages}
    refs = []
    for event in gold['events']:
        revision = event['label']['revision']
        states = {item['field_name']:item['state'] for item in revision['observations']}
        content = revision['content']
        projection = {}
        for key, field in fields.items():
            state = ('UNKNOWN' if states.get(field)=='UNRESOLVED' else states.get(field, 'PRESENT'))
            projection[key] = {'state':state, 'value':content.get(field) if field!='course_identity' else content['course_name']}
        p = pages[event['page_id']]
        refs.append({'id':event['reference_event_id'],'source_session_id':event['source_session_id'],
                     'scope':{'page_id':p.page_id,'timetable_id':p.timetable_id}, 'fields':projection})
    projection = save(out/'reference_projection.json', {'gold_sha256':gold_binding['sha256'],'gold_fields':fields,
                         'mandatory':mandatory, 'conditional':sorted(set(fields)-set(mandatory)), 'rows':refs})
    from tools.spring2026_capture_adapter import production_frames
    capture = production_frames(ROOT,out,spec,pages)
    code = save(out/'code_manifest.json', {'files':[ref(p) for p in sorted((ROOT/'backend').rglob('*.py'))],
                                          'runner':ref(ROOT/'tools/spring2026_evaluation.py')})
    bindings = {**spec['artifact_bindings'], 'code':code, 'evidence':capture, 'annotations':gold_binding}
    for key in ('provider','privacy','analysis'):
        bindings.setdefault(key, save(out/f'development_{key}_scope.json', {
            'stage':'PRE-02','scope':'offline development only','external_generation_or_mutation':False,
            'actual_component': 'none' if key=='provider' else 'local read-only input' if key=='privacy' else 'strict matcher and independent controlled final states',
        }))
    if set(bindings)!=REQUIRED_ARTIFACTS:
        raise ValueError(f'D5 artifact mismatch: {set(bindings)^REQUIRED_ARTIFACTS}')
    runtime = save(out/'d5_runtime.json', {'settings': spec['settings'], 'required_accept_fields':spec['required_accept_fields'],
                   'execution_workers':min(os.cpu_count() or 1, 12),'artifacts':{k:v['sha256'] for k,v in bindings.items()}})
    execution = save(out/'pre02_input.json', {'oracle':spec['oracle'],'matcher':spec['matcher'],'reference_projection':projection,
                                               'development_frame':capture,'d5_runtime':runtime,'configuration_files':bindings})
    print(json.dumps({'pre01':report.status,'gold_events':gold['verified_event_count'],'bundle':bundle_ref,'input':execution,
                      'amendment':ref(amendment_path),'confirmations':user_record}))


if __name__ == '__main__':
    main()
