"""One historical-page diagnostic; never modifies decoder, labels or oracle."""
from tools.research_historical_calibration import *


def run():
    import pdfplumber,pypdfium2 as pdfium
    from PIL import Image
    from backend.research.native_source import native_tokens
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.calendar.mapping import map_event
    page='page_001';folder=VAL/page;frame=read(folder/'sealed_frame.json')
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json')
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    with Image.open(folder/'source_200dpi.png') as im:w,h=im.size
    metadata={'source_id':frame['packet']['source']['source_document_id'],'page_id':page,'width':w,'height':h,'tokens':[]}
    with pdfplumber.open(PDF) as pdf:
        tokens=native_tokens(pdf.pages[0],metadata)
    pdf=pdfium.PdfDocument(PDF);p=pdf[0]
    try:recovered=capture_recovery(frame,read(folder/'fused_readings.json'),tokens,p,settings)
    finally:p.close();pdf.close()
    # Match the execution wrapper's raw/recovered ordering and exclusions.
    decode_page(frame,settings,config,projection['gold_fields'])
    output=decode_page(recovered,settings,config,projection['gold_fields'])
    from tools.spring2026_corrected_execution import excluded_groups
    excluded=excluded_groups(frame,read(folder/'decoded.json'))
    excluded_ids={frame['authority_by_group'][g]['source_session_id'] for g in excluded}
    omit={e.candidate_id for e in output['events'] if e.identity.stable_source_session_id in excluded_ids}
    output={**output,'events':tuple(e for e in output['events'] if e.candidate_id not in omit),
            'routing':[r for r in output['routing'] if r['ledger_id'] not in omit]}
    cases=read(PRIVATE/'historical_source_cases.json')['pages'][0]['cases']
    expected={c['stable_key']:c['expected_payload'] for c in cases};differences=[]
    from datetime import timezone
    for event in output['events']:
        try:payload=map_event(output['bundle'],event)
        except Exception as e:
            differences.append({'id':event.candidate_id,'mapping_error':str(e)});continue
        if payload.stable_key not in expected:continue
        actual=payload.model_dump(mode='json');wanted=expected[payload.stable_key]
        # Compare instants after equivalent source-offset/UTC representation.
        from backend.calendar.models import Occurrence
        def normal(v):
            return [Occurrence.model_validate(x).model_copy(update={k:getattr(Occurrence.model_validate(x),k).astimezone(timezone.utc)
                    for k in ('start','end')}).model_dump(mode='json') for x in v]
        delta={k:{'reference':v,'actual':actual[k]} for k,v in wanted.items()
               if (normal(v)!=normal(actual[k]) if k=='occurrences' else v!=actual[k])}
        if delta:differences.append({'stable_key':payload.stable_key,'differences':delta})
    final,operations=calendar_page(output,(),.5)
    oracle=read(PRIVATE/'historical_source_oracle.json')
    state_differences=[]
    for target in oracle['rows']:
        if target['page_id']!=page or not target['stable_key']:continue
        actual={k:payload_digest(e.payload) for k,e in final.items() if e.payload.stable_key==target['stable_key']}
        if actual!=target['expected_entries']:
            state_differences.append({'row_id':target['row_id'],'expected':target['expected_entries'],'actual':actual})
    result={'page':page,'differences':differences,'calendar_differences':state_differences,'operations':operations,
            'reference_changed':False,'core_changed':False}
    save(PRIVATE/'Historical_Payload_Diagnostic_v3.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':run()
