"""Registered exact scoring and dependency-group statistics, no model tuning."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.research.integrity import file_sha256
from backend.reconstruction.models import Graph
from backend.reconstruction.decoder import _options,Budget
from backend.reconstruction.adapter import canonical_event
from backend.research.spring2026_execution import grid_entry,project_event

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def csv_save(p,rows):
    with p.open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def rates(c):
    tp,fp,fn=map(int,c);return {'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,
        'recall':tp/(tp+fn) if tp+fn else None,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}

def main():
    h=ROOT/'outputs/Chapter56_Experiment_Handover';out=h/'Formal_Test_Results_v1';out.mkdir(exist_ok=True)
    run=ROOT/'data/private_review/Spring2026_Formal_v1/captures';plan=read(run/'capture_plan.json')
    if any(not (run/f'page_{r["page"]:03d}/comparators.json').exists() for r in plan['pages']):raise ValueError('Full 65-page run is not complete')
    closed=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2'
    corpus=read(closed/'pre01_corpus_bundle.json');pages={p['page_id']:p for p in corpus['pages'] if p['partition']=='test'}
    gold=read(closed/'test_gold_manifest.json');exclusions=read(closed/'exclusions.json')
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    matcher_path=ROOT/'data/private_review/Spring2026_PRE02_Binding/strict_matcher.py'
    assert file_sha256(matcher_path)=='f0f021c4531fdadfcdcbc8952764a8d6df4f7b454d59eb58040ca0ca908964af'
    spec=importlib.util.spec_from_file_location('frozen_matcher',matcher_path);matcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(matcher)
    methods=('B1','B2','P1','B3');preds={m:[] for m in methods};refs=[];counts=[];ignored=[];raw=[];violations=[];matched={m:set() for m in methods};page_data={};viable=set()
    settings,_=grid_entry((0,0,10000,1000,500,500,10000),read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json'))
    for entry in plan['pages']:
        page=f'page_{entry["page"]:03d}';d=read(run/page/'comparators.json');reference=[];page_data[page]=d
        for event in gold['events']:
            if event['page_id']!=page:continue
            revision=event['label']['revision'];c=revision['content'];obs={o['field_name']:o['state'] for o in revision['observations']};fields={}
            for key,field in projection['gold_fields'].items():
                value=(c.get('course_code') or c.get('course_name')) if field=='course_identity' else c.get(field)
                state='PRESENT' if field=='course_identity' else obs[field]
                if state=='NOT_APPLICABLE':state='SOURCE_ABSENT'
                fields[key]={'state':state,'value':value}
            reference.append({'id':event['reference_event_id'],'scope':d['scope'],'fields':fields})
        refs.extend(reference)
        graph=Graph.model_validate(d['paired_decoder_raw']['P1']['canonical_output']['graph']);option_predictions=[]
        for group in graph.groups:
            budget=Budget(settings,time.monotonic,time.monotonic())
            for selection,record,findings,tie in _options(group,graph,settings,budget):
                if selection is not None:
                    event=canonical_event(group,selection,graph,'unconstrained',findings)
                    option_predictions.append(project_event(event,d['scope'],projection['gold_fields']))
        viability=matcher.evaluate(option_predictions,reference,projection['mandatory'],projection['conditional'])
        viable.update(r for p,r in viability['exact_pairs'])
        for method in methods:
            kept=[]
            for p in d['predictions'][method]:
                box=d['body_boxes'][method].get(p['id']);ignored_regions=[]
                for exclusion in exclusions:
                    if exclusion['page_id']!=page or not box:continue
                    b=[exclusion['evidence'][0]['bbox'][k]*200/72 for k in ('x0','y0','x1','y1')]
                    if all(box[j]>=b[j] for j in (0,1)) and all(box[j]<=b[j] for j in (2,3)):ignored_regions.append(exclusion['record_id'])
                if ignored_regions:ignored.append({'page':page,'method':method,'prediction_id':p['id'],'excluded_regions':ignored_regions})
                else:kept.append(p)
            metrics=matcher.evaluate(kept,reference,projection['mandatory'],projection['conditional'])
            preds[method].extend(kept);matched[method].update(r for p,r in metrics['exact_pairs'])
            counts.append({'method':method,'page':page,'group':pages[page]['dependency_group'],**metrics['exact_event'],
                'raw_predictions':len(d['predictions'][method]),'ignored_predictions':len(d['predictions'][method])-len(kept),
                'invalid_predictions':len(metrics['invalid_prediction_ids'])})
            raw.append({'method':method,'page':page,'metrics':metrics,'predictions':kept})
            if method in ('P1','B3'):
                canonical=d['paired_decoder_raw'][method]['canonical_output']
                lineage=d['paired_decoder_raw'][method]['execution_metadata']['candidate_groups']
                valid_ids={p['id'] for p in kept}
                for rule in ('S01','S02','T01','R01','C01'):
                    findings=[f for f in canonical['findings'] if f['rule_id']==rule]
                    failing={g for f in findings if f['passed'] is False for g in f['group_ids']}
                    affected=sum(lineage[pid] in failing for pid in valid_ids)
                    violations.append({'page':page,'method':method,'rule':rule,'applicable_findings':sum(f['passed'] is not None for f in findings),
                        'failed_findings':sum(f['passed'] is False for f in findings),'unknown_findings':sum(f['passed'] is None for f in findings),
                        'affected_predicted_events':affected,'predicted_events':len(valid_ids)})
    total={m:matcher.evaluate(preds[m],refs,projection['mandatory'],projection['conditional']) for m in methods}
    group_ids=sorted({p['dependency_group'] for p in pages.values()});gcounts={m:np.array([[sum(r[k] for r in counts if r['method']==m and r['group']==g) for k in ('tp','fp','fn')] for g in group_ids]) for m in methods}
    indices=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(group_ids),size=(10000,len(group_ids)))
    np.savez_compressed(out/'paired_group_bootstrap_indices.npz',indices=indices,group_ids=group_ids)
    boot={};undefined={}
    for m in methods:
        c=gcounts[m][indices].sum(axis=1);t,f,n=c.T;den=2*t+f+n
        boot[m]={'f1':np.divide(2*t,den,out=np.full(10000,np.nan),where=den!=0),
            'recall':np.divide(t,t+n,out=np.full(10000,np.nan),where=t+n!=0)}
        undefined[m]={k:int(np.isnan(v).sum()) for k,v in boot[m].items()}
    paired={}
    for m in ('B1','B2','B3'):
        diff=boot['P1']['f1']-boot[m]['f1'];paired['P1-'+m]={'observed_f1_difference':total['P1']['exact_event']['f1']-total[m]['exact_event']['f1'],
            'two_sided_95_percentile_interval':np.nanquantile(diff,[.025,.975],method='linear').tolist(),
            'undefined_difference_draws':int(np.isnan(diff).sum())}
    recall_diff=boot['P1']['recall']-boot['B3']['recall']
    paired['P1-B3']['recall_one_sided_95_lower_bound']=float(np.nanquantile(recall_diff,.05,method='linear'))
    h1={'gain_margin':.01,'status':'SUPPORTED' if all(paired['P1-'+m]['observed_f1_difference']>=.01 and paired['P1-'+m]['two_sided_95_percentile_interval'][0]>0 for m in ('B1','B2')) else 'NOT_SUPPORTED',
        'negative_control_component':'UNAVAILABLE_APPROVED_D4','comparisons':{m:paired['P1-'+m] for m in ('B1','B2')}}
    # Same presampled twenty source-complete schedules; before selective routing.
    cohort=read(h/'PRE01_Final_Closure/complete_schedule_manifest_v1.json');ffpr=[]
    def minute(v):hh,mm=map(int,v.split(':'));return hh*60+mm
    def overlaps(a,b,c,d):return max(a,c)<min(b,d)
    for schedule in cohort['schedules']:
        source_pages=set(schedule['source_page_ids'])
        reference=[e['label']['revision']['content'] for e in gold['events'] if e['page_id'] in source_pages]
        for method in ('P1','B3'):
            predictions=[p for p in preds[method] if p['scope']['page_id'] in source_pages]
            for day in range(1,6):
                for start in range(480,1021,15):
                    end=start+60
                    busy=[p['fields'] for p in predictions if p['fields'].get('weekday')==day and p['fields'].get('start') and p['fields'].get('end')]
                    free=not any(overlaps(start,end,minute(p['start'])-15,minute(p['end'])+15) for p in busy)
                    false=free and any(e['day_of_week']==day and overlaps(start,end,minute(e['start_time'])-15,minute(e['end_time'])+15) for e in reference)
                    ffpr.append({'schedule_id':schedule['schedule_id'],'method':method,'weekday':day,'start_minute':start,'end_minute':end,'predicted_free':free,'false_free':false})
    ffpr_summary={m:{'false_free':sum(r['false_free'] for r in ffpr if r['method']==m),'predicted_free':sum(r['predicted_free'] for r in ffpr if r['method']==m)} for m in ('P1','B3')}
    for x in ffpr_summary.values():x['ffpr']=x['false_free']/x['predicted_free'] if x['predicted_free'] else None
    # Unique event-level CVR; do not sum events repeatedly across rules.
    cvr={};parity=[];lost=[]
    for method in ('P1','B3'):
        failed=set()
        for page,d in page_data.items():
            output=d['paired_decoder_raw'][method];canonical=output['canonical_output'];lineage=output['execution_metadata']['candidate_groups']
            groups={g for f in canonical['findings'] if f['severity']=='HARD' and f['passed'] is False for g in f['group_ids']}
            failed.update(p['id'] for p in preds[method] if p['scope']['page_id']==page and lineage[p['id']] in groups)
        cvr[method]={'violating_events':len(failed),'predicted_events':len(preds[method]),'cvr':len(failed)/len(preds[method]) if preds[method] else None}
    lost_ids=matched['B3']-matched['P1']
    for rid in sorted(lost_ids):lost.append({'reference_id':rid,'trace':'Strict exact B3 match missing from constrained P1; same graph and base-score parity verified.','counted_as_gross_loss':True})
    covered_groups={pages[page]['dependency_group'] for page,d in page_data.items() if all(d['paired_decoder_raw'][m]['canonical_output']['status']=='COMPLETE_FINITE_SEARCH' for m in ('P1','B3'))}
    for page,d in page_data.items():parity.append({'page':page,'group':pages[page]['dependency_group'],'graph_and_base_score_parity':d['parity']})
    p1=total['P1']['exact_event'];b3=total['B3']['exact_event'];coverage=len(covered_groups)/len(group_ids)
    conditions={'strict_CVR_improvement':cvr['P1']['cvr'] is not None and cvr['B3']['cvr'] is not None and cvr['P1']['cvr']<cvr['B3']['cvr'],
        'recall_lower_bound':paired['P1-B3']['recall_one_sided_95_lower_bound']>=-.02,'group_coverage':coverage>=.95,
        'precision_loss_guard':b3['precision']-p1['precision']<=.02,'f1_loss_guard':b3['f1']-p1['f1']<=.02,
        'gross_constraint_loss_guard':bool(viable) and len(lost_ids)/len(viable)<=.02,
        'FFPR_guard':ffpr_summary['P1']['ffpr'] is not None and ffpr_summary['B3']['ffpr'] is not None and ffpr_summary['P1']['ffpr']<=ffpr_summary['B3']['ffpr']}
    h2={'status':'SUPPORTED' if all(conditions.values()) else 'NOT_SUPPORTED','conditions':conditions,
        'CVR':cvr,'group_coverage':coverage,'gross_constraint_losses':len(lost_ids),'viable_reference_events':len(viable),
        'FFPR':ffpr_summary,'calendar_scope':'Approved D3 controlled week; not actual institutional effective dates.',
        'parity_verified':all(d['parity'] for d in page_data.values())}
    raw_path=ROOT/'data/private_review/Spring2026_Formal_v1/test_scoring_raw.jsonl'
    with raw_path.open('x',encoding='utf-8') as f:
        for row in raw:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    save(out/'exact_event_metrics.json',{m:t['exact_event'] for m,t in total.items()});save(out/'paired_intervals.json',{'paired':paired,'undefined_draws':undefined,'resamples':10000,'groups':len(group_ids),'seed':20260905,'method':'PCG64, whole dependency groups, type-7 percentile','index_file_sha256':file_sha256(out/'paired_group_bootstrap_indices.npz')})
    save(out/'h1_gate.json',h1);save(out/'h2_gate.json',h2);save(out/'exclusion_dispositions.json',ignored)
    save(out/'lost_reference_trace.json',lost);save(out/'parity.json',parity)
    save(out/'viable_reference_trace.json',{'basis':'At least one exact source-matching complete retained option after shared S01/S02, before constrained joint selection. No Gold values supplied to candidate generation.',
        'viable_reference_ids':sorted(viable),'gross_loss_ids':sorted(lost_ids)})
    csv_save(out/'page_counts.csv',counts);csv_save(out/'per_rule_violations.csv',violations);csv_save(out/'ffpr_intervals.csv',ffpr)
    fields=[{'method':m,'field':field,**metrics} for m,t in total.items() for field,metrics in t['field_metrics'].items()];csv_save(out/'field_counts.csv',fields)
    save(out/'execution_summary.json',{'scope':'Formal released Spring 2026 65-page test, 64 dependency groups; approved D1/D2/D3/D4/D5/D6/D7 amendments',
        'pages':len(pages),'source_regions':721,'excluded_source_regions':5,'reference_events':len(refs),'metrics':{m:t['exact_event'] for m,t in total.items()},
        'H1':h1['status'],'H2':h2['status'],'source_verification':'D2 HS/KQ authorised team, not blind external review',
        'negative_controls':'UNAVAILABLE_APPROVED_D4','raw_private':str(raw_path.relative_to(ROOT)),'raw_sha256':file_sha256(raw_path)})
    print(json.dumps({'metrics':{m:t['exact_event'] for m,t in total.items()},'H1':h1['status'],'H2':h2['status']},ensure_ascii=True),flush=True)

if __name__=='__main__':main()
