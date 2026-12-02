"""Source-evidence error detection and full memory-planner state replay."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,PRIVATE,BASE,DEV,OLD,read,save,ref

def register():
    target=OUT/'crosscheck_protocol.json' if not (OUT/'crosscheck_protocol.json').exists() else OUT/'crosscheck_protocol_v2.json'
    save(target,{'classification':'EXPLORATORY_DEVELOPMENT_ONLY',
        'reason':'Native acquisition succeeded; test a source disagreement detector without changing original OCR values or granting authority.',
        'fields':['course_name','location','session_type'],'normalisation':'Unicode NFC and whitespace only; no spelling substitution or Gold lookup.',
        'cases':'All20 exposed development pages. Same237-row independent oracle; original source ambiguity, policy, threshold, eligibility and planner unchanged.',
        'states':['empty','existing_correct'],'statistics':'Paired20-source-group resampling. Original R003 verdict unchanged.',
        'code':[ref(ROOT/'backend/research/source_crosscheck.py'),ref(Path(__file__))]})

def run():
    for record in read(sorted(OUT.glob('crosscheck_protocol*.json'))[-1])['code']:
        if ref(ROOT/record['path'])!=record:raise ValueError('CROSSCHECK_CODE_CHANGED')
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import Graph,digest
    from backend.research.native_source import native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.research.source_crosscheck import crosscheck
    from backend.calendar.models import Entry,CalendarPayload
    from tools.development_evidence_policy_v30 import box_for
    from uuid import uuid5,NAMESPACE_URL
    from tools.development_improvement_v30 import evaluate
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(DEV/'reference_projection.json')
    oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path'])
    source=read(ROOT/oracle['source_cases']['path']);source_pages={p['page_id']:p['cases'] for p in source['pages']}
    rows=[];detection=[]
    for path in sorted(BASE.glob('page_*.json')):
        page=path.stem
        frame=read(ROOT/f'data/private_review/Advanced_Research_20261130/frames/{page}.json')
        decoded=decode_page(frame,settings,config,projection['gold_fields'])
        original=Graph.model_validate(frame['sealed_stacked_graph'])
        captured=read(OLD/page/'fused_readings.json')
        tokens=read(PRIVATE/'native_v2'/f'{page}.json')['shared_evidence']
        native=bind_native_routes(stacked_graph(CanonicalTimetable.model_validate(frame['packet']),native_readings(captured,tokens),settings,
            body_confidence=False,source_field_segmentation=True))
        references=[r for r in projection['rows'] if r['scope']['page_id']==page]
        correct={a for a,_ in evaluate(decoded['predictions'],references)['exact_pairs']}
        checks={}
        for event in decoded['events']:
            gid=next(g for g in original.groups if frame['authority_by_group'][g.group_id]['source_session_id']==event.identity.stable_source_session_id)
            box=box_for(gid,original)
            groups=[g for g in native.groups if max(abs(a-b) for a,b in zip(box,box_for(g,native)))<1]
            if len(groups)!=1:raise ValueError('CROSSCHECK_SOURCE_ASSOCIATION')
            checks[event.candidate_id]=crosscheck(event.revision.content.model_dump(mode='json'),groups[0])
        targets=[r for r in oracle['rows'] if r['page_id']==page];keys={r['stable_key'] for r in targets if r['stable_key']}
        metadata=decoded['bundle'].packet.source;initial=[]
        for case in source_pages[page]:
            if case['target']!='EVENT':continue
            payload=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'controlled:'+case['row_id'],
                'revision_id':uuid5(NAMESPACE_URL,'phase2-controlled:'+case['row_id']),'revision_digest':digest(['phase2-control',case['row_id']]),
                'source_document_id':metadata.source_document_id,'source_content_sha256':metadata.content_sha256,'mapping_evidence':()})
            initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':case['stable_key']}),payload=payload))
        for route in decoded['routing']:
            eligible=route['gate_passed'] and not route['unresolved_soft_issue'] and route['score'] is not None and route['score']>=.5
            detection.append({'page':page,'id':route['ledger_id'],'eligible':eligible,'correct':route['ledger_id'] in correct,
                'additional_gate_passed':checks[route['ledger_id']]['additional_gate_passed'],
                'reasons':checks[route['ledger_id']]['reason_codes']})
        for state,entries in [('empty',()),('existing_correct',tuple(initial))]:
            def observed(current,target):
                return {e.entry_id:payload_digest(e.payload) for e in current if
                    (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in keys)}
            if state=='existing_correct':assert all(observed(entries,t)==t['expected_entries'] for t in targets)
            routing=[{**r,'gate_passed':r['gate_passed'] and checks[r['ledger_id']]['additional_gate_passed']} for r in decoded['routing']]
            final,operations=calendar_page({**decoded,'routing':routing},entries,.5)
            outcomes=[{'row_id':t['row_id'],'harmful':observed(final.values(),t)!=t['expected_entries']} for t in targets]
            record={'page':page,'state':state,'rows':outcomes,'operations':operations,
                'execution':'Actual TEST_ONLY ephemeral-memory eligibility/planner; no real account, approval or external mutation.'}
            save(PRIVATE/'source_crosscheck'/f'{page}_{state}.json',record);rows.append(record)
    save(OUT/'crosscheck_results.json',{'scope':'DEVELOPMENT; native-source additional gate, not autonomous native correction',
        'detection':detection,'calendar':rows,'original_values_unchanged':True,'external_writes':0})

if __name__=='__main__':{'register':register,'run':run}[sys.argv[1]]()
