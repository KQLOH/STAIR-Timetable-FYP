"""Bounded advanced research epoch. No protected test inference or old overwrites."""
import argparse,csv,json,re,sys,time
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.development_improvement_v30 import H,OLD,BASE,DEV,CLOSED,read,ref,evaluate
from backend.reconstruction.models import digest
OUT=ROOT/'outputs/Advanced_Research_Development_20261130'
PRIVATE=ROOT/'data/private_review/Advanced_Research_20261130'
PREVIOUS=ROOT/'data/private_review/Development_Improvement_20261130'
PREVOUT=H/'Development_Improvement_20261130'

def save(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False)

def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader()
        for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()})

def source_dir(variant,page):return (OLD if variant in ('clean','jpeg') else PREVIOUS)/variant/page

def protocol():
    save(OUT/'advanced_protocol.json',{'kind':'EXPLORATORY_DEVELOPMENT_ONLY','original_criteria_unchanged':True,
        'data':'Existing20 development source pages x clean/blur/JPEG/half paired raster conditions. No unexposed performance claim.',
        'R001':'Independent B2_v4 fixes repeated separator recognition; first source-complete clock axis at150/185/210/230. Native shared tokens for every method.',
        'R002':'Same literal alternatives, source graph and base scoring for P1/B3; fixed .5 extraction/.5 completeness; original selected weights retained as control. No calendar ambiguity override.',
        'R003':{'features':'Source OCR quantiles, missing support, literal cross-engine agreement, venue evidence and measured width; no source/session/answer IDs.',
            'model':'Ridge logistic,penalty1,40Newton iterations;5fold source dependency group cross-fit,seed20260905; all transforms of a source stay in same fold.',
            'thresholds':'Training-only .05/.20 probability quantiles for target95%/80% coverage; primary95%; no held-out threshold selection.',
            'limits':'Development OOF diagnostic, not independent validation or risk guarantee. Missing reconstructed events remain denominator failures.',
            'calendar':'Frozen217-session/20-background common ledger, source oracle; empty and existing-correct initial states. Mandatory gates and calendar adapter retained. MC control samples eligible intents to match action volume.'},
        'R005':'Synthetic explicit preference/context cases; first-window, deterministic preference rank, original local choice, order-balanced local choice and hybrid. Preserve C1; no human utility claim.',
        'R006':'Bounded low-source-only header acquisition on all20 half-size pages; no native paired high raster. Compare source-only vs prior paired condition; component diagnostics and unsupported grids preserved.',
        'R004':'Extend source-dated cell observations only where literal source evidence supports them; no semester/recurrence/instructor guessing; real institutional and speech evidence remain unavailable.',
        'stop':'One predeclared implementation per mechanism; retain stable default if regression; no repeated parameter search.'})

