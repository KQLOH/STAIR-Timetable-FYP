"""Prospective phase-2 development. No held-out inference or original overwrites."""
from pathlib import Path
import argparse, csv, hashlib, json, math, shutil, subprocess, sys, time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'outputs/Chapter56_Experiment_Handover/Research_Phase2_20261201'
PRIVATE = ROOT / 'data/private_review/Research_Phase2_20261201'
BASE = ROOT / 'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
DEV = BASE.parent / 'authorized_development_v2'
OLD = ROOT / 'data/private_review/Spring2026_Corrected_v1/robustness/clean'
ADV = ROOT / 'outputs/Advanced_Research_Development_20261130'

def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):
    with Path(p).open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()
def save(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
def ref(p): return {'path': str(Path(p).resolve().relative_to(ROOT)), 'sha256': sha(p)}
def files():
    return sorted(p for folder in ('backend', 'frontend', 'tools', 'tests') for p in (ROOT/folder).rglob('*')
                  if p.is_file() and p.suffix in {'.py','.js','.cjs','.mjs','.css','.html','.cmd'}
                  and '__pycache__' not in p.parts)

def preserve():
    records=[]
    for p in files():
        target=PRIVATE/'stable_source'/p.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,target);records.append(ref(p))
    git=lambda *args:subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
    save(OUT/'stable_preservation.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'head':git('rev-parse','HEAD'),'branch':git('branch','--show-current'),
        'status':git('status','--short'),'source_files':records,'snapshot':str(PRIVATE/'stable_source'),
        'old_evidence':'All original outputs/data and approvals remain unchanged; no git reset or deployment.',
        'research_defaults':'Stable defaults remain active; new algorithms are opt-in.'})

def protocol():
    save(OUT/'revised_protocol.json',{
        'version':'STAIR-phase2-v1','classification':'PROSPECTIVE_DEVELOPMENT_SPECIFICATION_NOT_SUPERVISOR_APPROVAL',
        'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'RQs_ROs':'Retain RQ1-4 and RO1-4. No demotion of recommendation research.',
        'original_gates':'Original H1-H4 results and criteria remain unchanged and separately reported.',
        'authority':'User explicitly authorises research development and justified revisions in this chat. D1-D7 reused in original scope only. New formal amendments/source permissions/human eligibility are not fabricated.',
        'RQ1':{'methods':['frozen B1','B2_v5','P1','native-text B1/B2_v5/P1'],
            'change':'Source-native PDF words plus measured source geometry, separate input condition. No OCR confidence invented.',
            'primary':'Exact-event F1; retain two-baseline H1 CI>0 and observed delta>=.01 for prospective formal evaluation.',
            'development':'20 existing pages, 217 references. All methods receive same words within an input condition; no native-versus-OCR decoder attribution.'},
        'RQ2':{'change':'Retain source-supported raw clock alternatives until explicit axis-consistency intervention; compare independent literal choice, interval-only choice and globally contiguous same-day resolution.',
            'boundaries':'New axis-stage mechanism diagnostic, not a replacement claim about full-event decoder constraints. S01/S02 and calendar safeguards remain shared.',
            'metrics':['exact printed interval agreement','invalid intervals','source ambiguity','axis recovery'],
            'hypothesis':'New diagnostic: joint source-axis consistency improves clock binding versus independent literal interpretation. Original H2 remains required for full-event constraint claims.'},
        'RQ3':{'change':'Finite-sample upper confidence bounds for calibration-group failure, finite threshold family with Bonferroni control; no probability certificate from heuristic scores.',
            'parameters':{'risk_limit':.05,'alpha':.05,'thresholds':[round(.5+.05*i,2) for i in range(10)]},
            'unit':'One source dependency group; error if any accepted event in a group is wrong. This upper-bounds average within-accepted-group error, NOT pooled event risk or state HFSL.',
            'states':['empty first import','existing correct','reference NO_ACTION when genuine controls eligible'],
            'H3a':'Original coverage>=.80, zero accepted hard violations and matched-volume risk guards retained.',
            'H3b':'State-stratified HFSL, omission and wrong-write counts; original primary strict HFSL rule not retrospectively replaced.',
            'execution':'Existing OOF scores reused only as descriptive development diagnostic; no certified result without independent calibration.'},
        'RQ4':{'change':'Batched pointwise local-model logits, preference-first workload conditioning, deterministic JSON rendering and independent unchanged validator.',
            'comparators':['first safe option','deterministic preference rank','previous sequential pointwise model','new batched pointwise model'],
            'development':'Eight new explicit preference/load contexts, forward/reverse order; four controlled no-window/unsafe cases. Synthetic mechanism evidence only.',
            'limits':{'max_windows':12,'deadline_seconds':30,'retries':0,'temperature':0,'cold_load':'separately measured and before readiness'},
            'formal':'Original 20 source-verified schedule frame, FC>=.95 in18/20, zero critical unsupported facts, OVR=0, CRC>=.80, original usefulness>=4 and paired gain>=1 retained; 80 eligible ratings still required for C1/P1A. Deterministic-active comparison adds40 ratings if formally adopted.',
            'no_window':'Unconditioned primary cohort unchanged; synthetic no-window controls separate, cannot rescue original N/A.'},
        'statistics':{'seed':20260905,'bootstrap':10000,'unit':'source dependency group; synthetic context for model comparisons','interval':'paired percentile95%; no population inference from constructed cases','multiple_endpoints':'No optional stopping or threshold/model selection on new test outcomes'},
        'independent_release':{'status':'NOT_RELEASED','requirements':['documented source/access history and dependency exclusions','source-first verified Gold under authorised roles','no overlap with development/exposed source groups','freeze validation selection and code/data/provider hashes','actual release record before prediction'],
            'forbidden':'No inference on a new candidate test source in this development runner.'},
        'stop':'One bounded implementation per new mechanism. Preserve negative results; no repeated grid search or Gold spelling corrections.'})

