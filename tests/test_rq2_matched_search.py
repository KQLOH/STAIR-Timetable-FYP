"""Verify exact matched optima using the existing synthetic decoder fixtures."""

import pytest

from backend.models.event import CanonicalTimetable, FieldState
from backend.reconstruction.candidates import build_graph
from backend.reconstruction.decoder import decode
from backend.reconstruction.models import development_settings, digest
from backend.research.matched_search import MODES, decode_matched
from test_m4_reconstruction import SINGLE, packet


def _assert_legacy_parity(graph, settings):
    result = decode_matched(graph, settings)
    assert result.status == 'COMPLETE_FINITE_SEARCH'
    for mode in MODES:
        legacy = decode(graph, settings, mode)['canonical_output']
        assert legacy['status'] == 'COMPLETE_FINITE_SEARCH'
        assert result.base_score_digest == legacy['base_score_digest']
        assert result.graph_digest == legacy['candidate_graph_digest']
        arm = result.arms[mode]
        assert arm.events == CanonicalTimetable.model_validate(legacy['packet']).events
        assert arm.objective_units == sum(component['objective_units'] for component in legacy['components'])
        assert [finding.model_dump(mode='json') for finding in arm.findings] == legacy['findings']
    return result


@pytest.mark.parametrize('texts', (
    (SINGLE, 'CS102 Tuesday 14:00-15:00 Tutorial'),
    ('CS101 Monday 11:00-09:00 Lecture',),
    (SINGLE + ' weekly',),
    (SINGLE + ' Cohort C1 Weeks 1-3', 'CS102 Monday 10:00-12:00 Cohort C1 Weeks 1-3'),
))
def test_same_optimum_and_diagnostics_as_exhaustive(texts):
    settings = development_settings()
    _assert_legacy_parity(build_graph(packet(*texts), settings), settings)


def test_equal_scores_keep_lexicographic_choice_and_ownership_is_shared():
    settings = development_settings()
    graph = build_graph(packet(SINGLE, 'CS102 Tuesday 12:00-13:00'), settings)
    left, right = graph.groups
    node = next(node for node in left.domains['course_code'] if node.state == FieldState.PRESENT)
    contender = next(node for node in right.domains['course_code'] if node.state == FieldState.PRESENT)
    conflicting = contender.model_copy(update={'ownership_units': node.ownership_units})
    altered = right.model_copy(update={'domains': {
        **right.domains, 'course_code': (conflicting,),
        'start_time': (*right.domains['start_time'],
                       next(n for n in right.domains['start_time'] if n.state == FieldState.PRESENT)
                       .model_copy(update={'node_id': '000:fixture-clock', 'value': '11:30'})),
    }})
    result = _assert_legacy_parity(graph.model_copy(update={'groups': (left, altered)}), settings)
    assert result.components[0]['factor_edges'] == 1
    assert all(len(arm.events) == 1 for arm in result.arms.values())


def test_disjoint_active_weeks_decompose_after_compiling_real_dependencies():
    settings = development_settings()
    graph = build_graph(packet(SINGLE + ' Cohort C1 Weeks 1-2', 'CS102 Monday 10:00-12:00 Cohort C1 Weeks 3-4'),
                        settings)
    result = _assert_legacy_parity(graph, settings)
    assert result.components[0]['independent_group_sizes'] == [1, 1]
    assert result.components[0]['factor_edges'] == 0


def test_common_operation_cap_withholds_both_incumbents():
    settings = development_settings()
    graph = build_graph(packet(SINGLE), settings)
    normal = decode_matched(graph, settings)
    assert normal.components[0]['complete_prefixes'] >= 1
    capped = development_settings(max_operations=normal.components[0]['operations'] - 1)
    graph = graph.model_copy(update={'settings_digest': digest(capped.model_dump(mode='json'))})
    result = decode_matched(graph, capped)
    assert result.status == 'SEARCH_INCOMPLETE'
    assert result.components[0]['reason'] == 'OPERATION_CAP'
    assert result.components[0]['complete_prefixes'] >= 1
    assert not any(arm.events for arm in result.arms.values())


def test_watchdog_returns_no_arm_outputs():
    settings = development_settings(watchdog_seconds=1)
    graph = build_graph(packet(SINGLE), settings)
    ticks = iter(range(20))
    result = decode_matched(graph, settings, clock=lambda: next(ticks))
    assert result.status == 'EXECUTION_ABORTED'
    assert not result.arms