def baselines(literal_only=False):
    from backend.baselines.template_v4 import TemplateBaseline
    methods={'B2_v4':TemplateBaseline(H/'baseline_implementations'),
        'B2_v4_no_faint':TemplateBaseline(H/'baseline_implementations',faint_rules=False)}
    if literal_only:methods={'B2_v5':TemplateBaseline(H/'baseline_implementations',literal_header_pairs=True)}
    projection=read(DEV/'reference_projection.json');rows=[]
    mapping={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time','location':'venue','session_type':'class_type',
        'lecturer':'lecturer','section':'section','recurrence':'recurrence','teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    for variant in ('clean','blur','jpeg','half'):
        for framepath in sorted(BASE.glob('page_*.json')):
            page=framepath.stem;frame=read(framepath);directory=source_dir(variant,page)
            tokens=read(directory/('robustness_tokens.json' if variant in ('clean','jpeg') else 'improved_shared_tokens.json'))
            references=[r for r in projection['rows'] if r['scope']['page_id']==page]
            for name,method in methods.items():
                dest=PRIVATE/'baseline'/variant/f'{page}_{name}.json'
                if dest.exists():record=read(dest)
                else:
                    start=time.monotonic();raw=method.predict(tokens);elapsed=time.monotonic()-start
                    predictions=[{'id':r['prediction_id'],'scope':frame['scope'],'invalid':r['status']!='EVENT',
                        'fields':{k:r['fields'][v]['value'] for k,v in mapping.items() if r['fields'][v]['state']=='PRESENT'}} for r in raw['records']]
                    record={'page':page,'variant':variant,'method':name,'seconds':elapsed,'predictions':predictions,
                        'metrics':evaluate(predictions,references),'source_trials':raw['source_only_attempts'],'issues':raw['issues'],'shared_tokens':ref(directory/('robustness_tokens.json' if variant in ('clean','jpeg') else 'improved_shared_tokens.json'))}
                    save(dest,record)
                rows.append({'page':page,'variant':variant,'method':name,'seconds':record['seconds'],**record['metrics']['exact_event']})
            print('baseline',variant,page,flush=True)
    save(OUT/('baseline_literal_page_results.json' if literal_only else 'baseline_page_results.json'),rows)
    csvsave('baseline_literal_page_results.csv' if literal_only else 'baseline_page_results.csv',rows)

def baseline_literal():baselines(literal_only=True)

def feature_rows():
    from difflib import SequenceMatcher
    projection=read(DEV/'reference_projection.json');rows=[];issues=[]
    groups={p['page_id']:p['dependency_group'] for p in read(CLOSED/'pre01_corpus_bundle.json')['pages'] if p['partition']=='development'}
    room=re.compile(r'(?:[A-Z0-9]+-\d+(?:-?[A-Z])?|[A-Z]+\d+-Lab|(?:[\w-]+ )*Lab(?:-[\w]+)?(?: \([A-Z]+-\d+\))?)')
    clean=lambda x:re.sub(r'\W','',x or '').casefold()
    for variant in ('clean','blur','jpeg','half'):
        for p in sorted((PREVIOUS/'scored'/variant).glob('*.json')):
            case=read(p);page=case['page'];directory=source_dir(variant,page)
            references=[r for r in projection['rows'] if r['scope']['page_id']==page]
            metrics=evaluate(case['predictions']['P1'],references);correct={x[0] for x in metrics['exact_pairs']}
            if not case['predictions']['P1']:continue
            fused=read(directory/'fused_readings.json');windows={r['id']:r for r in read(directory/'windows_raw.json')['images']}
            for prediction in case['predictions']['P1']:
                fields=prediction['fields'];candidates=[]
                for i,r in enumerate(fused['regions']):
                    if (r['day'],r['start'],r['end'])==(fields.get('weekday'),fields.get('start'),fields.get('end')):candidates.append((i,r))
                if len(candidates)>1:
                    exact=[(i,r) for i,r in candidates if clean(fields.get('course_identity')) in clean(r['raw'])]
                    if len(exact)==1:candidates=exact
                if not candidates:raise ValueError('FEATURE_SOURCE_ASSOCIATION_MISSING')
                vectors=[]
                for i,r in candidates:
                    words=r.get('ocr_words',[]);conf=[w['confidence'] for w in words if w.get('confidence') is not None]
                    native=windows[f'R{i:03d}'];native_text=' '.join(w['text'] for line in native['lines'] for w in line['words'])
                    title=fields.get('course_identity','');venue=fields.get('location','')
                    q=np.quantile(conf,[0,.2,.5,1]).tolist() if conf else [0]*4
                    box=r['bbox'];width=read(directory/'raw_capture.json')['sidecar']['pages'][0]['width']
                    vectors.append([*q,len(conf)/max(1,len(words)),SequenceMatcher(None,clean(title),clean(native_text)).ratio(),
                        float(bool(venue) and clean(venue) in clean(native_text)),len(title)/100,len(venue or '')/30,
                        float(bool(venue) and bool(room.fullmatch(venue))),width/2200,(box[3]-box[1])/max(1,len(words))])
                if len(candidates)>1:issues.append({'page':page,'variant':variant,'prediction_id':prediction['id'],'matching_source_regions':len(candidates)})
                vector=np.min(vectors,axis=0).tolist()
                rows.append({'page':page,'variant':variant,'source_group':groups[page],'id':prediction['id'],'correct':prediction['id'] in correct,'features':vector})
    return rows,issues

def reliability():
    from backend.research.group_reliability import RidgeReliability
    rows,issues=feature_rows();x=np.array([r['features'] for r in rows]);y=np.array([r['correct'] for r in rows],float)
    groups=sorted({r['source_group'] for r in rows});order=np.random.Generator(np.random.PCG64(20260905)).permutation(len(groups))
    folds={groups[int(i)]:n%5 for n,i in enumerate(order)};oof=np.zeros(len(rows));keep95=np.zeros(len(rows),bool);keep80=keep95.copy();models=[]
    for fold in range(5):
        test=np.array([folds[r['source_group']]==fold for r in rows]);train=~test
        model=RidgeReliability().fit(x[train],y[train]);p=model.predict(x[train]);q95=float(np.quantile(p,.05));q80=float(np.quantile(p,.20))
        oof[test]=model.predict(x[test]);keep95[test]=oof[test]>=q95;keep80[test]=oof[test]>=q80
        models.append({'fold':fold,'training_groups':[g for g in groups if folds[g]!=fold],'excluded_groups':[g for g in groups if folds[g]==fold],
            'threshold95':q95,'threshold80':q80,'model':model.record()})
    for i,r in enumerate(rows):r.update(probability=float(oof[i]),fold=folds[r['source_group']],accept95=bool(keep95[i]),accept80=bool(keep80[i]))
    positive=oof[y==1];negative=oof[y==0];auc=float(((positive[:,None]>negative).mean()+.5*(positive[:,None]==negative).mean()))
    bins=[]
    for a,b in zip(np.linspace(0,1,11)[:-1],np.linspace(0,1,11)[1:]):
        chosen=(oof>=a)&(oof<=b if b==1 else oof<b)
        if chosen.any():bins.append({'n':int(chosen.sum()),'confidence':float(oof[chosen].mean()),'accuracy':float(y[chosen].mean())})
    summary={'kind':'5_FOLD_DEVELOPMENT_SOURCE_GROUP_CROSSFIT','source_reference_denominator':868,'predictions':len(rows),'errors':int((1-y).sum()),'source_groups':len(groups),
        'OOF_AUROC_correctness':auc,'Brier':float(((oof-y)**2).mean()),'ECE10':sum(r['n']*abs(r['confidence']-r['accuracy']) for r in bins)/len(rows),
        'coverage95':float(keep95.sum()/868),'accepted95':int(keep95.sum()),'incorrect95':int(((y==0)&keep95).sum()),
        'risk95':float((1-y[keep95]).mean()) if keep95.any() else None,'coverage80':float(keep80.sum()/868),
        'risk80':float((1-y[keep80]).mean()) if keep80.any() else None,'association_uncertainties':issues,
        'feature_order':['min_native','p20_native','median_native','max_native','known_fraction','native_literal_similarity','native_venue_contains',
            'title_length','venue_length','venue_syntax','source_width','cell_height_per_word'],
        'scope':'Exploratory development group cross-fit; not untouched validation, certified calibration, human checking or calendar authority.'}
    save(PRIVATE/'reliability_oof_rows.json',rows);save(OUT/'reliability_models.json',models);save(OUT/'reliability_summary.json',summary)
    csvsave('reliability_oof_predictions.csv',[{k:v for k,v in r.items() if k!='features'} for r in rows]);print(summary,flush=True)

def fresh_frame(page):
    """Source geometry carries approved absence/identity, never present answers."""
    destination=PRIVATE/'frames'/(page+'.json')
    if destination.exists():return read(destination)
    from tools.development_improvement_v30 import policy
    from tools.development_evidence_policy_v30 import box_for,ROOM
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import Graph
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry
    settings,_=grid_entry((0,0,10000,1000,500,500,10000),policy());old=read(BASE/(page+'.json'));directory=OLD/'clean'/page
    packet=CanonicalTimetable.model_validate(read(directory/'raw_capture.json')['packet']);fused=read(directory/'fused_readings.json')
    fused['day_crops']={int(k):v for k,v in fused['day_crops'].items()}
    graph=stacked_graph(packet,fused,settings,body_confidence=True,source_field_segmentation=True)
    original=Graph.model_validate(old['sealed_stacked_graph']);mapping={};spans=list(graph.evidence);observed=[]
    windows={r['id']:r for r in read(directory/'windows_raw.json')['images']}
    for group in graph.groups:
        box=box_for(group,graph);matches=[g for g in original.groups if max(abs(a-b) for a,b in zip(box,box_for(g,original)))<1]
        if len(matches)!=1:raise ValueError('NONUNIQUE_SOURCE_ASSOCIATION')
        authority=old['authority_by_group'][matches[0].group_id];mapping[group.group_id]=authority
        for eid in authority['identity_evidence_ids']:
            span=next(e for e in original.evidence if e.evidence_id==eid)
            if eid not in {e.evidence_id for e in spans}:spans.append(span.model_copy(update={'source_document_id':packet.source.source_document_id}))
        index=next(i for i,r in enumerate(fused['regions']) if max(abs(a-b) for a,b in zip(box,r['bbox']))<1)
        lines=[' '.join(w['text'] for w in line['words']).strip() for line in windows[f'R{index:03d}']['lines']]
        if not lines:continue
        venue=lines[-1] if len(lines)>1 and ROOM.fullmatch(lines[-1]) else None
        title=' '.join(lines[:-1] if venue else lines);prefix=re.match(r'^(Lab|Online|Hybrid)-',title,re.I)
        if prefix:title=title[prefix.end():]
        for field,value in [('course_name',title),('location',venue)]:
            if not value or field in authority.get('applicability',{}) or any(n.state=='PRESENT' and n.value==value for n in group.domains[field]):continue
            observed.append({'group_id':group.group_id,'field':field,'raw':'\n'.join(lines),'value':value,
                'engine':'Windows-native-retained-reading','confidence':None,'bbox':dict(zip(('x0','y0','x1','y1'),box))|{'coordinate_space':'PIXELS'}})
    graph=graph.model_copy(update={'evidence':tuple(spans)})
    frame={**old,'packet':packet.model_dump(mode='json'),'sealed_stacked_graph':graph.model_dump(mode='json'),'authority_by_group':mapping,'source_observations':observed}
    save(destination,frame);return frame

def constraints():
    from tools.development_improvement_v30 import policy
    from backend.models.event import CanonicalTimetable
    from backend.research.spring2026_execution import grid_entry,graph_for_frame,project_event
    from backend.reconstruction.decoder import decode
    projection=read(DEV/'reference_projection.json');rows=[]
    for pagepath in sorted(BASE.glob('page_*.json')):
        page=pagepath.stem;frame=fresh_frame(page);frame['observed_alternatives']=frame['source_observations']
        references=[r for r in projection['rows'] if r['scope']['page_id']==page]
        for variant,axes in [('completeness_only',(0,0,10000,1000,500,500,10000)),('evidence_weighted',(5000,0,5000,1000,500,500,10000))]:
            settings,configuration=grid_entry(axes,policy());graph=graph_for_frame(frame,settings);pair={}
            for mode in ('constrained','unconstrained'):
                start=time.monotonic();decoded=decode(graph,settings,mode);elapsed=time.monotonic()-start;output=decoded['canonical_output']
                predictions=[project_event(e,frame['scope'],projection['gold_fields']) for e in CanonicalTimetable.model_validate(output['packet']).events] if output else []
                metrics=evaluate(predictions,references)
                record={'page':page,'variant':variant,'mode':mode,'seconds':elapsed,'metrics':metrics,'predictions':predictions,
                    'status':output['status'] if output else decoded['status'],'configuration':configuration.model_dump(mode='json'),
                    'graph_digest':output['candidate_graph_digest'] if output else None,'base_score_digest':output['base_score_digest'] if output else None,
                    'hard_failures':sum(f['severity']=='HARD' and f['passed'] is False for f in output['findings']) if output else None,
                    'constraint_policy_unchanged':True,'calendar_routing_not_bypassed':True}
                save(PRIVATE/'constraints'/f'{page}_{variant}_{mode}.json',record);pair[mode]=record
                rows.append({'page':page,'variant':variant,'mode':mode,'seconds':elapsed,'hard_failures':record['hard_failures'],**metrics['exact_event']})
            if pair['constrained']['graph_digest']!=pair['unconstrained']['graph_digest'] or pair['constrained']['base_score_digest']!=pair['unconstrained']['base_score_digest']:raise ValueError('UNMATCHED_CONSTRAINT_COMPARISON')
        print('constraints',page,flush=True)
    save(OUT/'constraint_page_results.json',rows);csvsave('constraint_page_results.csv',rows)

def calendar():
    from tools.development_improvement_v30 import policy
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.calendar.models import Entry,CalendarPayload
    from uuid import uuid5,NAMESPACE_URL
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy());projection=read(DEV/'reference_projection.json')
    oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path']);source=read(ROOT/oracle['source_cases']['path'])
    casepages={p['page_id']:p['cases'] for p in source['pages']};oof={(r['page'],r['id']):r for r in read(PRIVATE/'reliability_oof_rows.json') if r['variant']=='clean'}
    rows=[];lookup={};source_by_intent={};eligibility=[]
    for path in sorted(BASE.glob('page_*.json')):
        page=path.stem;frame=fresh_frame(page);decoded=decode_page(frame,settings,config,projection['gold_fields'])
        lookup[page]=decoded
        source_by_intent.update({(page,e.candidate_id):e.identity.stable_key for e in decoded['events']})
        references=[r for r in projection['rows'] if r['scope']['page_id']==page];metrics=evaluate(decoded['predictions'],references);correct={a for a,b in metrics['exact_pairs']}
        if {r['id'] for r in decoded['predictions']}!={r['id'] for r in read(PREVIOUS/'scored/clean'/(page+'.json'))['predictions']['P1']}:raise ValueError('FRESH_SOURCE_LINEAGE_CHANGED')
        targets=[r for r in oracle['rows'] if r['page_id']==page];keys={r['stable_key'] for r in targets if r['stable_key']};initial=[]
        metadata=decoded['bundle'].packet.source
        for c in casepages[page]:
            if c['target']!='EVENT':continue
            payload=CalendarPayload.model_validate({**c['expected_payload'],'candidate_id':'controlled:'+c['row_id'],
                'revision_id':uuid5(NAMESPACE_URL,'advanced-controlled:'+c['row_id']),'revision_digest':digest(['advanced-control',c['row_id']]),
                'source_document_id':metadata.source_document_id,'source_content_sha256':metadata.content_sha256,'mapping_evidence':()})
            initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':c['stable_key']}),payload=payload))
        def evaluate_state(entries,target):return {e.entry_id:payload_digest(e.payload) for e in entries if
            (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in keys)}
        assert all(evaluate_state(initial,t)==t['expected_entries'] for t in targets)
        for state,entries in [('empty',()),('existing_correct',tuple(initial))]:
            for name in ('B4_full','OOF95','OOF80','NO_ACTION'):
                routing=[]
                for r in decoded['routing']:
                    eligible=r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5
                    keep=eligible and name!='NO_ACTION' and (name=='B4_full' or oof[page,r['ledger_id']]['accept95' if name=='OOF95' else 'accept80'])
                    routing.append({**r,'gate_passed':keep})
                    if state=='empty':eligibility.append({'page':page,'id':r['ledger_id'],'method':name,'eligible':eligible,'accepted':keep,'correct':r['ledger_id'] in correct})
                destination=PRIVATE/'calendar'/f'{page}_{state}_{name}.json'
                if destination.exists():rows.append(read(destination));continue
                final,operations=calendar_page({**decoded,'routing':routing},entries,.5)
                evaluated=[{'row_id':t['row_id'],'harmful':evaluate_state(final.values(),t)!=t['expected_entries']} for t in targets]
                record={'page':page,'state':state,'method':name,'operations':operations,'rows':evaluated,'accepted_intents':sum(r['gate_passed'] for r in routing),
                    'execution':'FULL_ELIGIBILITY_AND_PLANNER_EPHEMERAL_MEMORY','external_writes':0,'new_owner_approval_claimed':False}
                save(PRIVATE/'calendar'/f'{page}_{state}_{name}.json',record);rows.append(record)
    # MC uses the same mandatory-eligible215 intents, matches actual accepted volume,
    # and evaluates counterfactual per-key states from real full/none adapter runs.
    summary={}
    for state in ('empty','existing_correct'):
        bymethod={name:[r for r in rows if r['state']==state and r['method']==name] for name in ('B4_full','OOF95','OOF80','NO_ACTION')}
        for name,rs in bymethod.items():
            allrows=[x for r in rs for x in r['rows']];actions=Counter()
            for r in rs:actions.update(r['operations'])
            summary[state+':'+name]={'harmful':sum(r['harmful'] for r in allrows),'common_rows':len(allrows),'HFSL':sum(r['harmful'] for r in allrows)/len(allrows),'operations':dict(actions)}
        full={r['row_id']:r['harmful'] for p in bymethod['B4_full'] for r in p['rows']};none={r['row_id']:r['harmful'] for p in bymethod['NO_ACTION'] for r in p['rows']}
        # With unique source stable keys and disjoint planning scopes, each final
        # state is a source-row CREATE/KEEP/UPDATE decision. No deletions allowed.
        assert not any('DELETE' in r['operations'] for r in rows)
        elig=[]
        for e in eligibility:
            if e['method']!='B4_full' or not e['eligible']:continue
            stable=source_by_intent[e['page'],e['id']];rowid=next(t['row_id'] for t in oracle['rows'] if t['stable_key']==stable)
            if rowid not in full:raise ValueError('MC_SOURCE_ROW_ASSOCIATION')
            elig.append((rowid,full[rowid],none[rowid]))
        if len(set(x[0] for x in elig))!=len(elig):raise ValueError('MC_DUPLICATE_SOURCE_KEYS')
        for method in ('OOF95','OOF80'):
            k=sum(e['accepted'] for e in eligibility if e['method']==method)
            rng=np.random.Generator(np.random.PCG64(20260907));draw=[];base=sum(none.values())
            for _ in range(1000):
                chosen=rng.permutation(len(elig))[:k];draw.append(base+sum(int(elig[i][1])-int(elig[i][2]) for i in chosen))
            summary[state+':'+method+':MC']={'draws':1000,'seed':20260907,'matched_eligible_intents':k,'eligible_population':len(elig),
                'mean_harmful':float(np.mean(draw)),'harmful_2_5_97_5_percentiles':np.quantile(draw,[.025,.975]).tolist(),
                'scope':'Eligibility-constrained, action-volume matched diagnostic; source oracle common denominator237; not a replacement formal B4-MC experiment.'}
    save(OUT/'calendar_reliability_results.json',{'results':summary,'selection':'Development source-group OOF, no test tuning','persistent_approval_path':'Existing verified persistent adapter tests reused; this branch executes in ephemeral memory only.'})
    save(PRIVATE/'calendar_intent_ledger.json',eligibility);print(summary,flush=True)

