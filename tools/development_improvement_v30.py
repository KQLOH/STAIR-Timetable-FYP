"""New development/exploratory epoch; all previous frozen runs remain immutable."""
import argparse,json,sys,shutil,re,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_corrected_execution import H,BASE,DEV,CLOSED,read,ref,matcher
from backend.reconstruction.models import digest
OUT=H/'Development_Improvement_20261130';PRIVATE=ROOT/'data/private_review/Development_Improvement_20261130'
OLD=ROOT/'data/private_review/Spring2026_Corrected_v1/robustness'
def save(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False)
def freeze():
    files=sorted((ROOT/'backend').rglob('*.py'))+[Path(__file__).resolve(),ROOT/'tools/spring2026_shared_atlas.py']
    manifest={'epoch':'DEVELOPMENT_IMPROVEMENT_20261130','sources':[ref(p) for p in files],
        'scope':'Development20 only for extraction/routing/robustness. Existing20 R005 cohort is exposed: exploratory after development conformance, no tuning.',
        'old_results_immutable':True,'new_independent_performance_claim':False,'parameters':'Keep numeric selected tuple; no new formal configuration/threshold selection claimed.',
        'ablation':'Frozen original B1/B2 retained; new stronger B2 is a separately labelled comparator.',
        'OCR_inputs':'Same source200/400 raster pair. Native higher-resolution header is also exposed as shared OCR tokens to the baselines. Half condition means100/200dpi pair, not100dpi-only.',
        'provider':'One-forward-pass constrained window choice plus deterministic JSON/facts; not unrestricted JSON generation or model factuality.'}
    save(OUT/'improvement_manifest.json',manifest)
def capture():
    original=ROOT/'data/private_review/Spring2026_Corrected_v1/robustness/capture_adapter.py'
    text=original.read_text(encoding='utf-8').replace("sys.path.insert(0,str(SNAPSHOT));sys.path.insert(1,str(ROOT))","sys.path.insert(0,str(ROOT));sys.path.insert(1,str(SNAPSHOT))")
    text=text.replace('read_groups(image,sidecar.pages[0],body_image=body)','read_groups(image,sidecar.pages[0],body_image=body,robust=True)')
    adapter=PRIVATE/'capture_adapter.py';adapter.parent.mkdir(exist_ok=True,parents=True)
    if not adapter.exists():adapter.write_text(text,encoding='utf-8')
    jobs=[]
    pages=[int(p.stem.split('_')[1]) for p in sorted(BASE.glob('page_*.json'))]
    for variant in ('blur','half'):
        folder=PRIVATE/variant;folder.mkdir(exist_ok=True);entries=[]
        for page in pages:
            frame=read(BASE/f'page_{page:03d}.json');entries.append({'page':page,'cohort':frame['scope']['timetable_id']})
            dest=folder/f'page_{page:03d}';dest.mkdir(exist_ok=True)
            for name in ('source_200dpi.png','source_400dpi.png','raw_capture.json'):
                if not (dest/name).exists():shutil.copy2(OLD/variant/f'page_{page:03d}'/name,dest/name)
            jobs.append((variant,page))
        if not (folder/'capture_plan.json').exists():save(folder/'capture_plan.json',{'partition':'development','pages':entries,
            'output_directory':folder.relative_to(ROOT).as_posix(),'corpus_gate_status':'READY','source_pdf':'PRE_RENDERED_SOURCE_PAIR'})
    def job(item):
        variant,page=item;folder=PRIVATE/variant;dest=folder/f'page_{page:03d}'
        if (dest/'capture_complete.json').exists():return {'variant':variant,'page':page,'status':read(dest/'capture_complete.json')['status']}
        p=subprocess.run([sys.executable,str(adapter),'--plan',str(folder/'capture_plan.json'),'--pages',str(page)],capture_output=True,text=True,timeout=600)
        (dest/'execution.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf-8')
        return {'variant':variant,'page':page,'exit_code':p.returncode,'status':read(dest/'capture_complete.json')['status'] if (dest/'capture_complete.json').exists() else 'EXECUTION_FAILURE'}
    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in as_completed([pool.submit(job,x) for x in jobs]):results.append(f.result());print(results[-1],flush=True)
    save(OUT/'robust_acquisition.json',results)
def policy():
    p=read(BASE/'d5_runtime_cached_v2.json');p['artifacts']={**p['artifacts'],'code':digest(read(OUT/'improvement_manifest.json'))};return p
