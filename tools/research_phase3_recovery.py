"""Source-backed recovery, production revalidation and matched calendar replay."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase3 import OUT,PRIVATE,P2PRIVATE,BASE,DEV,OLD,read,save,sha,check

def run():
    check()
    import pypdfium2 as pdfium
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import Graph,digest
    from backend.research.native_source import native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_recovery import recover_frame
    from backend.research.source_crosscheck import literal
    from backend.research.source_coordinates import pdf_bounds
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.calendar.models import Entry,CalendarPayload
    from tools.development_evidence_policy_v30 import box_for
    from tools.development_improvement_v30 import evaluate
    from uuid import uuid5,NAMESPACE_URL
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(DEV/'reference_projection.json')
    oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path'])
    source=read(ROOT/oracle['source_cases']['path']);casepages={p['page_id']:p['cases'] for p in source['pages']}
    source_path=ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf';source_hash=sha(source_path)
    document=pdfium.PdfDocument(source_path);summary=[]
    try:
        for path in sorted(BASE.glob('page_*.json')):
            page=path.stem;frame=read(ROOT/f'data/private_review/Advanced_Research_20261130/frames/{page}.json')
            old=Graph.model_validate(frame['sealed_stacked_graph'])
            captured=read(OLD/page/'fused_readings.json');tokens=read(P2PRIVATE/'native_v2'/f'{page}.json')['shared_evidence']
            readings=native_readings(captured,tokens)
            native=bind_native_routes(stacked_graph(CanonicalTimetable.model_validate(frame['packet']),readings,settings,
                body_confidence=False,source_field_segmentation=True))
            pdfpage=document[int(page.split('_')[1])-1];textpage=pdfpage.get_textpage();width,height=pdfpage.get_size()
            associations={};witnesses={}
            try:
                for group in old.groups:
                    box=box_for(group,old)
                    candidates=[g for g in native.groups if max(abs(a-b) for a,b in zip(box,box_for(g,native)))<1]
                    if len(candidates)!=1:raise ValueError('RECOVERY_SOURCE_ASSOCIATION')
                    associations[group.group_id]=candidates[0].group_id
                    regions=[r for r in readings['regions'] if max(abs(a-b) for a,b in zip(box,r['bbox']))<1]
                    if len(regions)!=1:raise ValueError('RECOVERY_CELL_ASSOCIATION')
                    raw=textpage.get_text_bounded(**pdf_bounds(pdfpage,box,tokens['width'],tokens['height']))
                    witnesses[group.group_id]={'raw':raw,'page':int(page.split('_')[1]),
                        'bbox':dict(zip(('x0','y0','x1','y1'),box))|{'coordinate_space':'PIXELS'},
                        'parser_agreement':literal(raw)==literal(regions[0]['raw'])}
            finally:textpage.close();pdfpage.close()
            recovered=recover_frame(frame,native,associations,witnesses,source_pdf_sha256=source_hash)
            decoded=decode_page(recovered,settings,config,projection['gold_fields'])
            refs=[r for r in projection['rows'] if r['scope']['page_id']==page]
            metrics=evaluate(decoded['predictions'],refs)
            initial=[];metadata=decoded['bundle'].packet.source
            for case in casepages[page]:
                if case['target']!='EVENT':continue
                payload=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'controlled:'+case['row_id'],
                    'revision_id':uuid5(NAMESPACE_URL,'phase3-initial:'+case['row_id']),'revision_digest':digest(['phase3-initial',case['row_id']]),
                    'source_document_id':metadata.source_document_id,'source_content_sha256':metadata.content_sha256,'mapping_evidence':()})
                initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':case['stable_key']}),payload=payload))
            targets=[r for r in oracle['rows'] if r['page_id']==page];keys={r['stable_key'] for r in targets if r['stable_key']}
            record={'page':page,'recovery':recovered['source_recovery'],'metrics':metrics,'routing':decoded['routing'],'calendar':[]}
            for state,entries in [('empty',()),('existing_correct',tuple(initial))]:
                def observed(current,target):
                    return {e.entry_id:payload_digest(e.payload) for e in current if
                        (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in keys)}
                if state=='existing_correct':assert all(observed(entries,t)==t['expected_entries'] for t in targets)
                for policy in ('selective','forced_intent'):
                    # Forced intent retains mandatory source and adapter gates.
                    routing=decoded['routing'] if policy=='selective' else [dict(r,score=1.) for r in decoded['routing']]
                    final,operations=calendar_page({**decoded,'routing':routing},entries,.5)
                    result={'state':state,'policy':policy,'operations':operations,
                        'rows':[{'row_id':t['row_id'],'harmful':observed(final.values(),t)!=t['expected_entries']} for t in targets]}
                    record['calendar'].append(result)
            save(PRIVATE/'recovery_v2'/f'{page}.json',record)
            summary.append({'page':page,'attempted':sum(h['attempted'] for h in recovered['source_recovery']['history']),
                'recovered':sum(h['recovered'] for h in recovered['source_recovery']['history']),
                'eligible':sum(r['gate_passed'] and not r['unresolved_soft_issue'] for r in decoded['routing']),**metrics['exact_event'],
                'calendar':record['calendar']})
            print('recovery revalidated',page,flush=True)
    finally:document.close()
    save(OUT/'recovery_results_v2.json',{'scope':'EXPOSED_DEVELOPMENT; actual TEST_ONLY memory planner; no real calendar writes/approvals',
        'pages':summary,'source_gold_in_inference':False,'new_independent_evaluation':False})

if __name__=='__main__':run()