def recommendations():
    from copy import deepcopy
    from backend.analysis.research_ranking import ResearchRankingProvider,ranked_options,deterministic_choice,render
    from backend.analysis.local_choice import LocalChoiceProvider
    from backend.analysis.grounded import validate_output
    modelpath='C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b'
    provider=ResearchRankingProvider(modelpath);start=time.monotonic();provider.load();cold=time.monotonic()-start
    original=LocalChoiceProvider(modelpath);original.model=provider.model;original.tokenizer=provider.tokenizer
    registry={'type':'CONTROLLED_SYNTHETIC_DEVELOPMENT_RANKING','contexts':8,'orders_per_context':2,'windows':4,
        'metric':'Explicit preference containment, then lower source-day workload, then chronological tie; automated task-policy correctness, not human usefulness.',
        'comparison':'C1 remains untouched. New first-window and preference-ranking comparators are separately labelled.',
        'methods':['D_first','D_preference','local_letter_choice','local_pointwise','hybrid_prefilter'],
        'inference':'Existing Qwen0.5B only, offline CPUfloat32threads2; no suitable second model already installed. No download.',
        'cold_load_seconds':cold,'human_ratings':0,'independent_real_world_claim':False}
    save(OUT/'recommendation_task_registry.json',registry);rows=[];cases=[]
    for i in range(8):
        preferred=[8,10,14,16][i%4];other=14 if preferred!=14 else 8
        windows=[{'window_id':f'W{day}{kind}','start':f'2026-12-0{day}T{hour:02d}:00:00+08:00','end':f'2026-12-0{day}T{hour+1:02d}:00:00+08:00'}
            for day in (1,2) for kind,hour in (('P',preferred),('O',other))]
        busy=[{'start':f'2026-12-0{day}T18:00:00+08:00','end':f'2026-12-0{day}T{20 if ((day==1)==(i<4)) else 19}:00:00+08:00'} for day in (1,2)]
        payload={'scope':{'start':'2026-12-01','end':'2026-12-02','timezone':'Asia/Kuala_Lumpur'},'facts':[],
            'allowed_windows':windows[i%4:]+windows[:i%4],'busy_intervals':busy,'buffer_minutes':15,
            'availability_intervals':[{'start':f'2026-12-0{day}T08:00:00+08:00','end':f'2026-12-0{day}T21:00:00+08:00'} for day in (1,2)],
            'preferences':[{'start':f'{preferred:02d}:00','end':f'{preferred+1:02d}:00'}]}
        expected='W2P' if i<4 else 'W1P'
        if deterministic_choice(ranked_options(payload))!=expected:raise ValueError('SYNTHETIC_POLICY_REFERENCE_INCONSISTENT')
        for order in ('forward','reverse'):
            p=deepcopy(payload)
            if order=='reverse':p['allowed_windows'].reverse()
            outputs={};errors={};times={}
            for method in ('D_first','D_preference'):
                begin=time.perf_counter()
                selected=p['allowed_windows'][0]['window_id'] if method=='D_first' else deterministic_choice(ranked_options(p))
                outputs[method]=render(p,selected);times[method]=time.perf_counter()-begin
            start=time.monotonic()
            try:outputs['local_letter_choice']=original.complete_sync(p)
            except (ValueError,TimeoutError,RuntimeError) as e:errors['local_letter_choice']=type(e).__name__
            times['local_letter_choice']=time.monotonic()-start
            try:
                result=provider.complete_ranked(p);outputs.update(local_pointwise=result['pointwise'],hybrid_prefilter=result['hybrid'])
                times.update(local_pointwise=result['seconds'],hybrid_prefilter=result['seconds'])
            except (ValueError,TimeoutError,RuntimeError) as e:
                result=None;errors.update(local_pointwise=type(e).__name__,hybrid_prefilter=type(e).__name__)
            record={'context':i,'order':order,'payload':p,'expected_policy_id':expected,'outputs':outputs,'errors':errors,'timings':times,'pointwise_trace':result}
            save(PRIVATE/'recommendations'/f'context_{i}_{order}.json',record);cases.append(record)
            options={w['window_id']:w for w in ranked_options(p)}
            for method in registry['methods']:
                answer=outputs.get(method);valid=False;selected=None
                if answer is not None:
                    validate_output(answer,p);valid=True;selected=answer['recommendations'][0]['window_id']
                rows.append({'context':i,'order':order,'method':method,'validated':valid,'selected':selected,'policy_correct':selected==expected,
                    'preference_satisfied':bool(selected and options[selected]['preferred']),'seconds':times.get(method),'error':errors.get(method)})
            print('recommendation',i,order,errors,flush=True)
    controls=[]
    for name,available,busy in [('no_availability',[],[]),('fully_busy',[{'start':'2026-12-01T09:00:00+08:00','end':'2026-12-01T10:00:00+08:00'}],
        [{'start':'2026-12-01T09:00:00+08:00','end':'2026-12-01T10:00:00+08:00'}])]:
        p={**payload,'allowed_windows':[],'availability_intervals':available,'busy_intervals':busy}
        answer=provider.complete_ranked(p);controls.append({'case':name,'correct_abstention':all(answer[k]['no_window'] for k in ('pointwise','hybrid','deterministic'))})
    save(OUT/'recommendation_results.json',{'rows':rows,'no_window_controls':controls,'registry':ref(OUT/'recommendation_task_registry.json'),
        'not_human_usefulness':True,'C1_original_unchanged':True});csvsave('recommendation_results.csv',rows)

