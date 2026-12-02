"""Field ownership on existing development OCR, with fixed source byte bindings."""
import json
from pathlib import Path

from backend.models.event import CanonicalTimetable
from backend.reconstruction.models import development_settings
from backend.research.stacked_grid_ocr import stacked_graph


def test_source_prefix_and_lab_room_preserve_original_ocr_ownership():
    root=Path(__file__).resolve().parents[1]/'outputs/Chapter56_Experiment_Handover'
    stored=json.loads((root/'field_binding_final/page_008.json').read_bytes())
    reading=stored['readings']
    reading['day_crops']={int(k):v for k,v in reading['day_crops'].items()}
    packet=CanonicalTimetable.model_validate(json.loads((root/'extraction/captures/page_008.json').read_bytes())['packet'])
    graph=stacked_graph(packet,reading,development_settings(),body_confidence=True,source_field_segmentation=True)
    spans={s.evidence_id:s for s in graph.evidence}
    found=[]
    for group in graph.groups:
        for name in ('course_name','location','session_type'):
            for node in group.domains[name]:
                if node.state!='PRESENT':continue
                for own in node.ownership_units:
                    ident,start,end=own.rsplit(':',2)
                    assert spans[ident].raw_text[int(start):int(end)]==node.raw
                if name=='session_type':
                    assert node.value=='Practical' and node.raw.lower()=='lab'
                    found.append(group)
    assert found
    group=next(g for g in found if any(n.value=='SE Lab-H (C-7)' for n in g.domains['location']))
    assert any(n.value=='Process Modeling and Simulation' for n in group.domains['course_name'])
    assert any(n.value=='K1-Lab' for g in graph.groups for n in g.domains['location'])


def test_slash_venue_remains_unresolved_without_polluting_course_name():
    root=Path(__file__).resolve().parents[1]/'outputs/Chapter56_Experiment_Handover'
    reading=json.loads((root/'field_binding_final/page_012.json').read_bytes())['readings']
    reading['day_crops']={int(k):v for k,v in reading['day_crops'].items()}
    packet=CanonicalTimetable.model_validate(json.loads((root/'extraction/captures/page_012.json').read_bytes())['packet'])
    graph=stacked_graph(packet,reading,development_settings(),body_confidence=True,source_field_segmentation=True)
    ambiguous=[g for g in graph.groups if any(n.state=='UNRESOLVED' and n.raw and ' / ' in n.raw for n in g.domains['location'])]
    assert len(ambiguous)==2
    for group in ambiguous:
        assert all(n.value is None for n in group.domains['location'])
        assert all(' / ' not in str(n.value) for n in group.domains['course_name'])
