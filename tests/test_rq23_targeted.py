"""Regression coverage for deferred evidence and the staged R003 row contract."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from backend.calendar.access import CalendarAccess
from backend.calendar.mapping import map_event
from backend.calendar.models import CalendarError, CalendarInput
from backend.calendar.sandbox import LocalSandbox
from backend.calendar.testing import SyntheticFixtureAuthority
from backend.models.event import FieldState
from backend.reconstruction.scoring import applicable
from backend.research.deferred_axis import boundary_readings
from backend.research.rq3_evaluation import ReferenceTarget, build_ledger, matched_volume, sandbox_arm
from backend.research import spring2026_execution
from backend.research.spring2026_execution import payload_digest
from backend.review.auth import TrustedHostAuthority


def test_deferred_boundary_preserves_literal_alternatives_and_explicit_evidence():
    def slot(index, start, end):
        return {'columns': [index, index + 1], 'readings': [{'raw': start}, {'raw': end}]}

    domains = boundary_readings([slot(1, '11:30', '12:00'), slot(2, '12:00 PM', '1:00'),
                                 slot(3, '1:30', 'unreadable')])
    assert set(domains[1, False]) == {'11:30', '23:30'}
    assert domains[2, True] == {'12:00': ((1, 1, '12:00'), (2, 0, '12:00 PM'))}
    assert set(domains[3, True]) == {'01:00', '01:30', '13:00', '13:30'}
    assert not domains[4, True]


@pytest.fixture
def calendar_fixture():
    root = Path(__file__).resolve().parents[1] / 'data/temp'
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix='m6-test-rq23-fixture-') as directory:
        path = Path(directory)
        store = LocalSandbox(path / 'setup', 'test:rq23-fixture', CalendarAccess(TrustedHostAuthority()),
                             test_only=True)
        yield path, SyntheticFixtureAuthority(store)


def test_evidenced_optional_absence_maps_and_unresolved_venue_still_refuses(calendar_fixture):
    _, fixture = calendar_fixture
    bundle = fixture.make(changes={'location': None})
    data = bundle.model_dump(mode='json')
    event = data['packet']['events'][0]
    required = {'lecturer': FieldState.SOURCE_ABSENT, 'location': FieldState.NOT_APPLICABLE}
    for observation in event['revision']['observations']:
        name = observation['field_name']
        if name in required:
            observation.update(state=required[name], origin='authority',
                               evidence_ids=data['context']['timezone_evidence_ids'],
                               justification='The fixture attests this field has no applicable source value.')
    bundle = CalendarInput.model_validate(data)
    mapped = map_event(bundle, bundle.packet.events[0])
    assert mapped.lecturer is None
    assert mapped.location is None
    unresolved = fixture.make(changes={'location': 'TBA'})
    with pytest.raises(CalendarError) as caught:
        map_event(unresolved, unresolved.packet.events[0])
    assert caught.value.code == 'UNRESOLVED_FIELD:location'

    group = SimpleNamespace(domains={
        'lecturer': (SimpleNamespace(state=FieldState.SOURCE_ABSENT),),
        'location': (SimpleNamespace(state=FieldState.NOT_APPLICABLE),),
        'section': (SimpleNamespace(state=FieldState.UNRESOLVED),),
    })
    assert ('lecturer',) not in applicable(group)
    assert ('location',) not in applicable(group)
    assert ('section',) in applicable(group)


def test_frozen_rows_include_placeholders_and_force_intent_before_refusal(calendar_fixture):
    directory, fixture = calendar_fixture
    bundle = fixture.make()
    event, = bundle.packet.events
    payload = map_event(bundle, event)
    oracle = {
        'valid': ReferenceTarget('expected-event', payload.stable_key, 'EVENT', payload_digest(payload)),
        'incomplete': ReferenceTarget('unassignable-event', 'a' * 64, 'EVENT', 'b' * 64),
        'no_action': ReferenceTarget('source-negative', 'c' * 64, 'NO_ACTION', None),
    }
    decoded = {
        'predecision': {
            'group_ids': tuple(oracle),
            'candidate_groups': {event.candidate_id: 'valid'},
            'group_status': {'valid': 'OPTIMAL_IN_RETAINED_DOMAIN', 'incomplete': 'SEARCH_INCOMPLETE'},
        },
        'routing': [{'ledger_id': event.candidate_id, 'score': 1.0, 'gate_passed': True}],
        'events': (event,), 'bundle': bundle, 'status': 'COMPLETE_FINITE_SEARCH',
    }
    rows = build_ledger(decoded, 'fixture-page', oracle)
    assert {row.group_id: row.error for row in rows} == {'valid': 0, 'incomplete': 1, 'no_action': 0}
    with pytest.raises(ValueError, match='GROUP_ORACLE_BINDING_INCOMPLETE'):
        build_ledger(decoded, 'fixture-page', {key: target for key, target in oracle.items() if key != 'no_action'})
    risk, row_ids, rankings = matched_volume(tuple(reversed(rows)), .50)
    assert rankings.shape == (1000, 3)
    assert row_ids == tuple(sorted(row.row_id for row in rows))
    assert risk['operating_point']['accepted'] == 1
    assert risk['expected_equal_volume_risk'] == 1 / 3
    assert 0 < risk['strict_mc_wins'] < 1000

    blocked_bundle = bundle.model_copy(update={'reconstruction_status': 'SEARCH_INCOMPLETE'})
    partially_completed = build_ledger({**decoded, 'status': 'SEARCH_INCOMPLETE', 'bundle': blocked_bundle},
                                       'fixture-page', oracle)
    assert {row.group_id: row.error for row in partially_completed} == {'valid': 0, 'incomplete': 1, 'no_action': 0}

    p1 = sandbox_arm(directory / 'P1', bundle, rows, (), .50, forced=False)
    b4 = sandbox_arm(directory / 'B4', bundle, rows, (), .50, forced=True)
    assert p1['snapshot_before'] == b4['snapshot_before']
    assert p1['target_digest'] == b4['target_digest']
    assert p1['harmful'] == b4['harmful'] == 1
    assert b4['mutations'] == 1
    assert sum(record['intent'] for record in b4['ledger']) == 3
    missing = next(record for record in b4['ledger'] if record['oracle_id'] == 'unassignable-event')
    assert missing['representation_refusal'] == 'SEARCH_INCOMPLETE'
    assert missing['harmful'] and not missing['issued']


def test_policy_independent_no_action_label_counts_unsupported_proposals(calendar_fixture):
    _, fixture = calendar_fixture
    bundle = fixture.make(changes={'location': 'TBA'})
    event, = bundle.packet.events
    decoded = {
        'predecision': {'group_ids': ('negative',), 'candidate_groups': {event.candidate_id: 'negative'},
                        'group_status': {}},
        'routing': [{'ledger_id': event.candidate_id}],
        'events': (event,), 'bundle': bundle, 'status': 'COMPLETE_FINITE_SEARCH',
    }
    row, = build_ledger(decoded, 'negative-page', {
        'negative': ReferenceTarget('true-negative', event.identity.stable_key, 'NO_ACTION', None),
    })
    assert row.proposal is None
    assert row.error == 1
    risk, _, _ = matched_volume((row,), .50)
    assert risk['strict_mc_wins'] is None


def test_aborted_decode_produces_frozen_placeholders_without_a_payload(calendar_fixture, monkeypatch):
    _, fixture = calendar_fixture
    source = fixture.make().packet.source
    graph = SimpleNamespace(source=source, groups=(SimpleNamespace(group_id='mention'),),
                            model_dump=lambda **_: {'groups': ['mention']})
    monkeypatch.setattr(spring2026_execution, 'graph_for_frame', lambda *_: graph)
    monkeypatch.setattr(spring2026_execution, 'decode', lambda *_, **__: {
        'status': 'EXECUTION_ABORTED', 'canonical_output': None, 'execution_metadata': {},
    })
    decoded = spring2026_execution.decode_page({}, None, None, {}, include_predecision=True)
    assert decoded['bundle'].reconstruction_status == 'EXECUTION_ABORTED'
    assert not decoded['bundle'].packet.events
    row, = build_ledger(decoded, 'aborted-page', {'mention': ReferenceTarget('event', 'a' * 64, 'EVENT', 'b' * 64)})
    assert row.error == 1
    assert row.route(.50) == 'ABSTAIN'
