"""Assisted review must never silently become independent human evidence."""
import json
import pytest
from tools import research_rq4_assisted_review as review
from backend.reconstruction.models import digest


def fixture(tmp_path,monkeypatch):
    proposal={'items':[{'item_id':'claim1','cohort':'invented','case_id':'TEST','kind':'factuality','AI_proposed_value':'SUPPORTED'}], 'source_bindings':[]}
    (tmp_path/'AI_Proposed_Assessments.json').write_text(json.dumps(proposal),encoding='utf-8')
    (tmp_path/'Import_Manifest.json').write_text(json.dumps({'binding_id':digest(proposal),'roles':[{'role':'HS_AI_Assisted_Team'}]}),encoding='utf-8')
    monkeypatch.setattr(review,'FOLDER',tmp_path)
    return {'schema':'rq4-ai-assisted-team-review-v1','binding_id':digest(proposal),'role':'HS_AI_Assisted_Team',
        'AI_assistance_disclosed':True,'independent_blinded':False,'answers':[]}


def test_synthetic_records_are_rejected_not_recorded_as_actual(tmp_path,monkeypatch):
    payload=fixture(tmp_path,monkeypatch);payload['test_fixture']=True
    source=tmp_path/'input.json';source.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValueError,match='TEST_FIXTURE_NOT_HUMAN_EVIDENCE'):
        review.intake(source,tmp_path/'must_not_exist.json')
    assert not (tmp_path/'must_not_exist.json').exists()


def test_ai_assisted_cannot_claim_blinded_status(tmp_path,monkeypatch):
    payload=fixture(tmp_path,monkeypatch);payload['independent_blinded']=True
    source=tmp_path/'input.json';source.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValueError,match='NOT_BLINDED'):review.intake(source,tmp_path/'out.json')


def test_checked_answer_requires_actual_identity_and_date(tmp_path,monkeypatch):
    payload=fixture(tmp_path,monkeypatch);payload['answers']=[{'item_id':'claim1','value':'SUPPORTED','checked':True,'AI_proposal_shown':True}]
    source=tmp_path/'input.json';source.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValueError,match='ACTUAL_NAME_AND_DATE_REQUIRED'):review.intake(source,tmp_path/'out.json')


def test_duplicate_and_unbound_items_rejected(tmp_path,monkeypatch):
    payload=fixture(tmp_path,monkeypatch);payload['answers']=[{'item_id':'unknown','checked':False}]
    source=tmp_path/'input.json';source.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValueError,match='UNKNOWN_OR_DUPLICATE'):review.intake(source,tmp_path/'out.json')


def test_bulk_confirmation_must_match_actual_scope_and_identity(tmp_path,monkeypatch):
    payload=fixture(tmp_path,monkeypatch)
    payload.update(reviewer='SYNTHETIC_TEST_ONLY',review_date='2000-01-01',answers=[{
        'item_id':'claim1','value':'SUPPORTED','checked':True,'AI_proposal_shown':True}],
        accept_all_confirmation={'confirmed':True,'reviewer':'SYNTHETIC_TEST_ONLY','review_date':'2000-01-01',
            'reviewed_items':2,'statement':'Synthetic invalid scope test','AI_assistance_disclosed':True,'independent_blinded':False})
    source=tmp_path/'input.json';source.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValueError,match='INVALID_BULK_CONFIRMATION'):review.intake(source,tmp_path/'out.json')
    assert not (tmp_path/'out.json').exists()
