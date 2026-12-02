"""Analyse actual agreed historical replay; no predictions or parameter tuning."""
from pathlib import Path
import sys,json,csv
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINAL,read,save,ref,sha


def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader()
        writer.writerows({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)


def run():
    import numpy as np
    from backend.research.safety_attribution import matched_headroom
    data=[read(p) for p in sorted((PRIVATE/'historical_pages_v2').glob('*.json'))];assert len(data)==29
    selection=read(OUT/'Historical_Threshold_Selection_v2.json');tau=selection['selected_tau'];assert tau is not None
    groups={p['page_id']:p['dependency_group'] for p in read(ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/pre01_corpus_bundle.json')['pages']}
    groupnames=sorted({groups[d['page']] for d in data});groupindex={g:i for i,g in enumerate(groupnames)}
    rng=np.random.Generator(np.random.PCG64(20260905));draws=rng.integers(0,len(groupnames),(10000,len(groupnames)))
    arrays={};calendar=[];comparisons=[];extraction=[];extractarrays={}
    for method in ('raw_no_recovery','recovered'):
        a=np.zeros((len(groupnames),3),dtype=int)
        for d in data:
            m=d['methods'][method]['metrics']['exact_event'];a[groupindex[groups[d['page']]]]+=[m[k] for k in ('tp','fp','fn')]
        extractarrays[method]=a;tot=a.sum(0);sample=a[draws].sum(1)
        f1=lambda arr:2*arr[...,0]/(2*arr[...,0]+arr[...,1]+arr[...,2])
        extraction.append({'method':method,'tp':int(tot[0]),'fp':int(tot[1]),'fn':int(tot[2]),'micro_F1':float(f1(tot)),
            'descriptive_group_CI95':np.quantile(f1(sample),[.025,.975]).tolist(),'scope':'POST_EXPOSURE_HISTORICAL; recovery ablation, not R001 competitive baseline rerun'})
        for state in ('empty','existing_correct'):
            for policy,cutoff in (('selective',tau),('forced_intent',0.)):
                arr=np.zeros((len(groupnames),2),dtype=int);operations=Counter();cases=[]
                for d in data:
                    c=next(c for c in d['methods'][method]['calendar'] if c['initial_state']==state and c['tau']==cutoff)
                    arr[groupindex[groups[d['page']]]]+=[sum(r['harmful'] for r in c['rows']),len(c['rows'])]
                    operations.update(c['operations']);cases.append(c)
                arrays[(method,state,policy)]=(arr,cases);total=arr.sum(0);boot=arr[draws].sum(1)
                calendar.append({'method':method,'initial_state':state,'policy':policy,'tau':cutoff,
                    'harmful':int(total[0]),'oracle_rows':int(total[1]),'HFSL':float(total[0]/total[1]),
                    'descriptive_group_CI95':np.quantile(boot[:,0]/boot[:,1],[.025,.975]).tolist(),'operations':dict(operations)})
    delta=f1(extractarrays['recovered'][draws].sum(1))-f1(extractarrays['raw_no_recovery'][draws].sum(1))
    extraction_contrast={'contrast':'recovered minus raw_no_recovery','micro_F1_difference':extraction[1]['micro_F1']-extraction[0]['micro_F1'],
        'paired_group_CI95':np.quantile(delta,[.025,.975]).tolist()}
    for state in ('empty','existing_correct'):
        for left,right in ((('recovered',state,'selective'),('raw_no_recovery',state,'selective')),
                           (('recovered',state,'selective'),('recovered',state,'forced_intent'))):
            aa,acases=arrays[left];bb,bcases=arrays[right]
            aa=aa[draws].sum(1);bb=bb[draws].sum(1);diff=aa[:,0]/aa[:,1]-bb[:,0]/bb[:,1]
            totalleft=arrays[left][0].sum(0);totalright=arrays[right][0].sum(0)
            comparisons.append({'state':state,'method':'/'.join(left),'comparator':'/'.join(right),
                'HFSL_difference':float(totalleft[0]/totalleft[1]-totalright[0]/totalright[1]),
                'paired_group_CI95':np.quantile(diff,[.025,.975]).tolist(),
                'matched_outcomes':matched_headroom(bcases,acases)})
    routes=sorted([r for d in data for r in d['methods']['recovered']['routing']],key=lambda r:r['ledger_id'])
    assert len(routes)==307 and len({r['ledger_id'] for r in routes})==307
    bad=np.array([not r['exact_event_correct'] for r in routes]);eligible=np.array([r['gate_passed'] and not r['unresolved_soft_issue'] for r in routes])
    accepted=np.array([ok and r['score'] is not None and r['score']>=tau for ok,r in zip(eligible,routes)])
    k=int(accepted.sum());wrong=int(bad[accepted].sum());n=len(routes)
    rng=np.random.Generator(np.random.PCG64(20260907));perms=np.array([rng.permutation(n) for _ in range(1000)])
    random_errors=bad[perms[:,:k]].sum(1);wins=int((random_errors>wrong).sum())
    row={'population':n,'accepted':k,'incorrect_accepted':wrong,'all_incorrect':int(bad.sum()),'coverage':k/n,'selective_risk':wrong/k,
         'equal_volume_expected_risk':float(bad.mean()),'risk_below_exact_expectation':bool(wrong*n<int(bad.sum())*k),
         'MC_strict_wins':wins,'MC_draws':1000,'MC_seed':20260907,'MC950_gate':wins>=950,
         'unique_scores':sorted({r['score'] for r in routes if r['score'] is not None}),
         'score_ranking_additional_effect':'NONE OBSERVED: all scores tied; matched forced policy retains the same mandatory gates and accepts the same rows.',
         'within_eligible_equal_volume_risk':float(bad[eligible].mean()),'within_eligible_strict_wins':0,
         'full_ledger_MC_scope':'Registered complete-ledger diagnostic includes mandatory source gates; not isolated score-ranking superiority.'}
    recovery=read(OUT/'Historical_Page_Results_v2.json')['pages'];refusals=Counter()
    for r in recovery:refusals.update(r['refusals'])
    summary={'classification':'AGREED_POST_EXPOSURE_CALIBRATION_AND_MATCHED_REPLAY; NOT_NEW_INDEPENDENT_TEST',
        'pages':29,'source_dependency_groups':len(groupnames),'reference_records':307,'oracle_rows_per_state':336,'selected_tau':tau,
        'thresholds_evaluated':len(selection['candidate_vector']),'thresholds_feasible':sum(r['feasible'] for r in selection['candidate_vector']),
        'recovery':{'attempted':sum(r['attempted'] for r in recovery),'recovered':sum(r['recovered_groups'] for r in recovery),'refusals':dict(refusals)},
        'extraction':extraction,'extraction_contrast':extraction_contrast,'calendar':calendar,'calendar_contrasts':comparisons,'risk_selection':row,
        'bootstrap':{'replicates':10000,'seed':20260905,'unit':'whole paired source dependency group','states_not_independent_replicates':True},
        'H3_historical_full_criteria_met':False,'H3_reason':'No strict HFSL gain over matched forced-intent; all1.0 scores. This historical analysis cannot support new independent H3 regardless.',
        'original_results_preserved':True,'initial_calendar_replay_invalidated':'Only original wrapper calendar rows; bundle exclusion alignment corrected in v2. Threshold vectors identical.',
        'candidate_test_predictions_accessed':0,'core_methods_changed':False}
    save(OUT/'Actual_Statistical_Results.json',summary);csvsave('Calendar_Comparison.csv',calendar);csvsave('Paired_Comparisons.csv',comparisons)
    csvsave('Extraction_Recovery_Comparison.csv',extraction);csvsave('Risk_Selection.csv',[row]);csvsave('Threshold_Comparison.csv',selection['candidate_vector'])
    save(OUT/'Frozen_Historical_Operating_Point.json',{'tau':tau,'selection':ref(OUT/'Historical_Threshold_Selection_v2.json'),
         'configuration':ref(FINAL/'Selected_Runtime_Configuration.json'),'implementation':ref(FINAL/'Selected_Implementation_Seal.json'),
         'amendment_agreement':ref(OUT/'Confirmed_Amendment_Agreement.json'),'role':'Agreed disclosed historical final-version selection for prospective evaluation',
         'independent_validation_claim':False,'candidate_release_granted':False,'registered_calendar_authority_granted':False})
    import matplotlib
    matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4))
    for i,state in enumerate(('empty','existing_correct')):
        rows=[r for r in calendar if r['initial_state']==state and r['policy']=='selective']
        ax.bar(np.arange(2)+(i-.5)*.32,[r['HFSL']*100 for r in rows],width=.32,label=state)
    ax.set_xticks([0,1],['No recovery','Source-supported recovery']);ax.set_ylabel('Harmful final-state loss (%)');ax.set_xlabel('Frozen method component')
    ax.set_title('Historical 29-page replay; selective and matched forced policies tie');ax.legend()
    fig.text(.01,.01,'307 source events +29 no-action rows per state; exposed calibration data, not independent testing.',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,1));fig.savefig(OUT/'Historical_HFSL.png',dpi=180);plt.close(fig)
    print(json.dumps({'extraction':extraction,'risk_selection':row,'calendar':calendar},indent=2))


if __name__=='__main__':run()
