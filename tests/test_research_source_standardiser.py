"""Invented sources only: exact association, ambiguity and byte preservation."""
import pytest
from tools.research_source_standardiser import standardise,restore


def source(legend,code='SYN101',group=''):
    return (f'<html><body><div class="courses">{legend}</div><table><tr><td colspan="3" rowspan="2">'
            f'<div class="blk"><span class="code">{code}<span class="grp">{group}</span></span>'
            '<div class="mid2">Invented Lecturer</div><div class="room">A / B</div>'
            '<span>11:30</span><span>01:00</span></div></td></tr></table></body></html>').encode()


def item(title,group=''):
    return f'<div class="course"><span class="cc">SYN101</span> - {title}<span class="grp2">{group}</span></div>'


def test_literal_expansion_is_exactly_reversible_and_preserves_temporal_alternatives():
    raw=source(item('Invented &amp; Literal Title'));derived,ledger=standardise(raw)
    assert len(ledger['patches'])==1 and b'Invented &amp; Literal Title' in derived
    assert restore(derived,ledger)==raw
    for literal in (b'A / B',b'11:30',b'01:00',b'colspan="3"',b'rowspan="2"',b'Invented Lecturer'):
        assert literal in derived


@pytest.mark.parametrize('legend,code,group',[(item('One')+item('Two'),'SYN101',''),
    (item('One'),'SYN999',''),(item('One','G1'),'SYN101',''),(item('One','G1'),'SYN101','G2')])
def test_non_unique_or_unmatched_associations_remain_unresolved(legend,code,group):
    raw=source(legend,code,group);derived,ledger=standardise(raw)
    assert derived==raw and ledger['associations'][0]['mapping_status']=='UNRESOLVED'


def test_explicit_subgroup_selects_only_exact_published_legend():
    raw=source(item('Group One','G1')+item('Group Two','G2'),group=' - G2')
    _,ledger=standardise(raw)
    assert ledger['associations'][0]['literal_expansion']=='Group Two'


def test_tampered_derivative_cannot_be_restored_as_verified_source():
    derived,ledger=standardise(source(item('Title')))
    with pytest.raises(ValueError,match='DERIVED_HASH_MISMATCH'):restore(derived+b'changed',ledger)


def test_normal_flow_materialisation_restores_original_bytes_without_temporal_interpretation():
    from tools.research_source_materialiser import materialise,dematerialise
    raw=source(item('Long Source Literal')).replace(b'<html>',b'<html><head></head>')
    derived,ledger=standardise(raw);rendered,meta=materialise(derived,ledger)
    assert restore(dematerialise(rendered,meta),ledger)==raw
    assert not meta['source_axis_interpreted'] and not meta['source_spans_changed']
    assert b'11:30' in rendered and b'01:00' in rendered and b'A / B' in rendered


def test_materialisation_requires_a_real_unique_source_head():
    from tools.research_source_materialiser import materialise
    raw=source(item('Title'));derived,ledger=standardise(raw)
    with pytest.raises(ValueError,match='SOURCE_HEAD_NOT_UNIQUE'):materialise(derived,ledger)


def test_corrected_calendar_replay_keeps_exact_first_page_identities():
    import json
    from pathlib import Path
    # Actual source/production-adapter regression evidence: filtered inputs must
    # retain their own entry IDs, not another session's otherwise correct payload.
    path=Path(__file__).resolve().parents[1]/'data/private_review/Research_Final_Freeze_20261201/Prospective_Execution_v1/historical_pages_v2/page_001.json'
    if not path.exists():pytest.skip('Private historical replay not distributed')
    data=json.loads(path.read_text(encoding='utf-8'))
    records=[c for c in data['methods']['recovered']['calendar'] if c['tau']==.5]
    assert {c['initial_state'] for c in records}=={'empty','existing_correct'}
    assert all(not r['harmful'] for c in records for r in c['rows'])