def evaluate(preds,refs):
    from backend.research.spring2026_venue import bind_matcher
    projection=read(DEV/'reference_projection.json');unknown={r['id'] for r in refs if r['fields']['location']['state']=='UNKNOWN'}
    fn=bind_matcher(matcher(),unknown) if unknown else matcher().evaluate
    return fn(preds,refs,projection['mandatory'],projection['conditional'])
def score():
    from backend.models.event import CanonicalTimetable
    from backend.layout.ruled_models import RuledEvidence
    from backend.research import stacked_grid_ocr
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry,decode_page,project_event
    from backend.baselines.stacked_rule_v3 import StackedRuleBaseline
    from tools.spring2026_shared_atlas import acquire_tokens
    from backend.research.spring2026_controlled_occurrence import contextualize_graph
    from backend.reconstruction.decoder import decode
    import importlib,types
    package=types.ModuleType('baselines');package.__path__=[str(H/'baseline_implementations')];sys.modules['baselines']=package
    b1=importlib.import_module('baselines.baseline_b1_v1');b2=importlib.import_module('baselines.baseline_b2_axis_v2')
    from backend.layout.clock_axis import resolve_axis
    strong=StackedRuleBaseline(H/'baseline_implementations');projection=read(DEV/'reference_projection.json')
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy());rows=[];routes=[]
    mapfields={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time','location':'venue',
        'session_type':'class_type','lecturer':'lecturer','section':'section','recurrence':'recurrence','teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    for variant in ('clean','blur','jpeg','half'):
        folder=OLD/variant if variant in ('clean','jpeg') else PRIVATE/variant
        for directory in sorted(folder.glob('page_*')):
            page=directory.name;dest=PRIVATE/'scored'/variant/(page+'.json')
            if variant in ('blur','half'):
                while not (directory/'capture_complete.json').exists() and not (directory/'execution.log').exists():time.sleep(2)
            if dest.exists():record=read(dest)
            else:
                frame=read(BASE/(page+'.json'));raw=read(directory/'raw_capture.json');preds={'P1':[],'B1':[],'B2_original':[],'B2_v3':[]};status='SOURCE_OCR_REJECTED'
                graph=None
                if (directory/'fused_readings.json').exists():
                    readings=read(directory/'fused_readings.json');readings['day_crops']={int(k):v for k,v in readings['day_crops'].items()}
                    try:
                        graph=stacked_graph(CanonicalTimetable.model_validate(raw['packet']),readings,settings,body_confidence=True,source_field_segmentation=True)
                        graph=contextualize_graph(graph,frame['controlled_occurrence']);d=decode(graph,settings,'constrained');status=d['canonical_output']['status'] if d['canonical_output'] else d['status']
                        if d['canonical_output']:preds['P1']=[project_event(e,frame['scope'],projection['gold_fields']) for e in CanonicalTimetable.model_validate(d['canonical_output']['packet']).events]
                    except (ValueError,KeyError) as exc:status='ALGORITHM_REJECTION:'+str(exc)
                tokenfile=directory/('robustness_tokens.json' if variant in ('clean','jpeg') else 'improved_shared_tokens.json')
                if not tokenfile.exists():
                    if (directory/'fused_readings.json').exists():
                        tokens=acquire_tokens(directory,stacked_grid_ocr,RuledEvidence.model_validate(raw['sidecar']).pages[0],CanonicalTimetable.model_validate(raw['packet']),robust=True)
                    else:
                        sidecar=RuledEvidence.model_validate(raw['sidecar']).pages[0]
                        tokens={'source_id':raw['packet']['source']['source_document_id'],'page_id':page,'split':'development',
                            'width':sidecar.width,'height':sidecar.height,'image_path':str(directory/'source_200dpi.png'),
                            'tokens':[{'token_id':w.evidence_id,'text':w.text,'confidence':w.confidence,'reading_order':w.reading_order,
                                'bbox':[w.bbox.x0,w.bbox.y0,w.bbox.x1,w.bbox.y1],'page_num':1} for w in sidecar.words]}
                        tokens['raw_text']='\n'.join(w['text'] for w in tokens['tokens'])
                        tokens['policy']='Common original OCR; new grid/crop acquisition rejected source; all references remain in denominator.'
                    save(tokenfile,tokens)
                else:tokens=read(tokenfile)
                output={'B1':b1.predict(tokens),'B2_original':b2.predict(tokens,clock_axis_resolver=resolve_axis),'B2_v3':strong.predict(tokens)}
                for method,result in output.items():
                    for p in result['records']:
                        fields={key:p['fields'][field]['value'] for key,field in mapfields.items() if p['fields'][field]['state']=='PRESENT'}
                        preds[method].append({'id':p['prediction_id'],'scope':frame['scope'],'fields':fields,'invalid':p['status']!='EVENT'})
                record={'page':page,'variant':variant,'predictions':preds,'status':status,'configuration_digest':config.checksum(),
                    'baseline_graph_search_used':False,'shared_evidence':ref(tokenfile),'new_independent_claim':False}
                save(dest,record)
            refs=[r for r in projection['rows'] if r['scope']['page_id']==page]
            for method,preds in record['predictions'].items():rows.append({'method':method,'variant':variant,'page':page,**evaluate(preds,refs)['exact_event']})
            print('development score',variant,page,record['status'],flush=True)
    save(OUT/'development_page_counts.json',rows)
    totals=[]
    for variant in ('clean','blur','jpeg','half'):
        for method in ('P1','B1','B2_original','B2_v3'):
            src=[r for r in rows if r['variant']==variant and r['method']==method];t,f,n=[sum(r[k] for r in src) for k in ('tp','fp','fn')]
            totals.append({'method':method,'variant':variant,'tp':t,'fp':f,'fn':n,'f1':2*t/(2*t+f+n) if 2*t+f+n else None})
    save(OUT/'development_metrics.json',totals);print(totals,flush=True)
def model():
    from backend.analysis.local_choice import LocalChoiceProvider
    from backend.analysis.grounded import validate_output
    provider=LocalChoiceProvider('C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b');t=time.monotonic();provider.load();cold=time.monotonic()-t
    # Development/synthetic conformance before touching exposed comparison inputs.
    p={'scope':{'start':'2026-11-30','end':'2026-11-30','timezone':'Asia/Kuala_Lumpur'},'facts':[], 'allowed_windows':[],
        'busy_intervals':[], 'availability_intervals':[], 'buffer_minutes':15}
    assert provider.complete_sync(p)['no_window']
    p['availability_intervals']=[{'start':'2026-11-30T08:00:00+08:00','end':'2026-11-30T09:00:00+08:00'}]
    p['allowed_windows']=[{'window_id':'W0',**p['availability_intervals'][0]}]
    smoke=provider.complete_sync(p);validate_output(smoke,p)
    save(OUT/'model_development_conformance.json',{'synthetic_valid':True,'no_window_valid':True,'cold_start_seconds':cold,'warm_trace':provider.last_trace,
        'old_timeout_false_comparison_preserved':'First diagnostic included cold load in30s; original benchmark warms before timing. Cold and warm are now recorded separately.'})
    save(OUT/'model_exploratory_condition.json',{'scope':'POST_EXPOSURE_EXPLORATORY_ON_EXISTING_20_INPUTS','parameters':'No tuning after development conformance',
        'code':ref(ROOT/'backend/analysis/local_choice.py'),'old_model_condition_unchanged':True,
        'strategy':'Single model forward-pass scores an allowed window label; deterministic copied facts/JSON; unchanged validator.',
        'not_free_JSON_generation':True,'human_usefulness_not_inferred':True,'new_independent_claim':False})
    records=[]
    for item in read(ROOT/'data/private_review/Spring2026_Formal_v1/r005/frozen_requests.json'):
        payload=item['provider_payload'];start=time.monotonic();error=None;answer=None;trace=None
        try:answer=provider.complete_sync(payload);validate_output(answer,payload);trace=provider.last_trace
        except (ValueError,TimeoutError,RuntimeError) as exc:error=type(exc).__name__+':'+str(exc)
        record={'masked_id':item['masked_id'],'validated':answer is not None and error is None,'error':error,'seconds':time.monotonic()-start,'trace':trace,'output':answer,'source_payload_digest':digest(payload)}
        save(PRIVATE/'model'/(item['masked_id']+'.json'),record);records.append(record);print('model',item['masked_id'],record['validated'],record['seconds'],flush=True)
    save(OUT/'model_exploratory_results.json',{'cases':records,'validated':sum(r['validated'] for r in records),'attempts':len(records),'old_validated':0,
        'old_failures':{'TimeoutError':16,'JSONDecodeError':4},'all_calls_local':True,'scope':'POST_EXPOSURE_EXPLORATORY_NEW_PROTOCOL_VARIANT','independent_human_ratings':0})
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('stage',choices=['freeze','capture','score','model']);args=cli.parse_args()
    OUT.mkdir(exist_ok=True);PRIVATE.mkdir(exist_ok=True,parents=True);globals()[args.stage]()
