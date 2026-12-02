"""Synthetic tests of the approved team path; no research evidence is created."""
from types import SimpleNamespace
import pytest

from backend.models.event import EventRevision
from backend.research.audit import audit_progress
from backend.research.models import (Adjudication,Assignment,AuditSample,PageInventory,PageWorkflow,Person,SessionLabel,Submission)
from backend.research.workflow import (REGISTERED_CONDITIONAL_FIELDS,WorkflowError,adjudicate_source_ambiguity,assign_roles,resolved_labels,submit,validate_history,verify_reference)
from tests.research_fixtures import HASH,inventory,page,revision,stamp


def manual(number=1,unresolved=False):
    page_id=f'page_{number:03d}';team='synthetic-team';owner='synthetic-owner'
    data=inventory().model_dump(mode='json');data['page_id']=page_id
    data['recorded_by']=stamp(team,1).model_dump(mode='json')
    data['coverage_attestation']=stamp(team,1).model_dump(mode='json')
    for session in data['sessions']:session['page_id']=page_id
    for span in data['evidence']:span['page']=number
    inv=PageInventory.model_validate(data)
    people=tuple(Person(actor_id=a,identity_evidence_ids=('synthetic-proof',),origin='SYNTHETIC') for a in (team,owner))
    roles=(Assignment(role='PRIMARY',actor_id=team,approved_by=stamp()),Assignment(role='ADJUDICATOR',actor_id=owner,approved_by=stamp()))
    workflow=assign_roles(PageWorkflow(page_id=page_id,source_id='synthetic-source',source_sha256=HASH,origin='SYNTHETIC'),people,roles,stamp())
    event=revision()
    if unresolved:
        event_data=event.model_dump(mode='json');event_data['content']['location']=None
        for observation in event_data['observations']:
            if observation['field_name']=='location':observation.update(state='UNRESOLVED',raw_value='Lab A / Lab B',evidence_ids=['synthetic-span'])
        event=EventRevision.model_validate(event_data)
    label=SessionLabel(label_id='synthetic-label',session_id=inv.sessions[0].session_id,revision=event)
    workflow=submit(workflow,Submission(submission_id='synthetic-submission',role='PRIMARY',inventory=inv,labels=(label,),submitted_by=stamp(team,1)))
    if not unresolved:
        workflow=verify_reference(workflow,inv,((label.label_id,label.session_id),),stamp(team,2),field_registry_artifact_id='synthetic-registry',conditional_fields=tuple(REGISTERED_CONDITIONAL_FIELDS),independently_audited=False)
    return workflow


def test_team_audit_requires_explicit_authorization_and_never_claims_independence():
    workflows=tuple(manual(i) for i in range(1,30))
    pages=tuple(page(f'page_{i:03d}',partition='test',group=f'g{i}') for i in range(1,30))
    sample=AuditSample(version='synthetic',policy_digest=HASH,frame_digest=HASH,seed=20260902,
        page_ids=tuple(p.page_id for p in pages),dependency_groups=tuple(p.dependency_group for p in pages),finalized_by=stamp())
    assert audit_progress(sample,workflows,pages)['status']=='INCOMPLETE'
    result=audit_progress(sample,workflows,pages,authorized_team_actors=('synthetic-team',))
    assert result['status']=='COMPLETE' and result['team_verified_audit_pages']==29
    assert result['independently_audited_pages']==0
    assert audit_progress(sample,workflows,pages,authorized_team_actors=('different-actor',))['status']=='INCOMPLETE'


def test_source_exclusion_is_non_originating_authorized_and_only_for_unresolved_source():
    workflow=manual(unresolved=True)
    decision=Adjudication(disagreement_id='source-ambiguity',decision='EXCLUDED_AMBIGUOUS',recorded_by=stamp('synthetic-owner',3),reason='Synthetic source alternatives cannot be resolved.',exclusion_region_ids=('synthetic-region',))
    with pytest.raises(WorkflowError,match='D2_AUTHORIZED'):
        adjudicate_source_ambiguity(workflow,decision,approved_scope=SimpleNamespace(authorized_team_actors=()))
    updated=adjudicate_source_ambiguity(workflow,decision,approved_scope=SimpleNamespace(authorized_team_actors=('synthetic-team',)))
    assert validate_history(updated) and resolved_labels(updated)==()
    with pytest.raises(WorkflowError,match='NON_ORIGINATING'):
        adjudicate_source_ambiguity(workflow,decision.model_copy(update={'recorded_by':stamp('synthetic-team',3)}),approved_scope=SimpleNamespace(authorized_team_actors=('synthetic-team',)))
