"""Synthetic/development conformance, no protected source labels or approvals."""
from copy import deepcopy
import pytest
from backend.analysis.local_choice import LocalChoiceProvider,feasible_slot_exists
from backend.layout.ruled_capture import visible_grid
from backend.research.evidence_alternatives import evidence_routing,add_observed_alternatives

def payload():
    return {'scope':{'start':'2026-11-30','end':'2026-11-30','timezone':'Asia/Kuala_Lumpur'},'facts':[],
        'allowed_windows':[], 'busy_intervals':[], 'availability_intervals':[], 'buffer_minutes':15}
def test_empty_feasible_set_requires_independent_geometry():
    p=payload();provider=LocalChoiceProvider('missing-model')
    assert provider.complete_sync(p)['no_window'] and provider.model is None
    p['availability_intervals']=[{'start':'2026-11-30T08:00:00+08:00','end':'2026-11-30T09:00:00+08:00'}]
    assert feasible_slot_exists(p)
    with pytest.raises(ValueError,match='EMPTY_ALLOWLIST'):provider.complete_sync(p)
def test_invalid_allowlist_never_reaches_the_model():
    p=payload();p['allowed_windows']=[{'window_id':'W0','start':'2026-11-30T08:00:00+08:00','end':'2026-11-30T09:00:00+08:00'}]
    p['availability_intervals']=[{'start':'2026-11-30T08:00:00+08:00','end':'2026-11-30T10:00:00+08:00'}]
    p['busy_intervals']=[{'start':'2026-11-30T08:30:00+08:00','end':'2026-11-30T09:30:00+08:00'}]
    with pytest.raises(ValueError,match='buffered'):LocalChoiceProvider('missing-model').complete_sync(p)
def test_source_alternative_never_erases_original_or_gets_fake_confidence():
    from tools.spring2026_execution_smoke import fixture
    from backend.research.spring2026_execution import graph_for_frame,grid_entry
    frames,_,_,_,policy=fixture();settings,_=grid_entry((0,0,10000,1000,500,500,10000),policy)
    g=graph_for_frame(frames[0],settings);group=g.groups[0]
    row={'group_id':group.group_id,'field':'location','raw':'B2','value':'B2','engine':'synthetic-second-reader'}
    improved=add_observed_alternatives(g,[row]);domain=improved.groups[0].domains['location']
    assert len(domain)==len(group.domains['location'])+1
    assert next(n for n in domain if n.value=='B2').confidence is None
    row['value']='UNOBSERVED'
    with pytest.raises(ValueError,match='NOT_LITERAL'):add_observed_alternatives(g,[row])
def test_faint_grid_recovery_observes_pixels_not_labels():
    from PIL import Image,ImageDraw,ImageFilter
    image=Image.new('RGB',(500,500),'white');d=ImageDraw.Draw(image)
    for x in (20,100,200,300,400):d.line((x,20,x,460),fill=(185,185,185),width=2)
    for y in (20,100,200,300,460):d.line((20,y,400,y),fill=(185,185,185),width=2)
    assert visible_grid(image)['status']=='NO_SUPPORTED_GRID'
    assert visible_grid(image,pixel_threshold=210)['status']=='MEASURED'

def test_observed_time_alternative_still_obeys_temporal_constraint():
    from tools.spring2026_execution_smoke import fixture
    from backend.research.spring2026_execution import graph_for_frame,grid_entry
    from backend.reconstruction.decoder import decode
    frames,_,_,_,policy=fixture()
    settings,_=grid_entry((0,0,10000,1000,500,500,10000),policy)
    graph=graph_for_frame(frames[0],settings)
    group=graph.groups[0]
    graph=add_observed_alternatives(graph,[{'group_id':group.group_id,'field':'end_time',
        'raw':'08:00','value':'08:00','confidence':1,'engine':'synthetic-second-reader'}])
    assert any(n.value=='08:00' for n in graph.groups[0].domains['end_time'])
    output=decode(graph,settings,'constrained')['canonical_output']
    assert output['status']=='COMPLETE_FINITE_SEARCH'
    assert [e['revision']['content']['end_time'] for e in output['packet']['events']]==['10:00']
