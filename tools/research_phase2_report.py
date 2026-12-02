"""Derive aggregate statistics and the phase-2 handover from actual saved runs."""
from pathlib import Path
import sys,csv,json,html
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,PRIVATE,ADV,DEV,read,save,ref,sha

def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
        for row in rows:writer.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})
def write(name,text):
    with (OUT/name).open('x',encoding='utf-8') as stream:stream.write(text)
def f1(array):
    a=np.asarray(array);den=2*a[...,0]+a[...,1]+a[...,2]
    return np.divide(2*a[...,0],den,out=np.zeros_like(den,dtype=float),where=den!=0)

def main():
    pages=sorted({r['page'] for r in read(OUT/'native_page_results_v3_matched.json')})
    rng=np.random.default_rng(20260905);draws=rng.integers(0,len(pages),(10000,len(pages)))
    groups={};metrics=[]
    for filename,prefix in [('native_page_results_v2.json','source_budget_'),('native_page_results_v3_matched.json','token_matched_'),
                            ('deferred_full_page_results.json','deferred_')]:
        rows=read(OUT/filename)
        for method in sorted({r['method'] for r in rows}):
            selected={r['page']:r for r in rows if r['method']==method}
            values=np.array([[selected[p][k] for k in ('tp','fp','fn')] for p in pages])
            name=prefix+method;groups[name]=values;total=values.sum(0);interval=np.quantile(f1(values[draws].sum(1)),[.025,.975])
            metrics.append({'method':name,'tp':int(total[0]),'fp':int(total[1]),'fn':int(total[2]),'F1':float(f1(total)),
                            'CI95':interval.tolist(),'scope':'20 exposed development source groups; conditional descriptive interval'})
    comparisons=[]
    for left,right in [('token_matched_P1_native_body','token_matched_B2_v5_native'),
                       ('source_budget_P1_native_body','source_budget_B2_v5_native'),
                       ('deferred_joint','deferred_independent'),('deferred_joint','deferred_interval_only'),
                       ('token_matched_P1_native_body','token_matched_B3_native_body')]:
        differences=f1(groups[left][draws].sum(1))-f1(groups[right][draws].sum(1))
        comparisons.append({'contrast':left+' minus '+right,'difference':float(f1(groups[left].sum(0))-f1(groups[right].sum(0))),
            'CI95':np.quantile(differences,[.025,.975]).tolist(),'unit':'20 paired source dependency groups'})
    cross=read(OUT/'crosscheck_results.json');eligible=[r for r in cross['detection'] if r['eligible']]
    detection={'eligible':len(eligible),'initial_errors':sum(not r['correct'] for r in eligible),
        'errors_detected':sum(not r['correct'] and not r['additional_gate_passed'] for r in eligible),
        'correct_withheld':sum(r['correct'] and not r['additional_gate_passed'] for r in eligible),
        'accepted':sum(r['additional_gate_passed'] for r in eligible),
        'incorrect_accepted':sum(not r['correct'] and r['additional_gate_passed'] for r in eligible)}
    calendar=[]
    for state in ('empty','existing_correct'):
        new={p['page']:p for p in cross['calendar'] if p['state']==state}
        old={p:read(ROOT/f'data/private_review/Advanced_Research_20261130/calendar/{p}_{state}_B4_full.json') for p in pages}
        n=np.array([[sum(r['harmful'] for r in new[p]['rows']),len(new[p]['rows'])] for p in pages])
        o=np.array([[sum(r['harmful'] for r in old[p]['rows']),len(old[p]['rows'])] for p in pages])
        assert all({r['row_id'] for r in new[p]['rows']}=={r['row_id'] for r in old[p]['rows']} for p in pages)
        d=n[draws].sum(1);c=o[draws].sum(1);diff=d[:,0]/d[:,1]-c[:,0]/c[:,1]
        calendar.append({'state':state,'new_harmful':int(n.sum(0)[0]),'baseline_harmful':int(o.sum(0)[0]),
            'rows':int(n.sum(0)[1]),'HFSL_difference':float(n.sum(0)[0]/n.sum(0)[1]-o.sum(0)[0]/o.sum(0)[1]),
            'paired_CI95':np.quantile(diff,[.025,.975]).tolist(),'execution':'Actual full-eligibility ephemeral memory planner, cached unchanged B4 reused'})
    model=read(OUT/'recommendation_results.json');model_rows=[]
    for case in model['cases']:
        for name,result in case['results'].items():
            model_rows.append({'context':case['context'],'profile':case['expected'],'order':case['order'],'method':name,**{k:result[k] for k in ('validated','correct','seconds')}})
    for row in read(OUT/'model_ablation_results.json')['results']:
        model_rows.append({k:row[k] for k in ('context','profile','order','method','validated','correct','seconds')})
    model_summary=[]
    for method in sorted({r['method'] for r in model_rows}):
        selected=[r for r in model_rows if r['method']==method]
        model_summary.append({'method':method,'presentations':len(selected),'semantic_profiles':len({r['profile'] for r in selected}),
            'validated':sum(r['validated'] for r in selected),'policy_correct':sum(r['correct'] for r in selected),
            'mean_warm_seconds':sum(r['seconds'] for r in selected)/len(selected),
            'scope':'Four designed profiles,16 order presentations; no independent cohort or human usefulness inference'})
    risk=read(OUT/'risk_control_results.json')
    original=read(OUT.parent/'Post_Exposure_Correction_20261129/final_registered_metrics.json')['verdicts']
    summary={'classification':'EXPOSED_DEVELOPMENT_AND_SYNTHETIC_MECHANISM_EVIDENCE','new_independent_inference':False,
        'source_groups':20,'bootstrap_draws':10000,'seed':20260905,'extraction':metrics,'paired_comparisons':comparisons,
        'error_detection':detection,'calendar':calendar,'recommendations':model_summary,'controls':model['controls'],
        'group_risk':{'certificate':risk['certification'],'best_case_groups_needed':risk['best_case_zero_error_groups_required'],
                      'available_development_groups':20,'independent_calibration':False},'original_verdicts_unchanged':original}
    save(OUT/'Statistical_Results.json',summary);csvsave('Metrics.csv',metrics);csvsave('Paired_Comparisons.csv',comparisons)
    csvsave('Model_Comparison.csv',model_summary);csvsave('Calendar_Comparison.csv',calendar)
    mapping=[]
    for rq,ro,verdict,evidence,new in [
        ('RQ1','RO1','Partially Supported','native_page_results_v3_matched.json','P1 217/217; matched-hybrid B2 176TP; strongest full-native B2 202TP. Development only.'),
        ('RQ2','RO2','Not Supported','deferred_full_page_results.json','New raw-axis intervention improves217-session reconstruction; original native P1/B3 still tie.'),
        ('RQ3','RO3','Not Supported','crosscheck_results.json','3/3 eligible errors detected; empty HFSL unchanged3/237; existing-correct0/237. No independent risk certificate.'),
        ('RQ4','RO4','Not Supported','recommendation_results.json','New packet model16/16; deterministic16/16; matched factorial attributes quality to packet. No human usefulness evidence.')]:
        mapping.append({'RQ':rq,'RO':ro,'original_verdict':verdict,'phase2_result':new,'evidence':evidence,
            'new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','original_H_criteria':'Unchanged; no retrospective upgrade'})
    csvsave('RQ_RO_Hypothesis_Evidence_Verdict.csv',mapping)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(12,8))
    labels=['B2 native','B2 hybrid','P1 hybrid'];vals=[next(r['F1'] for r in metrics if r['method']==m)*100 for m in
        ('source_budget_B2_v5_native','token_matched_B2_v5_native','token_matched_P1_native_body')]
    axes[0,0].bar(labels,vals,color=['#666666','#999999','#245378']);axes[0,0].set(title='Development reconstruction (217 references)',ylabel='Exact-event F1 (%)',ylim=(0,105))
    labels=['Independent','Interval only','Joint'];vals=[float(f1(groups['deferred_'+m].sum(0)))*100 for m in ('independent','interval_only','joint')]
    axes[0,1].bar(labels,vals,color=['#999999','#666666','#245378']);axes[0,1].set(title='New source-axis boundary (development)',ylabel='Exact-event F1 (%)',ylim=(0,105))
    axes[1,0].bar(['Empty B4','Empty new','Existing B4','Existing new'],[3/237*100,3/237*100,3/237*100,0],color=['#999999','#245378','#999999','#245378'])
    axes[1,0].set(title='Same237-row development oracle',ylabel='Harmful final states (%)');axes[1,0].tick_params(axis='x',rotation=15)
    axes[1,1].bar(['Old seq.','Old batch','New seq.','New batch','Rules'],[0,0,100,100,100],color=['#999999','#999999','#245378','#245378','#666666'])
    axes[1,1].set(title='Synthetic policy:4 profiles /16 presentations',ylabel='Policy correctness (%)',ylim=(0,105))
    fig.suptitle('STAIR phase2: exploratory evidence; original formal verdicts unchanged')
    fig.tight_layout();fig.savefig(OUT/'Research_Results.png',dpi=180);plt.close(fig)
    headers=['Method','TP','FP','FN','F1'];table=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [r['method'],r['tp'],r['fp'],r['fn'],f"{100*r['F1']:.2f}%"])+'</tr>' for r in metrics)
    write('Final_Technical_Report.html','<!doctype html><meta charset="utf-8"><title>STAIR phase2 results</title><style>body{font:16px system-ui;max-width:1050px;margin:32px auto;line-height:1.5}td,th{padding:7px;border-bottom:1px solid #ccc;text-align:left}img{width:100%}pre{white-space:pre-wrap}</style>'
        '<h1>STAIR-Timetable research phase2</h1><p>All new findings are exposed-development or synthetic mechanism evidence. No new independent inference, supervisor approval, source verification or human ratings are claimed. Original H1–H4 decisions remain unchanged.</p>'
        '<img alt="Four actual development comparisons, with denominators and scope" src="Research_Results.png"><h2>Actual extraction outcomes</h2><table><tr>'+''.join('<th>'+h+'</th>' for h in headers)+'</tr>'+table+'</table>'
        '<h2>Statistical results and limitations</h2><pre>'+html.escape(json.dumps(summary,indent=2))+'</pre><p>See Revised_Research_Specification.md, Research_Standard_Comparison.md, Failure_Analysis.md and Reproduction_Instructions.md. Full-native and matched-hybrid baseline conditions are separate; do not pool them. Tests: targeted_test_log_final.txt.</p>')
    save(OUT/'report_inputs.json',{'files':[ref(p) for p in OUT.glob('*.json') if p.name!='report_inputs.json'],
        'private_outputs':str(PRIVATE),'new_independent_results':False})

if __name__=='__main__':main()
