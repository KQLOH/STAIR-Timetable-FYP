from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from backend.analysis.grounded import provider_input, validate_output
from backend.research.clock_order_support import clock_support
from backend.research.recommendation_candidates import diversified_provider_input


def observations(ranges):
    return [{'columns': [i, i + 1], 'readings': [{'raw': lo}, {'raw': hi}]}
            for i, (lo, hi) in enumerate(ranges, 1)]


def test_clock_support_uses_later_source_anchor_without_imputing_a_gap():
    axis = observations([('11:30', '12:00'), ('12:00', ''), ('', '1:30 PM')])
    assert clock_support(axis) == {
        1: {'11:30'}, 2: {'12:00'}, 4: {'13:30'},
    }


def test_clock_support_retains_ambiguity_and_refuses_contradictory_order():
    ambiguous = observations([('8:00', '9:00')])
    assert clock_support(ambiguous) == {1: {'08:00', '20:00'}, 2: {'09:00', '21:00'}}
    contradictory = observations([('2:00 PM', '1:00 PM')])
    assert clock_support(contradictory) == {}
    with pytest.raises(ValueError, match='ORDERED_PRINTED_CLOCK_BOUNDARIES_REQUIRED'):
        clock_support([{**ambiguous[0], 'columns': [2, 3]}])


def test_diversified_shortlist_is_capped_and_preserves_same_evidence_and_validator():
    days = [datetime(2026, 5, day, tzinfo=timezone.utc) for day in (4, 5, 6)]
    scope = SimpleNamespace(model_dump=lambda **_: {
        'start': '2026-05-04', 'end': '2026-05-06', 'timezone': 'UTC'})
    availability = [SimpleNamespace(model_dump=lambda day=day, **_: {
        'start': day.isoformat(), 'end': (day + timedelta(days=1)).isoformat()})
        for day in days]
    request = SimpleNamespace(scope=scope, context=SimpleNamespace(term=None), availability=availability)
    windows = [{'type': 'OPTIONAL_STUDY_WINDOW', 'window': {
        'start': (day + timedelta(hours=offset)).isoformat(),
        'end': (day + timedelta(hours=offset + 1)).isoformat(),
    }} for day in days for offset in range(12)]
    result = {'facts': [], 'recommendations': windows}

    prior = provider_input(request, result)
    revised = diversified_provider_input(request, result)
    assert {k: v for k, v in prior.items() if k != 'allowed_windows'} == {
        k: v for k, v in revised.items() if k != 'allowed_windows'
    }
    assert len(revised['allowed_windows']) == 12
    assert {w['start'][:10] for w in revised['allowed_windows']} == {d.date().isoformat() for d in days}
    assert [w['window_id'] for w in revised['allowed_windows']][:3] == ['W0', 'W12', 'W24']
    for window in revised['allowed_windows']:
        checked = validate_output({'claims': [], 'no_window': False, 'recommendations': [
            {'window_id': window['window_id'], 'activity': 'STUDY'},
        ]}, revised)
        assert checked['recommendations'][0]['start'] == window['start']
    assert diversified_provider_input(request, {**result, 'recommendations': []})['allowed_windows'] == []
