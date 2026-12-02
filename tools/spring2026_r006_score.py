"""Score the sealed A1/A2 outputs with the same frozen R001 evaluator."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_formal_score import read,save,csv_save

def main():
    h=ROOT/'outputs/Chapter56_Experiment_Handover';out=h/'R006_Supporting_v1';run=ROOT/'data/private_review/Spring2026_Formal_v1/captures'
    plan=read(run/'capture_plan.json');gold=read(ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/test_gold_manifest.json')['events']
    exclusions=read(ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/exclusions.json')
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    spec=importlib.util.spec_from_file_location('frozen_matcher',ROOT/'data/private_review/Spring2026_PRE02_Binding/strict_matcher.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    counts=[];raw=[]
    for entry in plan['pages']:
        page=f'page_{entry["page"]:03d}';d=read(run/page/'r006_ablation.json');frame=read(run/page/'sealed_frame.json');decoded=read(run/page/'decoded.json');refs=[]
        for e in gold:
            if e['page_id']!=page:continue
            rev=e['label']['revision'];c=rev['content'];states={o['field_name']:o['state'] for o in rev['observations']};fields={}
            for key,f in projection['gold_fields'].items():
                value=(c.get('course_code') or c.get('course_name')) if f=='course_identity' else c.get(f)
                state='PRESENT' if f=='course_identity' else states[f]
                fields[key]={'value':value,'state':'SOURCE_ABSENT' if state=='NOT_APPLICABLE' else state}
            refs.append({'id':e['reference_event_id'],'scope':frame['scope'],'fields':fields})
        for method in ('A1','A2'):
            preds=[];ignored=0
            for i,p in enumerate(d['predictions'][method]):
                box=decoded['body_boxes_by_group'].get(frame['sealed_stacked_graph']['groups'][i]['group_id']) if method=='A2' else None
                skip=False
                for exclusion in exclusions:
                    if exclusion['page_id']!=page or not box:continue
                    b=[exclusion['evidence'][0]['bbox'][k]*200/72 for k in ('x0','y0','x1','y1')]
                    if all(box[j]>=b[j] for j in (0,1)) and all(box[j]<=b[j] for j in (2,3)):skip=True
                if skip:ignored+=1
                else:preds.append(p)
            metrics=m.evaluate(preds,refs,projection['mandatory'],projection['conditional'])
            counts.append({'page':page,'method':method,**metrics['exact_event'],'ignored_predictions':ignored})
            raw.append({'page':page,'method':method,'metrics':metrics})
    csv_save(out/'ablation_page_counts.csv',counts)
    with (ROOT/'data/private_review/Spring2026_Formal_v1/r006_metrics.jsonl').open('x',encoding='utf-8') as f:
        for row in raw:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    with (h/'Formal_Test_Results_v1/page_counts.csv').open(encoding='utf-8') as f:p1=list(csv.DictReader(f))
    groups={x['page']:x['group'] for x in p1};index=np.load(h/'Formal_Test_Results_v1/paired_group_bootstrap_indices.npz');ids=index['group_ids'].tolist();idx=index['indices'];result={}
    for method in ('P1','A1','A2'):
        rows=[x for x in p1 if x['method']=='P1'] if method=='P1' else [x for x in counts if x['method']==method]
        c=np.array([[sum(int(x[k]) for x in rows if groups[x['page']]==g) for k in ('tp','fp','fn')] for g in ids]);tp,fp,fn=map(int,c.sum(0));v=c[idx].sum(1);den=2*v[:,0]+v[:,1]+v[:,2];bt=2*v[:,0]/den
        result[method]={'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn),
            'f1':2*tp/(2*tp+fp+fn),'group_bootstrap_f1_95_interval':np.quantile(bt,[.025,.975],method='linear').tolist()}
        if method=='P1':p1bt=bt
        else:result[method]['P1_minus_ablation_95_interval']=np.quantile(p1bt-bt,[.025,.975],method='linear').tolist()
    save(out/'ablation_results.json',{'scope':'Formal R000-released supporting source-family ablations on same 65 test pages, 64 groups; five symmetric source exclusions',
        'metrics':result,'paired_resamples':10000,'bootstrap_index_reused_from_R001':True,'P1_configuration_reselected':False,
        'degradation':'Historical supplementary evidence reused separately; no new degradation experiment.',
        'interpretation_limits':'A1 removes layout association and header assignment, retaining only OCR literal lines. A2 removes joint selection. Neither result establishes multi-family generalisation.'})
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
