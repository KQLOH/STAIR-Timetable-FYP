"""Agreed POST_EXPOSURE calibration of the final frozen Phase3 pipeline.

Only historical29-page inputs are read. Gold is scored after reconstruction;
source exclusions/identity/absence are the existing confirmed metadata.
"""
from pathlib import Path
from collections import Counter
from datetime import date,datetime,time,timedelta,timezone
from uuid import uuid5,NAMESPACE_URL
from types import SimpleNamespace
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINAL,read,save,sha,ref
VAL=ROOT/'data/private_review/Spring2026_PRE03_v1'
HIST=ROOT/'data/private_review/Spring2026_Corrected_v1/validation'
GOLD=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/validation_gold_manifest.json'
PDF=ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf'


def source_oracle():
    """Same independently source-authored recipe as original release, no mapper."""
    existing=PRIVATE/'historical_source_oracle.json';authored=PRIVATE/'historical_source_cases.json'
    if existing.exists() and authored.exists():
        oracle=read(existing)
        if sha(authored)!=oracle['source_cases']['sha256']:raise ValueError('SOURCE_ORACLE_BINDING_CHANGED')
        return read(authored),oracle
    from backend.research.spring2026_oracle import STATE_FIELDS,compile_oracle
    from backend.research.spring2026_release import FileEvidence
    from backend.models.event import stable_session_key
    gold=read(GOLD);pages=[]
    evidence={'source':ref(PDF),'labels':ref(GOLD),
              'controlled_authorisation':ref(OUT.parent.parent/'PRE01_Final_Closure/confirmed_branch_decisions.json')}
    for path in sorted(HIST.glob('page_*/decoded.json')):
        page=path.parent.name;frame=read(VAL/page/'sealed_frame.json');metadata=frame['packet']['source'];scenario=frame['controlled_occurrence']
        cases=[]
        from zoneinfo import ZoneInfo
        first=date.fromisoformat(scenario['week'][0]);zone=ZoneInfo(scenario['timezone'])
        for item in gold['events']:
            if item['page_id']!=page:continue
            c=item['label']['revision']['content'];sid=item['source_session_id'];local=first+timedelta(days=c['day_of_week']-1)
            occurrence={k:datetime.combine(local,time.fromisoformat(c[field]),zone).isoformat()
                        for k,field in (('start','start_time'),('end','end_time'))}
            occurrence['source_local_date']=local.isoformat()
            payload={k:None for k in STATE_FIELDS}
            payload.update(schema_version='m6-local-v1',stable_key=stable_session_key(metadata['source_family_id'],metadata['timetable_id'],sid),
                source_family_id=metadata['source_family_id'],timetable_id=metadata['timetable_id'],source_session_id=sid,
                source_timezone=scenario['timezone'],title=' · '.join(c.get(k) for k in ('course_code','course_name','session_type','section') if c.get(k)),
                cohort_id=metadata['timetable_id'],occurrences=[occurrence],excluded_dates=[])
            for k in ('course_code','course_name','session_type','section','lecturer','location','location_detail','source_class_status','recurrence','teaching_weeks','excluded_weeks'):payload[k]=c.get(k)
            cases.append({'row_id':'calendar:'+item['reference_event_id'],'stable_key':payload['stable_key'],'target':'EVENT',
                'expected_payload':payload,'reference_event_id':item['reference_event_id'],'evidence_ids':['source','labels','controlled_authorisation']})
        pages.append({'page_id':page,'initial_snapshot':[],'authority':{'edition_effective_interval':'controlled_authorisation',
            'timezone':'controlled_authorisation','class_exceptions':'controlled_authorisation','independent_reference':'labels'},'cases':cases})
    cases={'schema_version':'spring2026-independent-source-oracle-v1','basis':'INDEPENDENT_SOURCE_REFERENCE',
        'gold_sha256':gold['parent_corpus_gold_sha256'],'evidence':evidence,'pages':pages,
        'disclosure':'Independent of predictions; originalD2teamGold and existing controlled-week/D7context. Not external independent verification or institutional effective dates.'}
    path=PRIVATE/'historical_source_cases.json';save(path,cases)
    oracle=compile_oracle(ROOT,FileEvidence.model_validate(ref(path)));save(PRIVATE/'historical_source_oracle.json',oracle)
    return cases,oracle