def robustness():
    from PIL import Image
    from backend.layout.ruled_models import RuledEvidence
    from backend.models.event import CanonicalTimetable
    from backend.research.stacked_grid_ocr import read_groups,stacked_graph,BODY_POLICY
    from backend.research.spring2026_execution import grid_entry,project_event
    from backend.research.spring2026_controlled_occurrence import contextualize_graph
    from backend.reconstruction.decoder import decode
    from tools.development_improvement_v30 import policy
    projection=read(DEV/'reference_projection.json');settings,configuration=grid_entry((0,0,10000,1000,500,500,10000),policy());rows=[]
    for path in sorted(BASE.glob('page_*.json')):
        page=path.stem;frame=read(path);directory=PREVIOUS/'half'/page
        # Deliberately never open source_400dpi or paired crop/glyph readings.
        image=Image.open(directory/'source_200dpi.png').convert('RGB');raw=read(directory/'raw_capture.json')
        packet=CanonicalTimetable.model_validate(raw['packet']);sidecar=RuledEvidence.model_validate(raw['sidecar']).pages[0]
        references=[r for r in projection['rows'] if r['scope']['page_id']==page]
        for method,preprocessor in [('source_only_greyscale',None),('source_only_sauvola','sauvola25-k02')]:
            dest=PRIVATE/'source_only'/f'{page}_{method}.json'
            if dest.exists():record=read(dest)
            else:
                start=time.monotonic();readings=None;predictions=[];error=None;status=None
                try:
                    readings=read_groups(image,sidecar,body_image=None,body_policy={**BODY_POLICY,'adaptive_binarization':preprocessor},robust=True)
                    status=readings['status']
                    if status=='COMPLETED':
                        readings['day_crops']={int(k):v for k,v in readings['day_crops'].items()}
                        graph=stacked_graph(packet,readings,settings,body_confidence=True,source_field_segmentation=True)
                        graph=contextualize_graph(graph,frame['controlled_occurrence']);decoded=decode(graph,settings,'constrained');output=decoded['canonical_output']
                        status=output['status'] if output else decoded['status']
                        if output:predictions=[project_event(e,frame['scope'],projection['gold_fields']) for e in CanonicalTimetable.model_validate(output['packet']).events]
                except (ValueError,RuntimeError) as exc:error=type(exc).__name__+':'+str(exc);status='REJECTED_SOURCE'
                record={'page':page,'method':method,'status':status,'error':error,'seconds':time.monotonic()-start,'predictions':predictions,
                    'readings':readings,'metrics':evaluate(predictions,references),'input':ref(directory/'source_200dpi.png'),
                    'paired_higher_resolution_opened':False,'reference_answers_used_for_inference':False}
                save(dest,record)
            rows.append({'page':page,'method':method,'status':record['status'],'seconds':record['seconds'],'error':record['error'],**record['metrics']['exact_event']})
            print('source-only',page,method,record['status'],flush=True)
    save(OUT/'source_only_robustness_results.json',rows);csvsave('source_only_robustness_results.csv',rows)

