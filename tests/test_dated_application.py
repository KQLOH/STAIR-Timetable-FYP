"""Synthetic bridge and preview regressions; no private source PDF in Git."""
from fastapi.testclient import TestClient
from backend.main import app
from backend.layout.dated_application import graph
from backend.services.event_adapter import adapt_tarumt_response
from backend.services.timetable_parser import parse_intranet_response
from tests.fixtures import timetable_html

def test_unmarked_existing_packet_does_not_activate_dated_bridge():
    packet=adapt_tarumt_response(parse_intranet_response(timetable_html()))
    assert graph(packet) is None

def test_preview_rejects_invalid_files():
    with TestClient(app) as client:
        assert client.post('/api/source/pdf-preview',content=b'not PDF',headers={'Content-Type':'application/pdf'}).status_code==422
        assert client.post('/api/source/pdf-preview',content=b'%PDF-',headers={'Content-Type':'image/png'}).status_code==415

def test_application_reader_cannot_change_baseline_routes():
    with TestClient(app) as client:
        assert client.post('/api/extract?pipeline=B1&application_reader=standard',content=b'not used').status_code==422

def dated_packet():
    packet=adapt_tarumt_response(parse_intranet_response(timetable_html()))
    event=packet.events[0]
    event=event.model_copy(update={'revision':event.revision.model_copy(update={'method_id':'source-dated-week-details-v2'})})
    return packet.model_copy(update={'events':(event,)})

def test_acquired_fields_survive_decoder_and_evidence_references_remain_bound():
    from backend.layout.service import reconstruct_layout
    packet=dated_packet();result,_,_=reconstruct_layout(packet)
    events=result['canonical_output']['packet']['events']
    assert len(events)==1
    assert events[0]['revision']['content']==packet.events[0].revision.content.model_dump(mode='json')
    ids={s.evidence_id for s in packet.evidence}
    assert all(set(o['evidence_ids'])<=ids for o in events[0]['revision']['observations'])

def test_bridge_still_rejects_invalid_time_interval():
    from backend.layout.service import reconstruct_layout
    packet=dated_packet();event=packet.events[0]
    revision=event.revision.model_copy(update={'content':event.revision.content.model_copy(update={'end_time':'08:00'})})
    packet=packet.model_copy(update={'events':(event.model_copy(update={'revision':revision}),)})
    result,_,_=reconstruct_layout(packet)
    assert result['canonical_output']['packet']['events']==[]
