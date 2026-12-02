"""Synthetic guards for the versioned post-exposure pipeline correction."""
from copy import deepcopy
from backend.reconstruction.models import digest
from backend.research.spring2026_execution import decode_page, grid_entry, calendar_page
from backend.calendar.eligibility import assess
from tools.spring2026_execution_smoke import fixture, FIELDS


def test_final_revision_and_full_eligibility_agree():
    frames, _, _, _, policy = fixture()
    settings, config = grid_entry((0,0,10000,1000,500,500,10000), policy)
    result = decode_page(frames[0],settings,config,FIELDS)
    assert result['status'] == 'COMPLETE_FINITE_SEARCH'
    assert len(result['events']) == 1
    event, = result['events']
    assert event.validation.revision_id == event.revision.revision_id
    assert assess(result['bundle'],event,test_authorized=True).sandbox_write_permitted
    entries, actions = calendar_page(result,(),.5)
    assert len(entries) == 1 and actions == {'CREATE':1}
    from backend.models.event import ConstraintStatus
    broken = event.model_copy(update={'validation':event.validation.model_copy(update={'status':ConstraintStatus.NOT_ASSESSABLE})})
    bad = {**result,'events':(broken,),'bundle':result['bundle'].model_copy(update={
        'packet':result['bundle'].packet.model_copy(update={'events':(broken,)})})}
    assert calendar_page(bad,(),.5)[0] == {}


def test_scenario_scope_participates_in_actual_joint_constraints():
    from backend.reconstruction.models import Graph, FieldNode
    from backend.reconstruction.candidates import build_graph
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.decoder import decode,components
    from backend.research.spring2026_controlled_occurrence import contextualize_graph
    frames, _, _, _, policy = fixture()
    settings,_ = grid_entry((0,0,10000,1000,500,500,10000),policy)
    graph=build_graph(CanonicalTimetable.model_validate(frames[0]['packet']),settings)
    one=graph.groups[0]
    # Two invented source regions state the same cohort/date/interval.
    # All synthetic evidence is shared so C01 is the only coupling guard.
    def clone(gid):
        return one.model_copy(update={'group_id':gid,'domains':{f:tuple(n.model_copy(update={
            'candidate_id':gid,'node_id':gid+':'+n.node_id,'shared':True}) for n in nodes)
            for f,nodes in one.domains.items()}})
    graph=graph.model_copy(update={'groups':(clone('a'),clone('b'))})
    graph=contextualize_graph(graph,{'week':['2026-01-05','2026-01-11'],'timezone':'Etc/UTC'})
    assert len(components(graph)) == 1
    p=decode(graph,settings,'constrained')['canonical_output']
    b=decode(graph,settings,'unconstrained')['canonical_output']
    assert p['status'] == b['status'] == 'COMPLETE_FINITE_SEARCH'
    assert len(p['packet']['events']) == 1
    assert len(b['packet']['events']) == 2
    assert any(f['rule_id']=='C01' and f['passed'] is False for f in b['findings'])


def test_generic_api_responses_do_not_cache_private_data():
    from fastapi.testclient import TestClient
    from backend.main import app
    response=TestClient(app).post('/api/reconstruction',json={})
    assert response.headers['cache-control'] == 'no-store'