def capture_recovery(frame,readings,tokens,pdfpage,settings):
    from backend.reconstruction.models import Graph
    from backend.models.event import CanonicalTimetable
    from backend.research.native_source import native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_recovery import recover_frame
    from backend.research.source_coordinates import pdf_bounds
    from backend.research.source_crosscheck import literal
    from tools.development_evidence_policy_v30 import box_for
    old=Graph.model_validate(frame['sealed_stacked_graph']);readings=native_readings(readings,tokens)
    native=bind_native_routes(stacked_graph(CanonicalTimetable.model_validate(frame['packet']),readings,settings,
        body_confidence=False,source_field_segmentation=True))
    links={};witnesses={};text=pdfpage.get_textpage()
    try:
        for group in old.groups:
            box=box_for(group,old);candidates=[g for g in native.groups if max(abs(a-b) for a,b in zip(box,box_for(g,native)))<1]
            regions=[r for r in readings['regions'] if max(abs(a-b) for a,b in zip(box,r['bbox']))<1]
            if len(candidates)!=1 or len(regions)!=1:raise ValueError('HISTORICAL_SOURCE_ASSOCIATION_NOT_UNIQUE')
            links[group.group_id]=candidates[0].group_id
            raw=text.get_text_bounded(**pdf_bounds(pdfpage,box,tokens['width'],tokens['height']))
            witnesses[group.group_id]={'raw':raw,'page':int(frame['scope']['page_id'].split('_')[1]),
                'bbox':dict(zip(('x0','y0','x1','y1'),box))|{'coordinate_space':'PIXELS'},
                'parser_agreement':literal(raw)==literal(regions[0]['raw'])}
    finally:text.close()
    return recover_frame(frame,native,links,witnesses,source_pdf_sha256=sha(PDF))


def selection_input(rows,config):
    from typing import Literal
    from backend.models.evidence import ContractModel
    from backend.review.operating_point import ValidationRow
    class HistoricalSelection(ContractModel):
        version:str='pre03-arithmetic-post-exposure-envelope-v1'
        origin:Literal['POST_EXPOSURE_CALIBRATION']='POST_EXPOSURE_CALIBRATION'
        partition:Literal['historical_calibration']='historical_calibration'
        pipeline_digest:str
        scoring_configuration_digest:str
        pre01_artifact_digest:str
        pre02_artifact_digest:str
        tau_grid:tuple[float,...]
        rows:tuple[ValidationRow,...]
    from backend.review.selection import TAU_GRID
    from backend.reconstruction.models import digest
    return HistoricalSelection(pipeline_digest=digest({'actual_code':ref(FINAL/'Selected_Implementation_Seal.json'),
            'selected_configuration':config.checksum(),'amendment':ref(OUT/'Confirmed_Amendment_Agreement.json')}),
        scoring_configuration_digest=config.checksum(),pre01_artifact_digest=sha(GOLD),
        pre02_artifact_digest=sha(FINAL/'Selected_Runtime_Configuration.json'),tau_grid=TAU_GRID,rows=rows)


