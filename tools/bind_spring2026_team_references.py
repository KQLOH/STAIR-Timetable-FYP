"""Bind existing D2 team approvals to resolved source workflows; never infer."""
from collections import defaultdict,Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.models.evidence import EvidenceSpan
from backend.models.event import EventRevision
from backend.research.integrity import file_sha256
from backend.research.models import Assignment,Attestation,PageInventory,PageWorkflow,Person,SessionLabel,SourceRegion,SourceSession,Submission
from backend.research.workflow import REGISTERED_CONDITIONAL_FIELDS,assign_roles,submit,verify_reference,export_gold_manifest


def main():
    directory=ROOT/'data/private_review/Spring2026_corpus_closure_v1'
    out=ROOT/'outputs/Chapter56_Experiment_Handover/PRE01_Final_Closure'
    rows=[json.loads(line) for line in (directory/'source_labels_resolved.jsonl').read_text().splitlines()]
    by_page=defaultdict(list)
    for row in rows:by_page[row['page_id']].append(row)
    now=datetime.now(timezone.utc);team='HS-KQ-team-as-reported-by-project-owner'
    att=lambda actor,*proof:Attestation(actor_id=actor,recorded_at=now,evidence_ids=proof,origin='AUTHENTIC')
    verification=att(team,'reused-team-verification','registered-field-registry')
    owner=att('project-owner-via-chat','D2-team-role')
    workflows=[];inventories=[];pending=[]
    for page_id,labels in sorted(by_page.items()):
        evidence=tuple(EvidenceSpan.model_validate(r['source_evidence']) for r in labels)
        source_sha='33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c'
        inv=PageInventory(page_id=page_id,source_sha256=source_sha,evidence=evidence,
            regions=tuple(SourceRegion(region_id=r['record_id'],kind='SESSION',evidence_ids=(r['source_evidence']['evidence_id'],),session_ids=(r['source_session_id'],)) for r in labels),
            sessions=tuple(SourceSession(session_id=r['source_session_id'],page_id=page_id,region_id=r['record_id'],evidence_ids=(r['source_evidence']['evidence_id'],)) for r in labels),
            recorded_by=verification,coverage_attestation=verification)
        workflow=PageWorkflow(page_id=page_id,source_id='comsats-sp26-edition',source_sha256=source_sha,origin='AUTHENTIC')
        workflow=assign_roles(workflow,(Person(actor_id=team,identity_evidence_ids=('reused-team-identity',),origin='AUTHENTIC'),),
            (Assignment(role='PRIMARY',actor_id=team,approved_by=owner),),owner)
        gold_labels=tuple(SessionLabel(label_id=r['record_id'],session_id=r['source_session_id'],revision=EventRevision.model_validate(r['revision'])) for r in labels)
        workflow=submit(workflow,Submission(submission_id='reused-source-team:'+page_id,role='PRIMARY',inventory=inv,labels=gold_labels,submitted_by=verification))
        if any(r['source_disposition']!='RESOLVED_SOURCE_FIELDS' for r in labels):
            pending.append({'page_id':page_id,'records':[r['record_id'] for r in labels if r['source_disposition']!='RESOLVED_SOURCE_FIELDS']})
        else:
            workflow=verify_reference(workflow,inv,tuple((l.label_id,l.session_id) for l in gold_labels),verification,
                field_registry_artifact_id='registered-field-registry',conditional_fields=tuple(sorted(REGISTERED_CONDITIONAL_FIELDS)),independently_audited=False)
        workflows.append(workflow);inventories.append(inv)
    verified=tuple(w for w in workflows if w.verification)
    save=lambda path,value:path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    target=directory/'team_source_workflows.json'
    if target.exists():raise FileExistsError(target)
    save(target,[w.model_dump(mode='json') for w in workflows])
    save(directory/'source_inventories.json',[i.model_dump(mode='json') for i in inventories])
    manifest=export_gold_manifest(verified)
    save(directory/'verified_partial_source_reference.json',manifest)
    proofs={'recorded_at':now.isoformat(),'recorded_at_meaning':'Technical binding timestamp, not a claimed HS/KQ review date.',
        'individual_review_dates':None,'team_approval_statements':['Checked and Approved by HS','Checked and Approved by KQ'],
        'team_process':'Existing AI-assisted source proposals and actual user-reported HS/KQ confirmation, reused under D2. No new blind review claimed.',
        'confirmed_dataset':{'path':'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl','sha256':file_sha256(ROOT/'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl')},
        'existing_receipts':{'path':'outputs/Chapter56_Experiment_Handover/Final_Research_Execution/final_team_confirmation_receipts.json','sha256':file_sha256(ROOT/'outputs/Chapter56_Experiment_Handover/Final_Research_Execution/final_team_confirmation_receipts.json')},
        'previous_confirmations_also_preserved':'outputs/Chapter56_Experiment_Handover/Spring2026_Source_Review_Confirmed/team_confirmation_receipts.json',
        'D2_decision':'outputs/Chapter56_Experiment_Handover/Final_Research_Execution/supervisor_confirmed_decisions.json',
        'field_normalization':'Frozen development wire() convention; exact source text and all technical changes remain in source_field_normalization_log.csv.',
        'proof_aliases':{'reused-team-verification':'confirmed_dataset + per-record team_confirmation_refs + original receipts',
                         'reused-team-identity':'existing_receipts + D2_decision',
                         'D2-team-role':'D2_decision',
                         'registered-field-registry':'data/private_review/Spring2026_PRE02_Binding/exact_event_field_registry_v1.json'},
        'pending_pages':pending,'final_corpus_freeze':False}
    save(directory/'reused_team_approval_bindings.json',proofs)
    result={'source_workflows':len(workflows),'team_verified_pages':len(verified),'pending_pages':len(pending),
        'verified_reference_sessions':manifest['verified_event_count'],'independent_blind_reviews_claimed':0,
        'pending_source_records':pending,'workflow_sha256':file_sha256(target),'all_existing_team_confirmations_reused':True,
        'formal_full_corpus_release':False,'validation_or_test_predictions':0}
    save(out/'bound_team_source_workflows_result.json',result);print(json.dumps(result))


if __name__=='__main__':main()
