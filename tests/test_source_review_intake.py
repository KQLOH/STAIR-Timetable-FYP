"""Synthetic intake submissions only; never human research evidence."""
import json
import pytest
from tools.research_source_review_followthrough import validate_actual_review,REVIEW_DATA,PRIVATE,read,ref


@pytest.fixture
def payload():
    if not REVIEW_DATA.exists():pytest.skip('Private source-review material not distributed')
    proposal=PRIVATE.parent/'Source_First_Review/Source_First_Annotations_v2.json'
    return {'version':'actual-source-team-review-544-v1','role':'HS','assessment_binding':ref(REVIEW_DATA),
            'source_proposal_binding':ref(proposal),'records':{},'pages':{},'actual_review_date':None}


def submit(tmp_path,payload):
    path=tmp_path/'SYNTHETIC_VALIDATOR_TEST_NOT_A_HUMAN_REVIEW.json'
    path.write_text(json.dumps(payload),encoding='utf-8');return path


def test_empty_draft_cannot_grant_gold_or_release(tmp_path,payload):
    result=validate_actual_review(submit(tmp_path,payload))
    assert not result['complete'] and not result['gold_freeze_granted'] and not result['prediction_release_granted']


def test_reject_changed_assessment_binding(tmp_path,payload):
    payload['assessment_binding']['sha256']='0'*64
    with pytest.raises(ValueError,match='ASSESSMENT_BINDING_CHANGED'):validate_actual_review(submit(tmp_path,payload))


def test_reject_unexplained_source_correction(tmp_path,payload):
    record=read(REVIEW_DATA)['records'][0]['record_id'];payload['records'][record]={'decision':'CORRECT','notes':''}
    with pytest.raises(ValueError,match='ACTUAL_DISPOSITION_REASON_REQUIRED'):validate_actual_review(submit(tmp_path,payload))


def test_acceptance_of_unresolved_label_preserves_eligibility_block(tmp_path,payload):
    record=next(r for r in read(REVIEW_DATA)['records'] if r['ai_proposed_annotation']['field_states']['lecturer']=='UNRESOLVED')
    payload['records'][record['record_id']]={'decision':'ACCEPT_PROPOSAL','notes':'Synthetic tool test only'}
    result=validate_actual_review(submit(tmp_path,payload))
    assert result['accepted_unresolved_source_records']==[record['record_id']]
    assert not result['complete'] and not result['prediction_release_granted']