def practical():
    from fastapi.testclient import TestClient
    from backend.main import app
    from tools.ch56_r004_pdf_case import compare,week_reference
    from backend.analysis.grounded import validate_output
    original=read(PREVOUT/'model_exploratory_results.json');validated=[]
    requests={r['masked_id']:r['provider_payload'] for r in read(ROOT/'data/private_review/Spring2026_Formal_v1/r005/frozen_requests.json')}
    for r in original['cases']:
        if r['validated']:validate_output(r['output'],requests[r['masked_id']]);validated.append(r['masked_id'])
    start=time.monotonic()
    with TestClient(app) as client:
        response=client.post('/api/extract?pipeline=evidence&layout_profile=source-dated-week-details-v2',
            content=Path('C:/Users/Asus/Documents/FYP/tarc.pdf').read_bytes(),headers={'content-type':'application/pdf','x-filename':'tarc.pdf'})
        if response.status_code!=200:raise ValueError('TARC_DETAILS_API_FAILED:'+str(response.status_code))
        body=response.json();bundle={'packet':body['data'],'reconstruction_status':'NOT_PROVIDED','context':{}}
        diagnostic=client.post('/api/calendar/v1/eligibility',json=bundle)
        if diagnostic.status_code!=200:raise ValueError('CALENDAR_DIAGNOSTIC_FAILED:'+str(diagnostic.status_code))
    packet=body['data'];events=packet['events'];calendar=diagnostic.json()
    counts={field:sum(e['revision']['content'][field] is not None for e in events) for field in ('course_code','course_name','location','lecturer','session_type','date','start_time','end_time','source_timezone','recurrence')}
    unknown=[{'candidate_id':e['candidate_id'],'field':o['field_name'],'state':o['state']} for e in events for o in e['revision']['observations'] if o['state']=='UNRESOLVED']
    result={'source':'Supplied TARC PDF; exposed supplementary case, not institutional retrieval','HTTP':response.status_code,'Cache_Control':response.headers.get('cache-control'),
        'events':len(events),'source_observed_fields':counts,'temporal_comparison':compare(events,week_reference()),'unresolved':unknown,
        'sandbox_write_permitted':sum(e['sandbox_write_permitted'] for e in calendar['events']),'seconds':time.monotonic()-start,
        'independent_field_gold_not_claimed':True,'privacy':'Names, source text and portal URL are retained privately; summary contains counts only.',
        'cached_original_valid_model_outputs_revalidated':len(validated),'formal_model_regeneration':False}
    if result['sandbox_write_permitted']:raise ValueError('UNVERIFIED_SOURCE_WRITE_REGRESSION')
    save(PRIVATE/'tarc_details_api.json',{'extraction':body,'eligibility':calendar});save(OUT/'practical_results.json',result);print(result,flush=True)

