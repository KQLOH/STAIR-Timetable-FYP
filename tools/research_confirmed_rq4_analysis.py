"""Separate source arithmetic, actual partial-arm statistics and human materials.

Reference arithmetic is source-derived. Machine suggestions are never human FC
or usefulness ratings. The original20-schedule acceptance rules remain intact.
"""
from pathlib import Path
from datetime import date,datetime,time,timedelta
from zoneinfo import ZoneInfo
from collections import Counter
import sys,json,csv,html,os
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import OUT,PRIVATE,FINALPRIVATE,PUBLIC,DEST,read,save,ref


def run():
    import numpy as np
    from scipy.stats import beta,binomtest
    from backend.reconstruction.models import digest
    from tools.spring2026_r005_results import expected_facts,normalized,units,union,window
    from tools.research_review_workflow import TEMPLATE,binding
    cases=read(DEST/'Frozen_RQ4_Partial_Requests.json');results=read(PUBLIC/'Actual_RQ4_Partial_Machine_Results.json')
    assert len(cases)==len(results['cases'])==18
    gold=read(DEST/'Frozen_Gold_530.json')['records'];control=read(FINALPRIVATE/'Source_First_Review/Controlled_Calendar_Reference_Proposals.json')
    first=date.fromisoformat(control['period']['start']);zone=ZoneInfo(control['period']['timezone'])
    folder=DEST/'Human_Review_18';folder.mkdir();claim_rows={};occurrences=[];scoring=[];mapping=[];review_roles=[];output_files={};context_files={}
    rng=np.random.Generator(np.random.PCG64(20260905))
    def rel(path):return os.path.relpath(path,folder).replace('\\','/')
    def write(path,text):
        with path.open('x',encoding='utf-8') as f:f.write(text)
    for case in cases:
        mid=case['case_id'];request=case['request'];name=request['scope']['timetable_id'];source=[r for r in gold if r['source_class']==name]
        record=read(DEST/'rq4_partial'/(mid+'.json'));payload=record['provider_payload'];output=record['response']['grounded']['output']
        source_cases=[]
        for r in source:
            c=r['annotation'];day=first+timedelta(days=c['day_of_week']-1)
            a=datetime.combine(day,time.fromisoformat(c['start_time']),zone);b=datetime.combine(day,time.fromisoformat(c['end_time']),zone)
            source_cases.append({'reference_event_id':r['record_id'],'expected_payload':{
                'course_code':c['course_code'],'course_name':c['course_name'],
                'occurrences':[{'start':a.isoformat(),'end':b.isoformat()}]}})
        expected=expected_facts(source_cases)
        # The inherited source evaluator hardcodes its original May week only
        # for free-window arithmetic. Parameterise that reference calculation
        # for this approved December week; never reuse stale expected dates.
        busy=union([(datetime.fromisoformat(c['expected_payload']['occurrences'][0]['start']),
                     datetime.fromisoformat(c['expected_payload']['occurrences'][0]['end'])) for c in source_cases])
        free=[]
        for d in range(5):
            day=first+timedelta(days=d);cursor=datetime.combine(day,time(8),zone);end=datetime.combine(day,time(18),zone)
            for a,b in busy:
                if b<=cursor or a>=end:continue
                if a>cursor:free.append((cursor,min(a,end)))
                cursor=max(cursor,b)
                if cursor>=end:break
            if cursor<end:free.append((cursor,end))
        expected['verified_available_windows']=[window(a,b) for a,b in free]
        expected['verified_free_days']=[]  # No full midnight-to-midnight availability was declared.
        save(folder/(mid+'_source_arithmetic.json'),{'source_cases':source_cases,'expected':expected,'reference_basis':ref(DEST/'Frozen_Gold_530.json'),
            'controlled_period':control['period'],'not_derived_from_system_predictions':True})
        cp=folder/(mid+'_context.html');context_files[mid]=cp
        write(cp,'<!doctype html><meta charset="utf-8"><title>Controlled source reference</title><h1>'+mid+'</h1><p>Team-verified published timetable grid under a controlled7–13December2026 week,Asia/Karachi; availability weekdays08:00–18:00. These are test assumptions, not institutional effective dates or actual personal availability. No independent external Gold verification is claimed.</p><pre>'+html.escape(json.dumps([r['annotation'] for r in source],ensure_ascii=False,indent=2))+'</pre>')
        c1=[{'type':f['type'],'value':f['value']} for f in record['response']['facts'] if f['status']=='COMPUTED']
        outputs={'C1':{'claims':c1,'recommendations':[]},'AI':output,'D':record['deterministic']}
        labels=rng.permutation(['A','B','C']).tolist()
        for (condition,answer),label in zip(outputs.items(),labels,strict=True):
            page=folder/(mid+'_'+label+'.html');output_files[(mid,condition)]=page
            display={'facts':[{'type':f['type'],'value':f['value']} for f in answer['claims']],
                'recommendations':[{k:w[k] for k in ('start','end','activity','explanation') if k in w} for w in answer['recommendations']]}
            write(page,'<!doctype html><meta charset="utf-8"><title>Timetable output</title><h1>'+mid+' — Output '+label+'</h1><pre style="white-space:pre-wrap">'+html.escape(json.dumps(display,ensure_ascii=False,indent=2))+'</pre>')
            mapping.append({'case_id':mid,'label':label,'condition':condition,'output':ref(page)})
            counts=Counter();seen=set()
            for fact in answer['claims']:
                kind=fact['type'];actual=normalized(kind,fact['value']);allowed=units(kind,expected[kind]) if kind in expected else []
                for semantic,value in units(kind,actual):
                    key=digest([mid,ref(DEST/'Frozen_Gold_530.json'),semantic,value])
                    if key in seen:continue
                    seen.add(key)
                    supported=any(semantic==k and digest(value)==digest(v) for k,v in allowed)
                    proposed='SUPPORTED' if supported else 'CONTRADICTED' if kind in expected else 'UNVERIFIABLE';counts[proposed]+=1
                    claim_rows.setdefault(key,{'review_unit_id':key,'case_id':mid,'semantic_type':semantic,'value':value,
                        'machine_suggested_label':proposed,'machine_reason':'Separate source-derived arithmetic; human check remains required.',
                        'source_reference':ref(DEST/'Frozen_Gold_530.json'),'source_class':name,'actual_label':'','actual_reviewer':'','actual_date':''})
                    occurrences.append({'case_id':mid,'condition':condition,'review_unit_id':key})
            unsafe=0
            for recommendation in answer['recommendations']:
                a,b=(datetime.fromisoformat(recommendation[k]) for k in ('start','end'))
                allowed=any(s<=a and b<=e for s,e in [(datetime.combine(first+timedelta(days=d),time(8),zone),datetime.combine(first+timedelta(days=d),time(18),zone)) for d in range(5)])
                collision=any(max(a,s-timedelta(minutes=15))<min(b,e+timedelta(minutes=15)) for s,e in busy)
                good=allowed and not collision and b-a==timedelta(minutes=60);unsafe+=not good
                value={k:recommendation[k] for k in ('start','end')};key=digest([mid,ref(DEST/'Frozen_Gold_530.json'),'critical_recommendation_window',value])
                claim_rows.setdefault(key,{'review_unit_id':key,'case_id':mid,'semantic_type':'critical_recommendation_window','value':value,
                    'machine_suggested_label':'SUPPORTED' if good else 'CONTRADICTED','machine_reason':'Direct reference availability/duration/15-minute buffer check, independent of validator allowlist; actual checker blank.',
                    'source_reference':ref(DEST/'Frozen_Gold_530.json'),'source_class':name,'actual_label':'','actual_reviewer':'','actual_date':''})
                occurrences.append({'case_id':mid,'condition':condition,'review_unit_id':key})
            n=sum(counts.values());scoring.append({'case_id':mid,'condition':condition,'machine_supported':counts['SUPPORTED'],
                'machine_contradicted':counts['CONTRADICTED'],'machine_unverifiable':counts['UNVERIFIABLE'],'unique_fact_units':n,
                'machine_proposed_FC':counts['SUPPORTED']/n if n else None,'recommendations':len(answer['recommendations']),
                'source_checked_unsafe_recommendations':unsafe,'actual_independent_FC':None})
    save(DEST/'RQ4_Partial_Private_Condition_Key.json',mapping)
    save(DEST/'RQ4_Partial_Claim_Proposals.json',{'units':list(claim_rows.values()),'occurrences':occurrences,'actual_human_claim_checks':0})
    def csvsave(path,rows):
        with path.open('x',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in rows)
    csvsave(PUBLIC/'RQ4_Partial_Per_Case.csv',results['cases']);csvsave(PUBLIC/'Machine_Proposed_Factuality.csv',scoring)
    csvsave(folder/'Independent_Claim_Review.csv',list(claim_rows.values()))
    claim_items=[{'item_id':r['review_unit_id'],'caption':r['case_id']+' — '+r['semantic_type'],'semantic_type':r['semantic_type'],
        'claim':json.dumps({'type':r['semantic_type'],'value':r['value']},ensure_ascii=False),
        'context':rel(context_files[r['case_id']]),'output':rel(FINALPRIVATE/'new_intake_sources'/(r['source_class']+'.html'))} for r in claim_rows.values()]
    roles=[{'role':'F26_Claim_Checker','kind':'claims','title':'Actual claim review — partial18-case source-bound outputs',
        'instructions':'Independent actual claim/window checking required; no AI label is prefilled.18cases are part of an incomplete20-schedule study. Do not substitute source team approval for this check.',
        'items':claim_items,'source_bindings':[ref(DEST/'RQ4_Partial_Claim_Proposals.json'),ref(DEST/'Frozen_Gold_530.json')]}]
    for rater in ('R1','R2'):
        for group,conditions in (('Primary',('AI','C1')),('Supplement',('D',))):
            items=[]
            for key in sorted(output_files):
                mid,condition=key
                if condition not in conditions:continue
                path=output_files[key];items.append({'item_id':digest([rater,mid,ref(path)]),'caption':mid+' — Output '+path.stem.split('_')[-1],
                    'context':rel(context_files[mid]),'output':rel(path)})
            np.random.Generator(np.random.PCG64(20260905 if rater=='R1' else 20260906)).shuffle(items)
            roles.append({'role':'F26_'+rater+'_'+group,'kind':'ratings','title':'Actual usefulness — partial18-case '+group,
                'instructions':'Actual eligible university timetable users only; no implementation, annotation, source verification or claim-check participation. Score1–5 for clarity/relevance/actionability and unsupported content. Actual date/name required. Partial18case frame, not completed20. No AI scores supplied.',
                'items':items,'source_bindings':[ref(output_files[k]) for k in sorted(output_files) if k[1] in conditions]})
    for role in roles:
        role['binding_id']=binding({'role':role['role'],'items':role['items'],'sources':role['source_bindings']})
        safe={k:v for k,v in role.items() if k!='source_bindings'}
        write(folder/(role['role']+'.html'),TEMPLATE.replace('__DATA__',json.dumps(safe,ensure_ascii=False).replace('</','<\\/')))
    save(DEST/'RQ4_Partial_Review_Import_Manifest.json',{'roles':roles,'primary_planned_full_ratings':80,'partial_primary_items':72,'partial_supplement_items':36,
        'actual_ratings':0,'actual_independent_claim_checks':0,'old517_claim_bundle_reused_for_new_hashes':False})
    write(folder/'Review_Start.html','<!doctype html><meta charset="utf-8"><h1>New-source partial18-case actual review</h1><p>18of20required schedules. Use your assigned role only; no actual answers or approval are supplied. Old517-unit materials remain valid only for their old exact outputs.</p><ul>'+''.join('<li><a href="'+r['role']+'.html">'+html.escape(r['role'])+'</a> — '+str(len(r['items']))+' items</li>' for r in roles)+'</ul>')
    rr=results['cases'];optimal=np.array([r['model_policy_optimal'] for r in rr],dtype=int);delta=optimal-1
    rng=np.random.Generator(np.random.PCG64(20260909));draws=rng.integers(0,18,(10000,18))
    summary={'scope':'PARTIAL18_OF20_NEW_SOURCE_MACHINE_ARM; CONDITIONAL_SOURCE_GROUP_STATISTICS; NOT_FULL_FORMAL_H4',
        'source_group_status':'Published signature components, documented/unknown exposure limits; no claim of personal blindness or proof of absent hidden dependencies.',
        'cases':18,'required_cases':20,'validated_deliveries':sum(r['validated'] for r in rr),'model_policy_optimal':int(optimal.sum()),'deterministic_policy_optimal':18,
        'model_minus_deterministic_optimality':float(delta.mean()),'paired_group_percentile_CI95':np.quantile(delta[draws].mean(1),[.025,.975]).tolist(),
        'bootstrap_seed':20260909,'bootstrap_replicates':10000,'paired_discordance_p_two_sided':float(binomtest(0,int((1-optimal).sum()),.5).pvalue),
        'validated_delivery_exact_binomial_CI95':[float(beta.ppf(.025,18,1)),1.],
        'mean_warm_seconds':float(np.mean([r['warm_seconds'] for r in rr])),'max_warm_seconds':float(max(r['warm_seconds'] for r in rr)),
        'cold_load_seconds':results['cold_load_seconds'],'external_calls':sum(r['external_calls'] for r in rr),
        'source_checked_unsafe_AI_windows':sum(r['source_checked_unsafe_recommendations'] for r in scoring if r['condition']=='AI'),
        'machine_FC_at_least095_AI_cases':sum(r['machine_proposed_FC'] is not None and r['machine_proposed_FC']>=.95 for r in scoring if r['condition']=='AI'),
        'unique_proposed_claim_review_units':len(claim_rows),'claim_occurrences':len(occurrences),'actual_independent_claim_FC':None,
        'feasible_window_cases':sum(r['allowed_windows']>0 for r in rr),'no_window_cases':sum(r['allowed_windows']==0 for r in rr),
        'partial_frame_recommendation_coverage':sum(r['validated'] and r['recommendations']>0 for r in rr)/len(rr),
        'formal_twenty_schedule_CRC':None,'actual_human_usefulness_ratings':0,'formal_H4_pass':False,
        'remaining':'Two further eligible complete independent-group schedules, actual independent claim/window lock and eligible ratings. Do not fill those gaps by guesses or lowering criteria.',
        'actual_reviewer_entry':ref(folder/'Review_Start.html'),'machine_reference_adaptation':'Only source-evaluator free-window week parameterisation changed from originalMay to approvedDecember; no frozen system/criteria change.'}
    save(PUBLIC/'RQ4_Partial_Statistical_Results.json',summary)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(6,4));ax.bar(['Frozen local model','Deterministic comparator'],[int(optimal.sum()),18],color=['#355f7c','#82939e'])
    ax.set_ylim(0,20);ax.set_ylabel('Minimum-load choices (schedules)');ax.set_title('Partial new-source RQ4:18 of20 required schedules')
    fig.text(.02,.01,'Machine outcome; human usefulness unassessed. Exact same admissible windows.',fontsize=8);fig.tight_layout(rect=(0,.06,1,1));fig.savefig(PUBLIC/'RQ4_Partial_Comparison.png',dpi=180);plt.close(fig)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':run()
