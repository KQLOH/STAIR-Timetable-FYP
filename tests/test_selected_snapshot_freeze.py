import json
from types import SimpleNamespace
import pytest
from backend.research.integrity import file_sha256
from backend.review.registration import _verify_runtime_files


def test_old_selected_manifest_requires_explicit_snapshot_and_exact_hashes(tmp_path):
    snapshot=tmp_path/'snapshot';snapshot.mkdir()
    member=snapshot/'production.py';member.write_text('frozen=1')
    manifest=tmp_path/'code.json'
    manifest.write_text(json.dumps({'files':[{'path':'production.py','sha256':file_sha256(member)}],
                                   'runner':{'path':'production.py','sha256':file_sha256(member)},
                                   'acquisition_tools':[]}))
    config=SimpleNamespace(artifacts={'code':file_sha256(manifest)})
    with pytest.raises(ValueError,match='enumerate'):
        _verify_runtime_files(config,{'code':manifest},tmp_path)
    checked=_verify_runtime_files(config,{'code':manifest},tmp_path,frozen_code_root=snapshot)
    assert checked[str(member)]==file_sha256(member)
    member.write_text('changed=1')
    with pytest.raises(ValueError,match='snapshot member changed'):
        _verify_runtime_files(config,{'code':manifest},tmp_path,frozen_code_root=snapshot)


def test_unenumerated_code_stays_rejected(tmp_path):
    manifest=tmp_path/'code.json';manifest.write_text('{"files":[]}')
    config=SimpleNamespace(artifacts={'code':file_sha256(manifest)})
    with pytest.raises(ValueError,match='enumerate'):
        _verify_runtime_files(config,{'code':manifest},tmp_path,frozen_code_root=tmp_path)