def run(*,calendar_alignment_correction=False):
    import pdfplumber,pypdfium2 as pdfium
    from backend.reconstruction.models import digest
    from backend.research.native_source import native_tokens
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.calendar.models import Entry,CalendarPayload
    from backend.review.operating_point import select_operating_point
    from tools.spring2026_corrected_execution import matcher,excluded_groups
    agreement=read(OUT/'Confirmed_Amendment_Agreement.json')
    assert sha(ROOT/agreement['amendment']['path'])==agreement['amendment']['sha256']
    assert agreement['historical_selection_allowed']
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json')
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    cases,oracle=source_oracle();casepages={p['page_id']:p['cases'] for p in cases['pages']}
    paths=sorted(HIST.glob('page_*/decoded.json'));assert len(paths)==29
    inputs=[ref(GOLD),ref(PDF),ref(FINAL/'Selected_Runtime_Configuration.json'),ref(OUT/'Confirmed_Amendment_Agreement.json')]
    for p in paths:
        page=p.parent.name;inputs += [ref(VAL/page/n) for n in ('sealed_frame.json','fused_readings.json','source_200dpi.png')]
        inputs.append(ref(p))
    suffix='_v2' if calendar_alignment_correction else ''
    if not calendar_alignment_correction:raise ValueError('Original run preserved; use --correct-calendar-alignment for the diagnosed wrapper defect.')
    save(OUT/f'Historical_Execution_Freeze{suffix}.json',{'code':ref(Path(__file__)),'selected_code':ref(FINAL/'Selected_Implementation_Seal.json'),
        'inputs':inputs,'oracle':ref(PRIVATE/'historical_source_oracle.json'),'scope':'POST_EXPOSURE_CALIBRATION_AND_MATCHED_REPLAY_NOT_NEW_TEST',
        'configuration':config.model_dump(mode='json'),'parameters_changed':False,'reference_values_used_in_inference':False,
        'correction':'Synchronise source-exclusion filtering across events, routing AND calendar bundle.packet.events. Original calendar rows invalid; selection arithmetic unaffected.',
        'prior_execution':ref(OUT/'Historical_Execution_Freeze.json'),
        'prior_code_preserved':ref(PRIVATE/'historical_runner_before_calendar_alignment.py')})
    m=matcher();allrows=[];records=[];source=pdfplumber.open(PDF);witness=pdfium.PdfDocument(PDF)
    try:
        for path in paths:
            page=path.parent.name;directory=VAL/page;frame=read(directory/'sealed_frame.json');prior=read(path)
            excluded=excluded_groups(frame,read(directory/'decoded.json'))
            excluded_ids={frame['authority_by_group'][g]['source_session_id'] for g in excluded}
            from PIL import Image
            with Image.open(directory/'source_200dpi.png') as raster:width,height=raster.size
            shared={'source_id':frame['packet']['source']['source_document_id'],'page_id':page,
                    'split':'historical_calibration','width':width,'height':height,
                    'image_path':str(directory/'source_200dpi.png'),'tokens':[],'raw_text':''}
            native=native_tokens(source.pages[int(page.split('_')[1])-1],shared)
            pdfpage=witness[int(page.split('_')[1])-1]
            try:recovered=capture_recovery(frame,read(directory/'fused_readings.json'),native,pdfpage,settings)
            finally:pdfpage.close()
            outputs={};detail={'page':page,'recovery':recovered['source_recovery'],'source_excluded_groups':sorted(excluded),'methods':{}}
            # Exact source-only existing exclusion scope, never a new spelling/value mask.
            for name,current in [('raw_no_recovery',frame),('recovered',recovered)]:
                d=decode_page(current,settings,config,projection['gold_fields'])
                omit={e.candidate_id for e in d['events'] if e.identity.stable_source_session_id in excluded_ids}
                predictions=[p for p in d['predictions'] if p['id'] not in omit]
                metrics=m.evaluate(predictions,prior['references'],projection['mandatory'],projection['conditional'])
                good={p for p,r in metrics['exact_pairs']};routes=[]
                events={e.candidate_id:e for e in d['events']}
                seen=set()
                for route in d['routing']:
                    if route['ledger_id'] in omit:continue
                    event=events[route['ledger_id']];sid=event.identity.stable_source_session_id;seen.add(sid)
                    routes.append({**route,'page_id':page,'source_session_id':sid,'exact_event_correct':route['ledger_id'] in good})
                for gid,a in current['authority_by_group'].items():
                    sid=a['source_session_id']
                    if sid in excluded_ids or sid in seen:continue
                    routes.append({'ledger_id':'unresolved:'+page+':'+gid,'revision_digest':digest([page,gid]),'score':None,
                        'gate_passed':False,'hard_violation':False,'unresolved_soft_issue':True,'review_eligible':False,
                        'page_id':page,'source_session_id':sid,'exact_event_correct':False})
                kept_events=tuple(e for e in d['events'] if e.candidate_id not in omit)
                kept_routing=[r for r in d['routing'] if r['ledger_id'] not in omit]
                bundle=d['bundle'].model_copy(update={'packet':d['bundle'].packet.model_copy(update={'events':kept_events})})
                assert [e.candidate_id for e in bundle.packet.events]==[r['ledger_id'] for r in kept_routing]
                outputs[name]={**d,'events':kept_events,'routing':kept_routing,'bundle':bundle}
                detail['methods'][name]={'metrics':metrics,'routing':routes,'predictions':predictions,'calendar':[]}
                if name=='recovered':
                    for r in routes:
                        allrows.append({'ledger_id':r['ledger_id'],'source_page_id':page,'source_sha256':frame['packet']['source']['content_sha256'],
                            'reference_digest':sha(GOLD),'revision_digest':r['revision_digest'],'score':r['score'],
                            'gate_passed':r['gate_passed'] and not r['unresolved_soft_issue'],
                            'exact_event_correct':r['exact_event_correct'],'hard_violation':r['hard_violation']})
            # All10point calendar results can be reused after selection without rerunning decoding.
            targets=[r for r in oracle['rows'] if r['page_id']==page];known={r['stable_key'] for r in targets if r['stable_key']}
            initial=[];metadata=frame['packet']['source']
            for case in casepages[page]:
                p=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'source:'+case['row_id'],
                    'revision_id':uuid5(NAMESPACE_URL,'historical-initial:'+case['row_id']),'revision_digest':digest(['historical-source',case['row_id']]),
                    'source_document_id':metadata['source_document_id'],'source_content_sha256':metadata['content_sha256'],'mapping_evidence':()})
                initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':case['stable_key']}),payload=p))
            def state(entries,target):
                return {e.entry_id:payload_digest(e.payload) for e in entries if
                    (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in known)}
            assert all(state(initial,t)==t['expected_entries'] for t in targets)
            from backend.review.selection import TAU_GRID
            for name,d in outputs.items():
                for initial_state,entries in [('empty',()),('existing_correct',tuple(initial))]:
                    for tau in (*TAU_GRID,0.):
                        # tau0forces all non-null-scored rows while retaining every gate.
                        final,operations=calendar_page(d,entries,tau)
                        detail['methods'][name]['calendar'].append({'initial_state':initial_state,'tau':tau,'operations':operations,
                            'rows':[{'row_id':t['row_id'],'harmful':state(final.values(),t)!=t['expected_entries']} for t in targets]})
            save(PRIVATE/f'historical_pages{suffix}'/f'{page}.json',detail)
            records.append({'page':page,'raw':detail['methods']['raw_no_recovery']['metrics']['exact_event'],
                'recovered':detail['methods']['recovered']['metrics']['exact_event'],
                'attempted':sum(h['attempted'] for h in recovered['source_recovery']['history']),
                'recovered_groups':sum(h['recovered'] for h in recovered['source_recovery']['history']),
                'refusals':dict(Counter(r for h in recovered['source_recovery']['history'] for r in h['refusal_reasons']))})
            print('final-version historical replay',page,records[-1]['recovered'],flush=True)
    finally:source.close();witness.close()
    assert len(allrows)==307,('Historical common-ledger count changed',len(allrows))
    data=selection_input(allrows,config);save(PRIVATE/f'historical_selection_input{suffix}.json',data.model_dump(mode='json'))
    result=select_operating_point(data)
    result.update(scope='AGREED_POST_EXPOSURE_CALIBRATION',new_independent_validation=False,
        active_calendar_authority=False,formal_original_PRE03_pass_claimed=False,
        inherited_pre01_reference='Existing unchangedD2validationGold',inherited_pre02_reference='Final selected configuration binding, not a newly executed original full grid.')
    assert result['candidate_vector']==read(OUT/'Historical_Threshold_Selection.json')['candidate_vector']
    save(OUT/f'Historical_Threshold_Selection{suffix}.json',result)
    save(OUT/f'Historical_Page_Results{suffix}.json',{'pages':records,'ledger_rows':len(allrows),'references':307,'source_gold_unchanged':True})
    print('Actual agreed historical threshold result:',result['selected_tau'],result['selection_status'])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--correct-calendar-alignment',action='store_true')
    run(calendar_alignment_correction=parser.parse_args().correct_calendar_alignment)
