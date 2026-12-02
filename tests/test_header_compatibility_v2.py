"""Invented source syntax only; no test timetable or Gold values."""
import pytest
from tools.research_compatibility_v2 import adapt,restore


def source():
    numbers=''.join(f'<th class="pnum">{i}</th>' for i in range(1,25))
    clocks=''.join('<th class="ptime"><div>08:30</div><div>09:00</div></th>' for _ in range(24))
    return ('<html><head></head><body><table class="grid"><thead><tr>'+numbers+'</tr><tr>'+clocks+
        '</tr></thead><tbody><tr><td colspan="3">Invented course &amp; staff; UNKNOWN room</td></tr></tbody></table></body></html>').encode()


def test_source_text_cells_and_clocks_are_reversible():
    raw=source();derived,ledger=adapt(raw)
    assert restore(derived,ledger)==raw
    assert b'colspan="3"' in derived and b'UNKNOWN room' in derived
    assert not ledger['clock_values_resolved'] and not ledger['original_text_or_cell_spans_changed']


def test_other_header_families_fail_closed():
    with pytest.raises(ValueError,match='EXPLICIT24PERIOD_LABELS_REQUIRED'):adapt(source().replace(b'>24</th>',b'>25</th>'))


def test_tampered_materialisation_cannot_claim_original_hash():
    derived,ledger=adapt(source())
    with pytest.raises(ValueError,match='DERIVATIVE_HASH_CHANGED'):restore(derived+b'changed',ledger)