def verify_calendar_reuse():
    """Check MC counterfactual reuse against actual planner subset executions."""
    from tools.development_improvement_v30 import policy
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    from backend.calendar.models import Entry,CalendarPayload
    from uuid import uuid5,NAMESPACE_URL
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy());projection=read(DEV/'reference_projection.json')
    oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path']);cases=read(ROOT/oracle['source_cases']['path'])
    contexts={};eligible=[r for r in read(PRIVATE/'calendar_intent_ledger.json') if r['method']=='B4_full' and r['eligible']]
    k=sum(r['accepted'] for r in read(PRIVATE/'calendar_intent_ledger.json') if r['method']=='OOF80')
    rng=np.random.Generator(np.random.PCG64(20260907));masks=[{(eligible[int(i)]['page'],eligible[int(i)]['id']) for i in rng.permutation(len(eligible))[:k]} for _ in range(3)]
    actual={};expected={}
    for state in ('empty','existing_correct'):
        actual[state]=[0]*3;expected[state]=[0]*3
        for p in cases['pages']:
            page=p['page_id'];frame=fresh_frame(page);decoded=decode_page(frame,settings,config,projection['gold_fields']);initial=[]
            for c in p['cases']:
                if c['target']!='EVENT':continue
                payload=CalendarPayload.model_validate({**c['expected_payload'],'candidate_id':'controlled:'+c['row_id'],
                    'revision_id':uuid5(NAMESPACE_URL,'advanced-controlled:'+c['row_id']),'revision_digest':digest(['advanced-control',c['row_id']]),
                    'source_document_id':decoded['bundle'].packet.source.source_document_id,'source_content_sha256':decoded['bundle'].packet.source.content_sha256,'mapping_evidence':()})
                initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':c['stable_key']}),payload=payload))
            start=() if state=='empty' else tuple(initial);targets=[t for t in oracle['rows'] if t['page_id']==page];keys={t['stable_key'] for t in targets if t['stable_key']}
            full={r['row_id']:r['harmful'] for r in read(PRIVATE/'calendar'/f'{page}_{state}_B4_full.json')['rows']}
            none={r['row_id']:r['harmful'] for r in read(PRIVATE/'calendar'/f'{page}_{state}_NO_ACTION.json')['rows']}
            rowid={e.candidate_id:next(t['row_id'] for t in targets if t['stable_key']==e.identity.stable_key) for e in decoded['events']}
            for n,mask in enumerate(masks):
                selected={cid for pid,cid in mask if pid==page};routing=[{**r,'gate_passed':r['ledger_id'] in selected} for r in decoded['routing']]
                final,ops=calendar_page({**decoded,'routing':routing},start,.5)
                assert not any(action not in {'CREATE','UPDATE','NO_OP','BLOCKED'} for action in ops)
                observed=[{e.entry_id:payload_digest(e.payload) for e in final.values() if
                    (e.payload.stable_key==t['stable_key'] if t['stable_key'] else e.payload.stable_key not in keys)} for t in targets]
                actual[state][n]+=sum(value!=t['expected_entries'] for value,t in zip(observed,targets))
                chosen_rows={rowid[cid] for cid in selected}
                expected[state][n]+=sum(full[rid] if rid in chosen_rows else none[rid] for rid in full)
    if actual!=expected:raise ValueError('MC_REUSE_DOES_NOT_MATCH_ADAPTER')
    save(OUT/'calendar_reuse_verification.json',{'actual_full_planner_harmful':actual,'counterfactual_cached_harmful':expected,'matched':True,
        'actual_subset_planner_runs':120,'random_masks':3,'initial_states':2,'common_rows':237,'purpose':'Verify mathematical reuse for1000 MC controls; no new source inference or approval claim.'})

