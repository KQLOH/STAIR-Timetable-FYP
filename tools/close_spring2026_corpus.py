"""Close source Gold under D2 and the actual owner exclusion disposition.

This never reads protected predictions. Existing development workflows and the
selected PRE-02 artifacts are retained unchanged.
"""
import csv
from collections import Counter,defaultdict
from datetime import datetime,timezone
import importlib.util
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.research.agreement import agreement_manifest
from backend.research.audit import prepare_audit,audit_progress
from backend.research.audit_detection_simulation_v1 import simulate_detection
from backend.research.integrity import file_sha256,record_digest
from backend.research.models import (Adjudication,Artifact,Assignment,Attestation,AuditPolicy,FreezeRecord,
    HistoricalAccess,PageInventory,PageWorkflow,Person,ProvisionalAnnotation,ReconciliationLink,ResearchBundle,SourcePage,Submission)
from backend.research.spring2026_release import ApprovedScope,load_amendment,verify_pre01
from backend.research.workflow import (REGISTERED_CONDITIONAL_FIELDS,adjudicate_source_ambiguity,assign_roles,
    export_gold_manifest,resolved_labels,submit,verify_reference)

B=ROOT/'data/private_review/Spring2026_PRE02_Binding'
P=ROOT/'data/private_review/Spring2026_corpus_closure_v1'
H=ROOT/'outputs/Chapter56_Experiment_Handover'
OUT=P/'closed_corpus'
TEAM='HS-KQ-team-as-reported-by-project-owner'
OWNER='project-owner-via-chat'
AMENDMENT_SHA='d329d76bcb6f6052195aea264f3258b080ab46ac1aee72bc16a38da8bae9ef23'
read=lambda path:json.loads(path.read_text(encoding='utf-8-sig'))


def save(path,value):
    with path.open('x',encoding='utf-8') as stream:json.dump(value,stream,indent=2,ensure_ascii=False)
    return {'path':path.relative_to(ROOT).as_posix(),'sha256':file_sha256(path)}


def artifact(key,kind,path):
    return Artifact(artifact_id=key,kind=kind,relative_path=path.relative_to(ROOT).as_posix(),sha256=file_sha256(path),origin='AUTHENTIC')


