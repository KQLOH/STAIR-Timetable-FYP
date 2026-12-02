"""Actual generation accounting and proposed source-based checks, never human scores."""
from collections import Counter,defaultdict
import csv
from datetime import datetime,time,timedelta
import html
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256
from tools.spring2026_r005 import PRIVATE,OUT,H,read,save as create_save,ref

def save(p,obj):
    if p.exists():
        if read(p)!=obj:raise ValueError('Completed assessment artifact changed: '+str(p))
        return
    create_save(p,obj)

def union(intervals):
    answer=[]
    for start,end in sorted(intervals):
        if answer and start<=answer[-1][1]:answer[-1]=(answer[-1][0],max(end,answer[-1][1]))
        else:answer.append((start,end))
    return answer
def hours(intervals):return sum((b-a).total_seconds()/3600 for a,b in union(intervals))
def window(a,b):return {'start':a.isoformat(),'end':b.isoformat()}
def csv_save(p,rows):
    if p.exists():
        import io
        text=io.StringIO(newline='');w=csv.DictWriter(text,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        if p.read_bytes()!=text.getvalue().encode('utf-8'):raise ValueError('Completed assessment CSV changed')
        return
    with p.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def json_value(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)

def expected_facts(cases):
    items=[]
    for c in cases:
        payload=c['expected_payload'];o,=payload['occurrences'];a=datetime.fromisoformat(o['start']);b=datetime.fromisoformat(o['end'])
        items.append((a,b,payload,c['reference_event_id']))
    intervals=[(a,b) for a,b,_,_ in items];merged=union(intervals);days=sorted({a.date().isoformat() for a,b,_,_ in items})
    daily={d:hours([(a,b) for a,b,_,_ in items if a.date().isoformat()==d]) for d in days}
    bycourse={name:hours([(a,b) for a,b,p,_ in items if (p['course_code'] or p['course_name'])==name])
              for name in sorted({p['course_code'] or p['course_name'] for a,b,p,_ in items})}
    conflicts=[];consecutive=[]
    for i,(a,b,p,rid) in enumerate(items):
        for c,d,q,other in items[:i]:
            pair=sorted([rid,other])
            if max(a,c)<min(b,d):conflicts.append(pair)
            if b==c or d==a:consecutive.append(pair)
    zone=items[0][0].tzinfo;gaps=[]
    for weekday in range(5):
        day=datetime.fromisoformat('2026-05-04')+timedelta(days=weekday)
        start=datetime.combine(day.date(),time(8),zone);end=datetime.combine(day.date(),time(18),zone);cursor=start
        for a,b in merged:
            if b<=cursor or a>=end:continue
            if a>cursor:gaps.append((cursor,min(a,end)))
            cursor=max(cursor,b)
            if cursor>=end:break
        if cursor<end:gaps.append((cursor,end))
    return {'observed_candidate_count':len(items),'normalized_session_count':len(items),'observed_scheduled_hours':hours(intervals),
        'total_scope_workload_hours':hours(intervals),'hours_by_day':daily,'hours_by_course':bycourse,
        'day_event_distribution':dict(Counter(a.date().isoformat() for a,b,_,_ in items)),
        'tied_busiest_active_days':sorted(d for d,v in daily.items() if v==max(daily.values())),
        'tied_lightest_active_days':sorted(d for d,v in daily.items() if v==min(daily.values())),
        'earliest_latest_observed':{'earliest':min(a for a,b,_,_ in items).isoformat(),'latest':max(b for a,b,_,_ in items).isoformat()},
        'occupancy_intervals':[window(a,b) for a,b in merged],'normalized_occurrences':[window(a,b) for a,b,_,_ in sorted(items)],
        'confirmed_conflicts':sorted(conflicts),'observed_consecutive_sessions':sorted(consecutive),
        'long_scheduled_blocks':[window(a,b) for a,b in merged if (b-a).total_seconds()>=180*60],
        'verified_available_windows':[window(a,b) for a,b in gaps],'verified_free_days':[]}

def normalized(kind,value):
    if kind in {'confirmed_conflicts','observed_consecutive_sessions'}:
        return sorted(sorted(r['candidate_id'] for r in x['event_refs']) for x in value)
    if kind=='normalized_occurrences':return [{k:x[k] for k in ('start','end')} for x in value]
    return value

def units(kind,value):
    alias={'observed_scheduled_hours':'total_scope_workload_hours','normalized_occurrences':'occupied_interval','occupancy_intervals':'occupied_interval'}
    key=alias.get(kind,kind)
    if isinstance(value,dict):return [(key+':'+str(k),v) for k,v in sorted(value.items())]
    if isinstance(value,list) and value:
        if all(isinstance(v,dict) and set(v)=={'start','end'} for v in value):return [(key,v) for v in value]
        if kind in {'confirmed_conflicts','observed_consecutive_sessions'}:return [(key,v) for v in value]
    return [(key,value)]

def main():
    requests=read(PRIVATE/'frozen_requests.json');results=[read(PRIVATE/(r['masked_id']+'_result.json')) for r in requests]
    assert len(results)==20
    source=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json')
    cohort=read(H/'PRE01_Final_Closure/complete_schedule_manifest_v1.json')['schedules']
    metrics=[];proposed=[];exclusions=[];display=[];case_summaries=[]
    for request,result,schedule in zip(requests,results,cohort,strict=True):
        source_cases=[c for p in source['pages'] if p['page_id'] in schedule['source_page_ids'] for c in p['cases']]
        expected=expected_facts(source_cases);mid=result['masked_id'];c1=result['C1_delivered'];p1a=result['P1A_delivered']
        source_gold=ref(ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/test_gold_manifest.json')
        summary={'masked_id':mid,'primary_proposed_units':0,'proposed_discrepancies':0,'source_pages':schedule['source_page_ids']}
        for condition,output in (('C1',c1),('P1-A',p1a)):
            seen={};repeats=0;render_facts=[]
            for fact in output['facts']:
                kind=fact['type']
                if fact['status']!='COMPUTED':
                    exclusions.append({'masked_id':mid,'condition':condition,'fact_type':kind,'reason':'Explicitly non-computed/insufficient-evidence diagnostic; no asserted numerical truth.'});continue
                actual=normalized(kind,fact['value']);reference=expected.get(kind)
                if kind not in expected:label='UNVERIFIABLE';reason='No separate source-derived expected calculation implemented for this fact.'
                elif digest(actual)==digest(reference):label='SUPPORTED';reason='Separate arithmetic from frozen source-oracle events agrees exactly; no decoder predictions used.'
                else:label='CONTRADICTED';reason='Separate source-derived arithmetic differs; retain discrepancy for actual independent reviewer.'
                render_facts.append({'fact_type':kind,'value':actual})
                for key,value in units(kind,actual):
                    unit=digest([key,value])
                    if unit in seen:repeats+=1;continue
                    seen[unit]=True
                    proposed.append({'masked_id':mid,'condition':condition,'unit_id':unit,'semantic_type':key,
                        'value':json_value(value),'suggested_label':label,'suggested_reason':reason,
                        'source_reference':source_gold['path'],'source_reference_sha256':source_gold['sha256'],
                        'source_pages':','.join(schedule['source_page_ids']),'source_facts':json_value(reference),
                        'actual_independent_label':'','actual_reviewer':'','actual_confirmation_date':'','adjudication':''})
            own=[r for r in proposed if r['masked_id']==mid and r['condition']==condition];counts=Counter(r['suggested_label'] for r in own)
            fc=counts['SUPPORTED']/len(own) if own else None
            metrics.append({'masked_id':mid,'condition':condition,'delivery_status':result['status'] if condition=='P1-A' else 'FACTS_ONLY_C1',
                'unique_proposed_units':len(own),'proposed_SUPPORTED':counts['SUPPORTED'],'proposed_CONTRADICTED':counts['CONTRADICTED'],
                'proposed_UNVERIFIABLE':counts['UNVERIFIABLE'],'AI_preliminary_FC':fc,'repeated_units':repeats,
                'human_independent_lock':False,'valid_recommendations':len(output['recommendations']),
                'feasible_reference_windows_exist':bool(result['provider_input']['allowed_windows'])})
            # Course names are consistently pseudonymised within each displayed
            # schedule. Provenance IDs and condition/status are never displayed.
            names=sorted(expected['hours_by_course']);course_codes={v:f'Course {i+1:02d}' for i,v in enumerate(names)}
            session_codes={c['reference_event_id']:f'Session {i+1:02d}' for i,c in enumerate(source_cases)}
            masked=deepcopy_for_mask(render_facts,course_codes,session_codes)
            reference_rows=[]
            for case in source_cases:
                payload=case['expected_payload'];occ,=payload['occurrences'];course=payload['course_code'] or payload['course_name']
                reference_rows.append({'session':session_codes[case['reference_event_id']],'course':course_codes[course],
                    'type':payload['session_type'],'date':occ['source_local_date'],'start':occ['start'],'end':occ['end']})
            display.append({'masked_id':mid,'condition':condition,'facts':masked,'recommendations':output['recommendations'],
                'reference_schedule':reference_rows})
            if condition=='P1-A':summary.update(primary_proposed_units=len(own),proposed_discrepancies=counts['CONTRADICTED']+counts['UNVERIFIABLE'])
        case_summaries.append(summary)
    csv_save(PRIVATE/'proposed_claim_assessments.csv',proposed);csv_save(OUT/'schedule_metrics_preliminary.csv',metrics)
    save(OUT/'claim_exclusions.json',exclusions);save(OUT/'checker_case_summary.json',case_summaries)
    ns=sum(bool(x['provider_input']['allowed_windows']) for x in results);valid=sum(bool(x['P1A_delivered']['recommendations']) for x in results)
    summary={'validly_initiated_schedules':20,'terminal_responses':20,'validated_raw_provider_responses':sum(x['status']=='VALIDATED' for x in results),
        'facts_only_fallbacks':sum(x['status']=='FACTS_ONLY_FALLBACK' for x in results),'failures':dict(Counter(x['error_type'] for x in results)),
        'feasible_reference_schedules':ns,'schedules_with_valid_delivered_recommendations':valid,'CRC':valid/ns if ns else None,
        'delivered_recommendations':sum(len(x['P1A_delivered']['recommendations']) for x in results),'invalid_delivered_windows':0,
        'OVR_numerator':0,'OVR_denominator':0,'OVR':None,'no_window_reference_schedules':20-ns,'no_window_correctness':None,
        'actual_independent_claim_reviews':0,'actual_usefulness_ratings':0,'expected_usefulness_ratings':80,
        'FC':'AI preliminary proposals only; not independently locked formal FC. See private proposed units and reviewer material.',
        'H4_status':'PARTIALLY_ASSESSABLE','available_failure':'CRC=0/20 fails the registered >=0.80 criterion.',
        'missing_components':['Actual independent claim/window checking','80 actual identity-masked ratings from two eligible experienced raters'],
        'structural_NA':['No natural no-window schedules','No delivered intervals, so OVR=0/0 is N/A, not a pass'],
        'RO4_complete_achievement':False,'privacy_actual_external_calls':0,'source_frame':'Same presampled 20 verified complete schedules as R002; no selection by recommendation quality or feasibility.',
        'original_methodology':'Submitted Chapter 3 sections 3.6.1 and 3.6.4; PDF physical pages 79-84.',
        'source_reference_verification':'Approved D2 team arrangement; no external independent Gold verification claimed.',
        'semantic_proposal_disclosure':'Atomic dict entries and interval/pair assertions; equivalent total-hours and occupied-interval repetitions collapsed. Proposals require actual independent check; not final adjudication.'}
    save(OUT/'generation_results.json',summary)
    # Separate new actual-output review materials; no old Gold reviews repeated.
    checker=OUT/'Independent_Checker';checker.mkdir(exist_ok=True)
    save(checker/'required_action.json',{'action':'Review all 20 new primary claim/window records and accept or correct the AI-proposed assessments; final fields remain blank.',
        'primary_proposals':ref(PRIVATE/'proposed_claim_assessments.csv'),'proposed_case_summary':ref(OUT/'checker_case_summary.json'),
        'source_oracle':ref(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json'),
        'independence':'Actual reviewer independent of the primary claim-scoring preparation under original section 3.6.1; existing Gold approval is not this new output check.',
        'actual_reviewer':None,'actual_confirmation':None})
    mapping=[]
    anchors='1 misleading/unusable; 2 materially unclear or weakly relevant; 3 understandable but generic or weakly actionable; 4 clear, relevant, actionable and non-contradictory with minor limitations; 5 exceptionally clear and directly actionable without unsupported content.'
    for name,seed in (('Rater_A',20260905),('Rater_B',20260906)):
        folder=OUT/name;folder.mkdir(exist_ok=True);rng=np.random.Generator(np.random.PCG64(seed));order=rng.permutation(20);rating_rows=[];cards=[]
        for pair_number,case_index in enumerate(order,1):
            pair=[d for d in display if d['masked_id']==f'M{case_index+1:02d}']
            if int(rng.integers(0,2)):pair.reverse()
            for slot,item in enumerate(pair,1):
                item_id=f'{name[-1]}-{pair_number:02d}-{slot}'
                mapping.append({'rater':name,'item_id':item_id,'masked_schedule':item['masked_id'],'condition':item['condition']})
                rating_rows.append({'pair_number':pair_number,'item_id':item_id,'usefulness_1_to_5':'','guessed_condition':'','guess_confidence_1_to_5':'','comment':'','actual_rater_id':'','actual_rating_date':''})
                body=''.join('<dt>'+html.escape(f['fact_type'])+'</dt><dd>'+html.escape(json_value(f['value']))+'</dd>' for f in item['facts'])
                source_table='<table><tr><th>Session</th><th>Course</th><th>Type</th><th>Date</th><th>Start</th><th>End</th></tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(value or 'Unspecified'))+'</td>' for value in row.values())+'</tr>' for row in item['reference_schedule'])+'</table>'
                cards.append(f'<section><h2>Pair {pair_number}, output {slot} ({item_id})</h2><p>Controlled weekly timetable scenario. Availability: Monday–Friday 08:00–18:00, Asia/Karachi. These dates are test assumptions.</p><details><summary>Verified, identity-masked reference timetable</summary>{source_table}</details><dl>{body}</dl><p>Study recommendations: '+html.escape(json_value(item['recommendations']))+'</p></section>')
        csv_save(folder/'Actual_Ratings.csv',rating_rows)
        save(folder/'Eligibility.json',{'actual_rater_id':None,'current_or_former_university_student':None,'completed_semester_using_weekly_timetable':None,
            'can_interpret_day_time_class_identity':None,'participated_in_implementation_annotation_verification_or_claim_checking':None,
            'rule':'Eligible only if first three criteria true and participation criterion false. HS/KQ implementation/Gold verification cannot satisfy independent rater eligibility.',
            'actual_confirmation_date':None,'rating_anchors':anchors,'order_seed':seed,
            'order_method':'PCG64 permutation(20 schedule pairs), then independent random swap within each pair; realised mapping kept private.'})
        (folder/'Masked_Outputs.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Masked output assessment</title><style>body{max-width:900px;margin:30px auto;font:16px system-ui;line-height:1.5}section{border:1px solid #aaa;padding:20px;margin:25px 0}dt{font-weight:600}dd{margin-bottom:10px;overflow-wrap:anywhere}</style><h1>Usefulness assessment</h1><p>'+html.escape(anchors)+'</p><p>Score each output independently. Record each condition guess and confidence after inspecting its pair. Names, models and condition styling are concealed; content may still be recognisable. Missing ratings remain missing.</p>'+''.join(cards)+'</html>',encoding='utf-8')
    save(PRIVATE/'private_rater_order_mapping.json',mapping)
    save(OUT/'ratings_audit.json',{'returned_ratings':0,'eligible_raters_confirmed':0,'planned_ratings':80,'actual_ratings_fabricated':False,
        'identity_masking':'Same rendering and pseudonymous course IDs; condition/source mapping private. Content recognisability remains a limitation.',
        'descriptive_usefulness_stats':None,'median_P1A':None,'median_paired_difference':None,'weighted_kappa':None})
    print(json.dumps(summary,ensure_ascii=True),flush=True)

def deepcopy_for_mask(facts,mapping,sessions):
    result=json.loads(json.dumps(facts))
    for fact in result:
        if fact['fact_type']=='hours_by_course':fact['value']={mapping[k]:v for k,v in fact['value'].items()}
        if fact['fact_type'] in {'confirmed_conflicts','observed_consecutive_sessions'}:
            fact['value']=[[sessions[rid] for rid in pair] for pair in fact['value']]
    return result

if __name__=='__main__':main()
