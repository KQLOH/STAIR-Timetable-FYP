"""Targeted source-state and recovery safety checks; invented names only."""
from backend.research.source_field_acquisition import source_legend, parse_cell


def test_wrapped_native_literal_retains_source_offsets_without_spelling_repair():
    from backend.research.source_field_acquisition import literal_range
    import pytest
    raw='ABC123\nDr. Example\nPerson\nN-12'
    a,b=literal_range(raw,'Dr. Example Person')
    assert raw[a:b]=='Dr. Example\nPerson'
    with pytest.raises(ValueError):
        literal_range(raw,'Dr. Different Person')


def legend(staff='Dr. Example', duplicate=False):
    entry = f'<div class="course"><span class="cc">ABC123</span> - Example Course <span class="ct">{staff}</span></div>'
    return source_legend(('<div class="courses">'+entry*(2 if duplicate else 1)+'</div>').encode())


def test_code_name_staff_and_room_are_separate_source_values():
    parsed = parse_cell('ABC123\nDr. Example\nN-12', legend())
    assert [parsed[f] for f in ('course_code','course_name','lecturer','location')] == [
        'ABC123','Example Course','Dr. Example','N-12']
    assert parsed['section'] is None


def test_unique_literal_ellipsis_recovery_and_duplicate_refusal():
    assert parse_cell('ABC123\nDr. Ex…\nN-12', legend())['lecturer'] == 'Dr. Example'
    ambiguous = parse_cell('ABC123\nDr. Ex…\nN-12', legend('Dr. Example, Dr. Extra'))
    assert ambiguous['lecturer'] is None
    assert 'TRUNCATED_LECTURER_NOT_UNIQUE' in ambiguous['uncertainties']
    assert parse_cell('ABC123\nDr. Ex…\nN-12', legend(duplicate=True))['lecturer'] is None


def test_source_absence_is_not_automatic_lecture_or_staff_assignment():
    parsed = parse_cell('ABC123\nN-12', legend(''))
    assert parsed['lecturer'] is None
    assert 'session_type' not in parsed
    assert parse_cell('ABC123\nN-12', legend('One, Two'))['lecturer'] is None


def test_ambiguous_room_boundary_retains_uncertainty():
    parsed = parse_cell('ABC123\nDr. Example\nN-12 / N-13', legend())
    assert parsed['location'] is None and parsed['lecturer'] is None
    assert 'VENUE_OR_ROLE_BOUNDARY_UNRESOLVED' in parsed['uncertainties']


def test_other_layout_and_section_mismatch_do_not_get_guessed_values():
    assert parse_cell('Applied Physics\nN-12', legend()) is None
    parsed = parse_cell('ABC123 - Group B\nN-12', legend())
    assert parsed['section'] == 'Group B' and parsed['course_name'] is None
    assert 'LEGEND_NOT_UNIQUE' in parsed['uncertainties']


def test_existing_name_layout_is_byte_equivalent_after_opt_in_adapter():
    import json
    from pathlib import Path
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import development_settings, digest
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_field_acquisition import acquire_fields
    root=Path(__file__).resolve().parents[1]/'outputs/Chapter56_Experiment_Handover'
    reading=json.loads((root/'field_binding_final/page_008.json').read_bytes())['readings']
    reading['day_crops']={int(k):v for k,v in reading['day_crops'].items()}
    packet=CanonicalTimetable.model_validate(json.loads((root/'extraction/captures/page_008.json').read_bytes())['packet'])
    graph=stacked_graph(packet,reading,development_settings(),body_confidence=True,source_field_segmentation=True)
    result,ledger=acquire_fields(graph,reading,b'<html></html>')
    assert digest(result.model_dump(mode='json'))==digest(graph.model_dump(mode='json'))
    assert all(r['status']=='UNCHANGED_UNSUPPORTED_LAYOUT' for r in ledger['records'])