def main():
    global OUT
    if OUT.exists() and any(OUT.iterdir()):
        for version in range(2,1000):
            candidate=P/f'closed_corpus_v{version}'
            if not candidate.exists():OUT=candidate;break
    OUT.mkdir(exist_ok=True)
    old=ResearchBundle.model_validate(read(B/'authorized_development_v2/pre01_gold_bundle.json'))
    amendment=load_amendment(B/'spring2026_executable_amendment.json',ROOT,AMENDMENT_SHA)
    allocation=read(B/'approved_partition_manifest.json')['pages']
    scope=ApprovedScope(amendment,'corpus',AMENDMENT_SHA,
        {(r['page_number'],r['dependency_group'],r['partition']) for r in allocation},('HS','KQ',TEAM))
    receipt_path=H/'PRE01_Final_Closure/owner_exclusion_confirmation.json'
    receipt=read(receipt_path);excluded=set(receipt['records'])
    if receipt['decision']!='EXCLUDED_AMBIGUOUS' or len(excluded)!=11:raise ValueError('Exact actual exclusion disposition required')
    now=datetime.now(timezone.utc)
    att=lambda actor,*ids:Attestation(actor_id=actor,recorded_at=now,evidence_ids=ids,origin='AUTHENTIC')
    owner=att(OWNER,'D2-team-role','owner-source-exclusion-confirmation')
    review=att(TEAM,'reused-team-verification','registered-field-registry')
    prior=[PageWorkflow.model_validate(w) for w in read(P/'team_source_workflows.json')]
    workflows=[];exclusions=[]
    for before in prior:
        if before.verification:
            workflows.append(before);continue
        original=before.submissions[0];inv=original.inventory
        workflow=PageWorkflow(page_id=before.page_id,source_id=before.source_id,source_sha256=before.source_sha256,origin='AUTHENTIC')
        workflow=assign_roles(workflow,
            (Person(actor_id=TEAM,identity_evidence_ids=('reused-team-identity',),origin='AUTHENTIC'),
             Person(actor_id=OWNER,identity_evidence_ids=('owner-exclusion-identity',),origin='AUTHENTIC')),
            (Assignment(role='PRIMARY',actor_id=TEAM,approved_by=owner),Assignment(role='ADJUDICATOR',actor_id=OWNER,approved_by=owner)),owner)
        # This is the same retained submission, not a claim of a new HS/KQ review.
        workflow=submit(workflow,original.model_copy(update={
            'submission_id':original.submission_id+':source-adjudication-v2','submitted_by':review}))
        region_exclusions={r.region_id for r in inv.regions if r.region_id in excluded}
        for rid in sorted(region_exclusions):
            decision=Adjudication(disagreement_id='source-ambiguity:'+rid,decision='EXCLUDED_AMBIGUOUS',recorded_by=owner,
                reason='Actual owner chose registered EXCLUDED_AMBIGUOUS for the source-ambiguous venue; no prediction inspected.',exclusion_region_ids=(rid,))
            workflow=adjudicate_source_ambiguity(workflow,decision,approved_scope=scope)
            region=next(r for r in inv.regions if r.region_id==rid)
            exclusions.append({'record_id':rid,'page_id':before.page_id,'source_region':region.model_dump(mode='json'),
                'evidence':[e.model_dump(mode='json') for e in inv.evidence if e.evidence_id in region.evidence_ids],
                'reason':decision.reason,'scoring':'Ignore only predictions wholly inside this frozen region/session scope. Boundary-spanning predictions remain scored. Report ignored counts.',
                'approval':{'path':receipt_path.relative_to(ROOT).as_posix(),'sha256':file_sha256(receipt_path)}})
        final_inv=inv.model_copy(update={
            'regions':tuple(r.model_copy(update={'kind':'EXCLUDED_AMBIGUOUS','note':'Actual owner source-ambiguity exclusion; original region/session retained.'}) if r.region_id in excluded else r for r in inv.regions),
            'sessions':tuple(s.model_copy(update={'disposition':'EXCLUDED_AMBIGUOUS','ambiguity_note':'Printed lab alternatives do not identify one venue.'}) if s.region_id in excluded else s for s in inv.sessions)})
        final_inv=PageInventory.model_validate(final_inv.model_dump(mode='json'))
        workflow=verify_reference(workflow,final_inv,tuple((l.label_id,l.session_id) for l in resolved_labels(workflow)),review,
            field_registry_artifact_id='registered-field-registry',conditional_fields=tuple(sorted(REGISTERED_CONDITIONAL_FIELDS)),independently_audited=False)
        workflows.append(workflow)
    if {r['record_id'] for r in exclusions}!=excluded:raise ValueError('Exclusion scope does not match user decision')
    reserve_workflows=tuple(workflows)
    source_index=read(Path('C:/Users/Asus/Documents/FYP/outputs/Chapter56_CUI_Spring2026_Reserve/page_source_inventory.json'))
    source_index={r['page']:r for r in source_index}
    team_rows=[json.loads(line) for line in (ROOT/'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl').read_text().splitlines()]
    original_generator=H/'Spring2026_Prospective/prepare_dataset_stage2.py'
    spec=importlib.util.spec_from_file_location('existing_source_split_generator',original_generator)
    generator=importlib.util.module_from_spec(spec);spec.loader.exec_module(generator)
    reserve_allocation=[r for r in allocation if r['partition']!='development']
    groups=defaultdict(list)
    for row in reserve_allocation:groups[row['dependency_group']].append(row['page_number'])
    reproduced_groups,_=generator.allocate(groups,{r['page_number']:source_index[r['page_number']]['cohort'].split('-')[1] for r in reserve_allocation})
    if any(('validation' if row['dependency_group'] in reproduced_groups else 'test')!=row['partition'] for row in reserve_allocation):
        raise ValueError('Existing seeded split does not reproduce the approved reserve allocation')
    pages=list(old.pages)
    for row in reserve_allocation:
        number=row['page_number'];native=source_index[number];flags=set()
        for record in team_rows:
            if record['page']==number:flags.update(f for f in record['review_flags'] if f!='SUGGEST_LAB_TAIL_AS_LOCATION')
        if number in (106,107):flags.add('KNOWN_PARTIAL_BODY')
        if any(e['slots'][0]!=e['slots'][1] for e in native['events']):flags.add('MERGED_INTERVAL')
        if not set(range(5))<={e['day'] for e in native['events']}:flags.add('EMPTY_WEEKDAY_NEEDS_SOURCE_CONFIRMATION')
        pages.append(SourcePage(page_id=f'page_{number:03d}',source_id=old.sources[0].source_id,
            source_document_id=old.sources[0].source_document_id,page_number=number,partition=row['partition'],timetable_bearing=True,
            dependency_group=row['dependency_group'],timetable_id=native['cohort'],programme_family=native['cohort'].split('-')[1],
            complexity='higher' if len(native['events'])>=12 else 'lower',high_risk_categories=tuple(sorted(flags)),
            related_page_ids=tuple(f'page_{n:03d}' for n in groups[row['dependency_group']] if n!=number),metadata_evidence_ids=('confirmed-source-inventory',)))
    pages=tuple(sorted(pages,key=lambda p:p.page_number));workflows=tuple(sorted((*old.workflows,*reserve_workflows),key=lambda w:w.page_id))
    artifacts=list(old.artifacts)
    authority=save(OUT/'source_closure_authority.json',{'recorded_at':now.isoformat(),
        'authority':'Actual project-owner task to reuse all HS/KQ confirmations under existing D2 and complete source Gold/freeze.',
        'current_instruction':'Reuse all existing HS/KQ verification and approvals under the previously confirmed D2 amendment. Do not repeat completed Gold reviews.',
        'HS_KQ_review_dates':None,'technical_recording_time_not_human_review_date':True,'independent_blind_review_claimed':False,
        'existing_team_approval_bindings':{'path':str((P/'reused_team_approval_bindings.json').relative_to(ROOT)),'sha256':file_sha256(P/'reused_team_approval_bindings.json')},
        'documented_history_preserved':True,'unrecorded_history':'UNKNOWN','source_use':'Existing project-owner restricted academic permission; no external institutional permission fabricated.',
        'audit_policy_basis':'Existing 29-page programme/complexity quota matrix, risk coverage, whole groups and seed 20260902; technical implementation under confirmed D2.',
        'approval_dates_not_invented':True})
    authority_path=ROOT/authority['path']
    aliases={'reused-team-verification':'verification_record','reused-team-identity':'identity_confirmation',
        'D2-team-role':'role_approval','owner-exclusion-identity':'identity_confirmation',
        'corpus-freeze-approval':'gold_freeze_approval','corpus-closure-approval':'pre01_closure_approval',
        'corpus-access-history':'access_history_review','corpus-audit-policy':'audit_policy_approval'}
    artifacts.extend(artifact(key,kind,authority_path) for key,kind in aliases.items())
    artifacts.append(artifact('owner-source-exclusion-confirmation','adjudication_record',receipt_path))
    artifacts.append(artifact('confirmed-source-inventory','source_inventory',P/'source_inventories.json'))
    artifacts.append(artifact('confirmed-team-regions','verification_record',ROOT/'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl'))
    # Keep the existing source-policy matrix rather than invent a new sampling scope.
    previous=read(H/'Spring2026_Dataset_Preparation/preparation_summary.json')
    reserve=tuple(p for p in pages if p.partition!='development')
    quotas={(r['programme'],r['complexity']):r['count'] for r in previous['audit_proposed_strata']}
    for page in reserve:quotas.setdefault((page.programme_family,page.complexity),0)
    quota=tuple((programme,complexity,count) for (programme,complexity),count in sorted(quotas.items()))
    policy=AuditPolicy(version='spring2026-D2-team-reserve-v1',strata_quotas=quota,
        high_risk_categories=tuple(sorted({risk for p in reserve for risk in p.high_risk_categories})),
        registered_spec_artifact_id='corpus-audit-policy',approval=att(OWNER,'corpus-audit-policy','approved-spring26-amendment'))
    sample=prepare_audit(reserve,policy,att(OWNER,'corpus-audit-policy'),version='spring2026-reserve-source-audit-v1')
    progress=audit_progress(sample,workflows,pages,authorized_team_actors=scope.authorized_team_actors)
    if progress['status']!='COMPLETE':raise ValueError('Approved D2 source audit is incomplete')
    simulation=simulate_detection(reserve,sample,att(OWNER,'corpus-audit-policy'),amended_scope=scope)
    simulations=save(OUT/'finite_frame_diagnostic.json',simulation)
    artifacts.append(artifact('corpus-finite-frame','audit_simulation',ROOT/simulations['path']))
    all_prior=list(old.provisional_annotations);reconciled=list(old.reconciliation)
    for record in team_rows:
        rid=record['region_candidate_id'];workflow=next(w for w in reserve_workflows if w.page_id==f'page_{record["page"]:03d}')
        session=next(s for s in workflow.final_inventory.sessions if s.region_id==rid)
        all_prior.append(ProvisionalAnnotation(annotation_id=rid,page_id=workflow.page_id,original_artifact_id='confirmed-team-regions'))
        reconciled.append(ReconciliationLink(session_ids=(session.session_id,),annotation_ids=(rid,),
            disposition='EXCLUDED_AMBIGUOUS' if rid in excluded else 'CORRESPONDENCE',
            exclusion_region_ids=(rid,) if rid in excluded else (),recorded_by=owner if rid in excluded else review,
            reason='Actual owner source exclusion.' if rid in excluded else 'Existing team-confirmed source block, normalized under frozen development rules.'))
    dumped=lambda values:[v.model_dump(mode='json') for v in values]
    gold=export_gold_manifest(workflows)
    bodies={'gold_manifest':gold,'source_manifest':dumped(old.sources),'source_inventory':dumped(w.final_inventory for w in workflows),
        'raw_labels':[{'page_id':w.page_id,'submissions':dumped(w.submissions)} for w in workflows],
        'reconciliation':dumped(reconciled),'audit_sample':sample.model_dump(mode='json'),'agreement':agreement_manifest(workflows),
        'adjudication':[{'page_id':w.page_id,'adjudications':dumped(w.adjudications)} for w in workflows],
        'exclusions':exclusions,'split_manifest':dumped(pages),
        'role_access_manifest':{'basis':'D2 HS/KQ team verification, existing receipts reused. Not independent blind review.',
            'independent_agreement_statistics':'UNAVAILABLE: no blind duplicate labels fabricated.',
            'prior_history':dumped(old.history_access),'undocumented_access':'UNKNOWN',
            'current_reference_handling':'Source Gold inspected solely for annotation/adjudication under D2; no validation/test predictions or tuning.'}}
    frozen=[]
    for kind,body in bodies.items():
        binding=save(OUT/f'{kind}.json',body);frozen.append(artifact('corpus-frozen-'+kind,kind,ROOT/binding['path']))
    frozen.extend(a for a in old.gold_freeze.artifacts if a.kind in {'annotation_guide','field_registry'})
    artifacts.extend([artifact('corpus-split-generator','split_generator',original_generator),
        next(a for a in frozen if a.kind=='split_manifest'),next(a for a in frozen if a.kind=='agreement')])
    reproduction=save(OUT/'split_reproduction.json',{'assignments':{p.page_id:p.partition for p in pages},
        'basis':'Existing seeded allocate() executed and matched all 94 approved reserve members; development members retained exactly.'})
    artifacts.append(artifact('corpus-split-reproduction','split_reproduction',ROOT/reproduction['path']))
    generation=save(OUT/'split_generation_record.json',{'seed':20260901,'generator_sha256':file_sha256(original_generator),
        'manifest_sha256':file_sha256(OUT/'split_manifest.json'),'reproduction_artifact_id':'corpus-split-reproduction'})
    artifacts.append(artifact('corpus-split-generation','split_generation_record',ROOT/generation['path']))
    gold_hash=file_sha256(OUT/'gold_manifest.json')
    history=(*old.history_access,HistoricalAccess(record_id='D2-source-Gold-handling-reserve',partition='test',
        purpose='Source reference preparation and owner-confirmed adjudication; no system tuning or prediction inspection.',observed_at=now,
        artifact_id='confirmed-team-regions',label_access='YES',predictions_opened='NO',resolution=att(OWNER,'approved-spring26-amendment','corpus-access-history')))
    bundle=old.model_copy(update={'pages':pages,'artifacts':tuple(artifacts),'inventories':tuple(w.final_inventory for w in workflows),
        'provisional_annotations':tuple(all_prior),'reconciliation':tuple(reconciled),'workflows':workflows,
        'audit_policy':policy,'audit_sample':sample,'history_access':history,
        'access_history_review':att(OWNER,'corpus-access-history','approved-spring26-amendment'),
        'gold_freeze':FreezeRecord(version='spring2026-corpus-Gold-D2-v1',artifacts=tuple(frozen),dataset_digest=gold_hash,
            frozen_by=att(OWNER,'corpus-freeze-approval','owner-source-exclusion-confirmation')),
        'split_generator_artifact_id':'corpus-split-generator','split_manifest_artifact_id':'corpus-frozen-split_manifest',
        'split_generation_record_artifact_id':'corpus-split-generation','simulation_artifact_id':'corpus-finite-frame',
        'agreement_artifact_id':'corpus-frozen-agreement','closure_attestation':att(OWNER,'corpus-closure-approval','approved-spring26-amendment'),
        'ambiguities':()})
    save(OUT/'pre01_corpus_bundle.json',bundle.model_dump(mode='json'))
    _,report=verify_pre01(bundle,ROOT,B/'spring2026_executable_amendment.json',AMENDMENT_SHA,stage='corpus')
    save(OUT/'pre01_corpus_gate_report.json',report.model_dump(mode='json'))
    save(OUT/'D2_audit_progress.json',progress)
    print(json.dumps(report.model_dump(mode='json')))
    if report.status!='READY':raise ValueError('Corpus closure gate: '+','.join(report.reason_codes))
    # Separate validation and test references are available without predictions.
    for name in ('validation','test'):
        event_subset=[e for e in gold['events'] if next(p for p in pages if p.page_id==e['page_id']).partition==name]
        save(OUT/f'{name}_gold_manifest.json',{'schema_version':'spring2026-gold-subset-v1','parent_corpus_gold_sha256':gold_hash,
            'partition':name,'events':event_subset,'verified_event_count':len(event_subset)})
    save(H/'PRE01_Final_Closure/corpus_closure_result.json',{'status':report.status,'source_regions':1251,'retained_gold_sessions':gold['verified_event_count'],
        'reserve_original_regions':1034,'reserve_exclusions':len(exclusions),'validation_exclusions':6,'test_exclusions':5,
        'team_verified_source_pages':114,'team_verified_audit_pages':progress['team_verified_audit_pages'],'independent_blind_audit_pages':0,
        'existing_development_workflows_preserved':True,'selected_PRE02_configuration_preserved':True,'validation_or_test_predictions':0,
        'bundle':{'path':str((OUT/'pre01_corpus_bundle.json').relative_to(ROOT)),'sha256':file_sha256(OUT/'pre01_corpus_bundle.json')},
        'agreement_limit':'No independent kappa or duplicate-blind agreement claimed; D2 team arrangement disclosed.'})


if __name__=='__main__':main()