def weighted_routing():
    """Check that better selection is not mistaken for resolved source ambiguity."""
    from tools.development_improvement_v30 import policy
    from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
    settings,config=grid_entry((5000,0,5000,1000,500,500,10000),policy());projection=read(DEV/'reference_projection.json')
    oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path']);rows=[]
    for p in sorted(BASE.glob('page_*.json')):
        page=p.stem;frame=fresh_frame(page);frame['observed_alternatives']=frame['source_observations']
        decoded=decode_page(frame,settings,config,projection['gold_fields']);references=[r for r in projection['rows'] if r['scope']['page_id']==page]
        metrics=evaluate(decoded['predictions'],references);correct={a for a,b in metrics['exact_pairs']}
        accepted=[r for r in decoded['routing'] if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5]
        final,actions=calendar_page(decoded,(),.5);targets=[r for r in oracle['rows'] if r['page_id']==page];keys={r['stable_key'] for r in targets if r['stable_key']}
        evaluated=[]
        for target in targets:
            actual={e.entry_id:payload_digest(e.payload) for e in final.values() if
                (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in keys)}
            evaluated.append({'row_id':target['row_id'],'harmful':actual!=target['expected_entries']})
        record={'page':page,'accepted':len(accepted),'incorrect_accepts':sum(r['ledger_id'] not in correct for r in accepted),
            'rows':evaluated,'actions':actions,'metrics':metrics,'routing':decoded['routing'],'no_mandatory_gate_override':True}
        save(PRIVATE/'weighted_routing'/(page+'.json'),record);rows.append(record)
    save(OUT/'weighted_routing_results.json',{'accepted':sum(r['accepted'] for r in rows),'incorrect_accepts':sum(r['incorrect_accepts'] for r in rows),
        'harmful_final_states':sum(x['harmful'] for r in rows for x in r['rows']),'common_rows':sum(len(r['rows']) for r in rows),
        'classification':'DEVELOPMENT_NEW_RANKING_WITH_ORIGINAL_SOURCE_AMBIGUITY_GUARDS','original_formal_configuration_unchanged':True})