def freeze():
    target=OUT/'execution_freeze.json';index=2
    while target.exists():
        target=OUT/f'execution_freeze_{index:02d}.json';index+=1
    save(target,{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'protocol':ref(OUT/'revised_protocol.json'),'code':[ref(p) for p in files()],
        'data':[ref(p) for p in sorted(BASE.glob('page_*.json'))]+[ref(DEV/'reference_projection.json')],
        'source_pdf':ref(ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf'),
        'scope':'Exposed development only. Not an independent formal release.'})
def check():
    x=read(sorted(OUT.glob('execution_freeze*.json'))[-1])
    for r in [x['protocol'],*x['code'],*x['data'],x['source_pdf']]:
        if sha(ROOT/r['path'])!=r['sha256']:raise ValueError('Frozen input changed: '+r['path'])

def extraction(matched=False):
    check()
    import importlib, types, pdfplumber
    from backend.baselines.template_v4 import TemplateBaseline
    from backend.research.native_source import native_tokens,native_body_tokens,native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry,project_event
    from backend.reconstruction.decoder import decode
    from backend.models.event import CanonicalTimetable
    from tools.development_improvement_v30 import evaluate
    package=types.ModuleType('baselines');package.__path__=[str(OUT.parent/'baseline_implementations')];sys.modules['baselines']=package
    b1=importlib.import_module('baselines.baseline_b1_v1')
    b2=TemplateBaseline(OUT.parent/'baseline_implementations',literal_header_pairs=True)
    policy=read(BASE/'d5_runtime_cached_v2.json')
    settings,configuration=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(DEV/'reference_projection.json');rows=[]
    mapping={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time',
        'location':'venue','session_type':'class_type','lecturer':'lecturer','section':'section',
        'recurrence':'recurrence','teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    suffix='_v3_matched' if matched else '_v2'
    with pdfplumber.open(ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf') as document:
        for path in sorted(BASE.glob('page_*.json')):
            frame=read(path);page=path.stem;directory=OLD/page
            source_readings=read(directory/'fused_readings.json')
            if matched:
                tokens=native_body_tokens(document.pages[int(page.split('_')[1])-1],read(directory/'robustness_tokens.json'),source_readings)
            else:tokens=native_tokens(document.pages[int(page.split('_')[1])-1],read(directory/'robustness_tokens.json'))
            readings=native_readings(source_readings,tokens)
            references=[r for r in projection['rows'] if r['scope']['page_id']==page]
            record={'page':page,'native_word_count':len(tokens['tokens']),'shared_evidence':tokens,
                    'scope':'MATCHED_HYBRID_DEVELOPMENT; identical OCR header/native body evidence' if matched else 'PRELIMINARY_NATIVE_BODY; P1 retains OCR axis, baseline uses native headers; not fully matched',
                    'results':{}}
            for name,method in [('B1_native',b1),('B2_v5_native',b2)]:
                start=time.monotonic();raw=method.predict(tokens)
                predictions=[{'id':r['prediction_id'],'scope':frame['scope'],'invalid':r['status']!='EVENT',
                    'fields':{k:r['fields'][v]['value'] for k,v in mapping.items() if r['fields'][v]['state']=='PRESENT'}} for r in raw['records']]
                metrics=evaluate(predictions,references)
                record['results'][name]={'predictions':predictions,'metrics':metrics,'seconds':time.monotonic()-start}
                rows.append({'page':page,'method':name,**metrics['exact_event']})
            graph=bind_native_routes(stacked_graph(CanonicalTimetable.model_validate(frame['packet']),readings,settings,
                                                  body_confidence=False,source_field_segmentation=True))
            evidence={span.evidence_id:span for span in graph.evidence}
            for group in graph.groups:
                for node in group.domains['course_name']:
                    if node.state=='PRESENT':
                        assert node.confidence is None and all(evidence[e].route=='native_pdf' for e in node.evidence_ids)
            for name,mode in [('P1_native_body','constrained'),('B3_native_body','unconstrained')]:
                start=time.monotonic();decoded=decode(graph,settings,mode)
                packet=decoded.get('canonical_output');predictions=[]
                if packet:
                    predictions=[project_event(e,frame['scope'],projection['gold_fields'])
                                 for e in CanonicalTimetable.model_validate(packet['packet']).events]
                metrics=evaluate(predictions,references)
                record['results'][name]={'predictions':predictions,'metrics':metrics,'status':packet['status'] if packet else decoded.get('status','NO_CANONICAL_OUTPUT'),
                    'graph_digest':packet['candidate_graph_digest'] if packet else None,
                    'base_digest':packet['base_score_digest'] if packet else None,'seconds':time.monotonic()-start}
                rows.append({'page':page,'method':name,**metrics['exact_event']})
            pair=[record['results'][n] for n in ('P1_native_body','B3_native_body')]
            if pair[0]['graph_digest']!=pair[1]['graph_digest'] or pair[0]['base_digest']!=pair[1]['base_digest']:
                raise ValueError('UNMATCHED_NATIVE_GRAPH')
            save(PRIVATE/('native'+suffix)/f'{page}.json',record)
            print('native development',page,flush=True)
    save(OUT/f'native_page_results{suffix}.json',rows)

def extraction_matched():extraction(matched=True)

def axis():
    check()
    from backend.research.deferred_axis import compare_axis
    projection=read(DEV/'reference_projection.json');rows=[]
    for path in sorted(BASE.glob('page_*.json')):
        frame=read(path);page=path.stem;capture=read(OLD/page/'fused_readings.json')
        ranges=[tuple(r['raw'] for r in slot['readings']) for slot in capture['axis']['observations']]
        result=compare_axis(ranges,same_day_axis_confirmed=capture['axis']['status']=='RESOLVED_UNIQUE')
        old=frame['sealed_stacked_graph'];evidence={s['evidence_id']:s for s in old['evidence']}
        for region in capture['regions']:
            matches=[g for g in old['groups'] if any(evidence[eid].get('bbox') and
                max(abs(evidence[eid]['bbox'][k]-v) for k,v in zip(('x0','y0','x1','y1'),region['bbox']))<1
                for eid in g['evidence_ids'])]
            if len(matches)!=1:raise ValueError('AXIS_SOURCE_GROUP_ASSOCIATION')
            sid=frame['authority_by_group'][matches[0]['group_id']]['source_session_id']
            reference=next(r for r in projection['rows'] if r['scope']['page_id']==page and r['source_session_id']==sid)
            expected=[reference['fields']['start']['value'],reference['fields']['end']['value']]
            for method in ('independent','interval_only','joint'):
                intervals=result[method]['intervals'] if method=='joint' else result[method]
                first,last=region['slots'];predicted=[intervals[first-1][0],intervals[last-1][1]] if intervals and intervals[first-1] and intervals[last-1] else None
                rows.append({'page':page,'source_session_id':sid,'method':method,'predicted':predicted,'reference':expected,
                    'correct':predicted==expected,'invalid':predicted is None or predicted[0]>=predicted[1],
                    'source_supported_clock_domain':True})
        save(PRIVATE/'axis'/f'{page}.json',result)
    save(OUT/'axis_session_results.json',rows)

def risk():
    check()
    from backend.research.group_risk_control import select_group_threshold
    import csv
    previous=list(csv.DictReader((ADV/'reliability_oof_predictions.csv').open(encoding='utf-8-sig')))
    print('Existing OOF schema',list(previous[0]),flush=True)
    # Column meanings are explicitly bound below; no new labels or fitting.
    rows=[{'group':r['page'],'score':float(r['probability']),
           'correct':str(r['correct']).lower() in ('true','1')} for r in previous]
    result=select_group_threshold(rows,read(OUT/'revised_protocol.json')['RQ3']['parameters']['thresholds'])
    result['scope']='Exposed OOF development diagnostics, four transforms grouped; no independent calibration certificate.'
    result['input']=ref(ADV/'reliability_oof_predictions.csv')
    save(OUT/'risk_control_results.json',result)

def recommendations():
    check()
    from copy import deepcopy
    from backend.analysis.batched_ranking import BatchedRankingProvider
    from backend.analysis.research_ranking import ResearchRankingProvider,ranked_options,deterministic_choice,render
    from backend.analysis.grounded import validate_output
    model=Path(read(ADV/'model_binding.json')['path'])
    for record in read(ADV/'model_binding.json')['files']:
        if sha(model/record['name'])!=record['sha256']:raise ValueError('LOCAL_MODEL_CHANGED')
    provider=BatchedRankingProvider(model);start=time.monotonic();provider.load();cold=time.monotonic()-start
    sequential=ResearchRankingProvider(model);sequential.model=provider.model;sequential.tokenizer=provider.tokenizer
    cases=[]
    for i in range(8):
        preferred='09:00' if i%2==0 else '15:00'
        windows=[{'window_id':f'D{day}H{hour}','start':f'2026-12-0{day}T{hour:02d}:00:00+08:00',
                  'end':f'2026-12-0{day}T{hour+1:02d}:00:00+08:00'} for day in (1,2) for hour in (9,15)]
        # Half deliberately put every preferred option on a busier day, so
        # global-minimum workload AND preference is an inconsistent target.
        selected_day=1 if i<4 else 2
        preferences=[{'start':preferred,'end':'10:00' if preferred=='09:00' else '16:00','weekdays':[2 if selected_day==1 else 3]}]
        busy=[{'start':f'2026-12-0{day}T17:00:00+08:00','end':f'2026-12-0{day}T{20 if day==selected_day else 18}:00:00+08:00'} for day in (1,2)]
        payload={'scope':{'start':'2026-12-01','end':'2026-12-02','timezone':'Asia/Kuala_Lumpur'},
            'facts':[],'allowed_windows':windows[i%4:]+windows[:i%4],'busy_intervals':busy,'buffer_minutes':15,
            'availability_intervals':[{'start':f'2026-12-0{day}T08:00:00+08:00','end':f'2026-12-0{day}T21:00:00+08:00'} for day in (1,2)],'preferences':preferences}
        expected=f'D{selected_day}H{9 if preferred=="09:00" else 15}'
        for order in ('forward','reverse'):
            p=deepcopy(payload)
            if order=='reverse':p['allowed_windows'].reverse()
            record={'context':i,'order':order,'expected':expected,'payload':p,'results':{}}
            for name in ('first','deterministic','sequential_model','batched_model'):
                start=time.monotonic()
                try:
                    if name=='first':raw=render(p,p['allowed_windows'][0]['window_id'])
                    elif name=='deterministic':raw=render(p,deterministic_choice(ranked_options(p)))
                    elif name=='sequential_model':raw=sequential.complete_sync(p)
                    else:raw=provider.complete_sync(p)
                    validate_output(raw,p);selected=raw['recommendations'][0]['window_id']
                    result={'validated':True,'correct':selected==expected,'selected':selected,'output':raw}
                except Exception as error:
                    result={'validated':False,'correct':False,'error':type(error).__name__}
                result['seconds']=time.monotonic()-start;record['results'][name]=result
            cases.append(record);save(PRIVATE/'recommendations'/f'context_{i}_{order}.json',record)
            print('model stress',i,order,flush=True)
    controls=[]
    for name,kind in [('no_window_1','empty'),('no_window_2','empty'),('stale_window','stale'),('overlap','overlap')]:
        p=deepcopy(payload)
        if kind=='empty':
            p['allowed_windows']=[]
            if name=='no_window_1':p['availability_intervals']=[]
            else:p['busy_intervals']=deepcopy(p['availability_intervals'])
        elif kind=='stale':p['allowed_windows'][0]['end']='2027-12-01T10:00:00+08:00'
        else:p['busy_intervals']=[{k:p['allowed_windows'][0][k] for k in ('start','end')}]
        try:
            answer=provider.complete_sync(p);passed=kind=='empty' and answer['no_window']
        except (ValueError,RuntimeError):passed=kind!='empty'
        controls.append({'control':name,'passed':bool(passed)})
    save(OUT/'recommendation_results.json',{'scope':'Synthetic development stress, not human usefulness or formal R005',
        'cold_load_seconds':cold,'cases':[{k:v for k,v in c.items() if k!='payload'} for c in cases],'controls':controls})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['preserve','protocol','freeze','extraction','extraction_matched','axis','risk','recommendations'])
    globals()[parser.parse_args().stage]()
