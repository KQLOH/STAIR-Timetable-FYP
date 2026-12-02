import json
from pathlib import Path
import pytest
from backend.research.frozen_development_ledger import candidate_dicts,FrozenDevelopmentLedger


def test_candidate_stream_keeps_unicode_and_nested_boundaries(tmp_path):
    rows=[{'rows':[{'label':'α ] , '+('x'*1100000)}]}, {'rows':[{'label':'second'}]}]
    path=tmp_path/'stream.json'
    path.write_text(json.dumps({'candidates':rows},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    assert list(candidate_dicts(path))==rows
    path.write_text('{"candidates":[{"rows":[',encoding='utf-8')
    with pytest.raises(ValueError,match='Truncated'):list(candidate_dicts(path))


def test_bound_closed_stage_rejects_replaced_record_before_consuming_rows(tmp_path):
    path=tmp_path/'selection.json';path.write_text('{}')
    with pytest.raises(ValueError,match='Accepted PRE-02 record changed'):
        FrozenDevelopmentLedger(tmp_path/'ledger.json',path,trusted_ledger_sha256='a'*64,
            trusted_selection_sha256='b'*64,selected_configuration=None)