def domain_diagnostics():
    from tools.development_improvement_v30 import policy
    from backend.research.spring2026_execution import grid_entry,graph_for_frame
    settings,_=grid_entry((5000,0,5000,1000,500,500,10000),policy());counts=Counter();observed=Counter();total=0
    for p in sorted(BASE.glob('page_*.json')):
        frame=fresh_frame(p.stem);frame['observed_alternatives']=frame['source_observations'];graph=graph_for_frame(frame,settings)
        for group in graph.groups:
            total+=1
            for field in ('start_time','end_time','day_of_week','course_name','location'):
                counts[field]+=len({str(n.value) for n in group.domains[field] if n.state=='PRESENT'})>1
        observed.update(r['field'] for r in frame['source_observations'])
    save(OUT/'candidate_domain_diagnostics.json',{'source_groups':total,'groups_with_multiple_present_values':dict(counts),'new_literal_observations':dict(observed),
        'construction_constraints':'Both decoders inherit source clock-axis same-day contiguity/uniqueness, source day association and shared S01 core pruning. This isolates additional decoder constraints, not all temporal reasoning.'})

def operational():
    """One actual local-model/API execution on an attested synthetic fixture."""
    from test_grounded_analysis import request
    from backend.main import app
    from backend.analysis.grounded import GroundedAnalyser
    from backend.analysis.research_ranking import ResearchRankingProvider
    from fastapi.testclient import TestClient
    provider=ResearchRankingProvider('C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b');start=time.monotonic();provider.load();cold=time.monotonic()-start
    q,authority,_=request();app.state.m7_completeness_authority=authority;app.state.m7_grounded_service=GroundedAnalyser(provider);start=time.monotonic()
    with TestClient(app) as client:response=client.post('/api/analysis/v1/grounded',json={'analysis':q.model_dump(mode='json'),'allow_provider':True})
    body=response.json();summary={'source':'Synthetic attested development fixture; actual local model and real API/analysis/validator path',
        'HTTP':response.status_code,'status':body.get('grounded',{}).get('status'),'external_calls':body.get('grounded',{}).get('external_calls'),
        'provider_calls':body.get('grounded',{}).get('provider_calls'),'recommendations':len(body.get('recommendations',[])),
        'claims':len(body.get('grounded',{}).get('output',{}).get('claims',[])),'cold_load_seconds':cold,'warm_API_seconds':time.monotonic()-start,
        'model_trace':provider.last_trace,'real_institutional_source':False,'human_approval_claimed':False,'calendar_writes':0}
    save(PRIVATE/'operational_api_response.json',body);save(OUT/'operational_local_model_results.json',summary)
    if response.status_code!=200 or summary['status']!='VALIDATED' or summary['external_calls']!=0 or summary['provider_calls']!=1:raise ValueError('LOCAL_OPERATIONAL_PIPELINE_NOT_VALIDATED')

def b4_parity():
    from tools.development_improvement_v30 import policy
    from backend.research.spring2026_execution import grid_entry,decode_page
    from backend.calendar.eligibility import assess
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy());projection=read(DEV/'reference_projection.json')
    ledger=read(PRIVATE/'calendar_intent_ledger.json');checked=[]
    for path in sorted(BASE.glob('page_*.json')):
        page=path.stem;decoded=decode_page(fresh_frame(page),settings,config,projection['gold_fields'])
        actual={e.candidate_id:assess(decoded['bundle'],e,test_authorized=True).sandbox_write_permitted for e in decoded['events']}
        original={r['id']:r['eligible'] for r in ledger if r['page']==page and r['method']=='B4_full'}
        if actual!=original:raise ValueError('B4_ELIGIBILITY_POPULATION_NOT_MATCHED')
        checked.append({'page':page,'intents':len(actual),'mandatory_eligible':sum(actual.values()),'same_as_control_population':True})
    save(OUT/'b4_eligibility_parity.json',{'checked':checked,'source_intents':sum(r['intents'] for r in checked),
        'mandatory_eligible':sum(r['mandatory_eligible'] for r in checked),'parity':True,
        'meaning':'The215intent full/MC population equals actual mandatory calendar eligibility; all217source/20background rows remain in the outcome denominator.'})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['protocol','baselines','baseline_literal','reliability','constraints','calendar','verify_calendar_reuse','weighted_routing','domain_diagnostics','recommendations','robustness','practical','operational','b4_parity']);args=parser.parse_args();globals()[args.stage]()
