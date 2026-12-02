"""Frozen20-schedule model integration and actual, unscored human-review material."""
from pathlib import Path
import sys,asyncio,time,csv,json,html
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase3 import OUT,PRIVATE,read,save,ref,sha,check

def csvsave(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

async def execute():
    check()
    import numpy as np
    from backend.analysis.batched_ranking import BatchedRankingProvider
    from backend.analysis.research_ranking import ranked_options,deterministic_choice,render
    from backend.analysis.grounded import GroundedAnalyser,provider_input,validate_output
    from backend.analysis.models import AnalysisInput
    from backend.analysis.service import analyze
    from backend.reconstruction.models import digest
    from tools.spring2026_r005 import TeamReferenceAuthority
    from tools.spring2026_r005_results import expected_facts,normalized,units
    previous=ROOT/'data/private_review/Spring2026_Formal_v1/r005/frozen_requests.json'
    requests=read(previous);assert len(requests)==20
    cohort=read(OUT.parent/'PRE01_Final_Closure/complete_schedule_manifest_v1.json')['schedules']
    cases=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json')
    model_record=read(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json')
    for item in model_record['files']:
        if sha(Path(model_record['path'])/item['name'])!=item['sha256']:raise ValueError('MODEL_CHANGED')
    provider=BatchedRankingProvider(model_record['path']);start=time.monotonic();provider.load();cold=time.monotonic()-start
    service=GroundedAnalyser(provider);summary=[];ratings=[];claims=[];mapping=[]
    orders=np.random.default_rng(20261201)
    gold=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/test_gold_manifest.json'
    gold_reference=ref(gold);gold_sha=gold_reference['sha256']
    folder=PRIVATE/'Human_Review';folder.mkdir(parents=True,exist_ok=True)
    for item,schedule in zip(requests,cohort,strict=True):
        mid=item['masked_id'];q=AnalysisInput.model_validate(item['request'])
        if gold_sha!=item['reference_binding']['sha256'] or (ROOT/item['reference_binding']['path']).resolve()!=gold:
            raise ValueError('REFERENCE_BINDING_CHANGED')
        authority=TeamReferenceAuthority(q,gold_reference);c1=analyze(q,authority)
        payload=provider_input(q,c1)
        if digest(payload)!=digest(item['provider_payload']):raise ValueError('FROZEN_PROVIDER_INPUT_CHANGED')
        options=ranked_options(payload)
        preferred=[w for w in options if w['preferred']] or options
        minimum=min(w['scheduled_minutes'] for w in preferred)
        optimal={w['window_id'] for w in preferred if w['scheduled_minutes']==minimum}
        d_raw=render(payload,deterministic_choice(options));d_output=validate_output(d_raw,payload)
        start=time.monotonic();delivered=await service.run(q,authority,allow_provider=True);elapsed=time.monotonic()-start
        state=delivered['grounded'];model_valid=state['status']=='VALIDATED'
        model_output=state['output'] if model_valid else {'claims':payload['facts'],'recommendations':[],'no_window':False}
        selected=[w['window_id'] for w in model_output['recommendations']]
        raw_record={'masked_id':mid,'reference_binding':gold_reference,'payload_digest':digest(payload),'payload':payload,
            'C1':{'claims':payload['facts'],'recommendations':[]},'deterministic':d_output,'model':model_output,
            'full_grounded_response':delivered,'trace':provider.last_trace,'warm_seconds':elapsed,
            'optimal_option_ids':sorted(optimal),'source_frame':'Existing20 verified schedules; already exposed; no new human approval'}
        save(PRIVATE/'cohort'/f'{mid}.json',raw_record)
        summary.append({'masked_id':mid,'validated':model_valid,'recommendations':len(selected),
            'policy_optimal':bool(selected) and all(w in optimal for w in selected),
            'same_as_deterministic':selected==[w['window_id'] for w in d_output['recommendations']],
            'optimal_options':len(optimal),'warm_seconds':elapsed,'external_calls':state['external_calls'],
            'provider_calls':state['provider_calls'],'status':state['status'],'fact_objects':len(model_output['claims'])})
        source_cases=[c for p in cases['pages'] if p['page_id'] in schedule['source_page_ids'] for c in p['cases']]
        expected=expected_facts(source_cases)
        outputs={'C1':raw_record['C1'],'D':d_output,'AI':model_output}
        labels=orders.permutation(['A','B','C']).tolist()
        for condition,label in zip(outputs,labels,strict=True):
            output=outputs[condition];facts=output['claims'];recommendations=output['recommendations']
            # All conditions receive identical rendering. Model identity is masked,
            # but facts-only content can reveal condition; disclose recognisability.
            display={'facts':[{'type':f['type'],'value':f['value']} for f in facts],
                     'recommendations':[{k:w[k] for k in ('start','end','activity','explanation') if k in w} for w in recommendations]}
            page=f'Case_{mid}_{label}.html'
            text='<!doctype html><meta charset="utf-8"><title>Timetable assessment</title><style>body{font:17px system-ui;max-width:900px;margin:30px auto}pre{white-space:pre-wrap}</style>'
            text+='<h1>Case '+mid+' — Output '+label+'</h1><p>Controlled reference schedule. Assess clarity, relevance, actionability and unsupported content; do not infer system identity from styling.</p><pre>'+html.escape(json.dumps(display,indent=2))+'</pre>'
            (folder/page).write_text(text,encoding='utf-8')
            mapping.append({'masked_id':mid,'label':label,'condition':condition,'output_sha256':sha(folder/page)})
            for rater in ('R1','R2'):
                ratings.append({'rater_id':rater,'case_id':mid,'output_label':label,'file':page,
                    'usefulness_1_to_5':'','reason':'','condition_guess':'','guess_confidence_1_to_5':'',
                    'eligibility_confirmed':'','actual_reviewer':'','review_date':''})
            seen=set()
            for fact in facts:
                kind=fact['type'];actual=normalized(kind,fact['value']);reference=expected.get(kind)
                suggestion='SUPPORTED' if kind in expected and digest(actual)==digest(reference) else 'CONTRADICTED' if kind in expected else 'UNVERIFIABLE'
                for key,value in units(kind,actual):
                    uid=digest([key,value])
                    if uid in seen:continue
                    seen.add(uid)
                    claims.append({'case_id':mid,'condition':condition,'unit_id':uid,'semantic_type':key,'value':json.dumps(value),
                        'suggested_label':suggestion,'reason':'Separate arithmetic from frozen source-oracle sessions; proposal only.',
                        'source_reference':str(gold.relative_to(ROOT)),'source_sha256':gold_sha,
                        'actual_label':'','actual_checker':'','review_date':'','adjudication':''})
            for window in recommendations:
                claims.append({'case_id':mid,'condition':condition,'unit_id':digest([window['start'],window['end']]),
                    'semantic_type':'critical_recommendation_window','value':json.dumps({k:window[k] for k in ('start','end')}),
                    'suggested_label':'SUPPORTED','reason':'Unchanged deterministic validator checks frozen availability, buffers and term; actual independent judgement remains blank.',
                    'source_reference':str(gold.relative_to(ROOT)),'source_sha256':gold_sha,
                    'actual_label':'','actual_checker':'','review_date':'','adjudication':''})
        print('actual verified-cohort integration',mid,state['status'],flush=True)
    csvsave(folder/'Ratings_Blank.csv',ratings)
    csvsave(PRIVATE/'condition_key_researcher_only.csv',mapping)
    csvsave(PRIVATE/'Claim_Review_Proposals.csv',claims)
    (folder/'Reviewer_Instructions.md').write_text('''# Actual independent human assessment

Two eligible current/former university students who used a weekly timetable for at least one completed semester must each rate all60 outputs. Neither may have implemented the system, annotated this corpus, verified these schedules or checked their claims. HS/KQ source reviewers are not substitutes for these raters.

Rate each output1–5:1 misleading/unusable;2 materially unclear/weakly relevant;3 understandable but generic;4 clear/relevant/actionable/non-contradictory with minor limitations;5 exceptionally clear/directly actionable without unsupported content. Do not infer that a recommendation is correct merely because one is present. Record condition guesses and confidence. Identity masking is imperfect because facts-only content is recognisable. Do not consult the researcher-only key or claim proposals. Do not prefill scores from AI suggestions.

The output order is fixed before review using seed20261201. All120 score fields are intentionally empty. Actual participants must supply their own scores, identity/eligibility confirmation and dates. Missing responses stay missing. The20 source schedules are the original verified cohort, so this is post-exposure research, not a fresh held-out study.
''',encoding='utf-8')
    save(OUT/'recommendation_cohort_results.json',{'scope':'POST_EXPOSURE_EXISTING_VERIFIED_COHORT; actual model plus full GroundedAnalyser/validator',
        'cold_load_seconds':cold,'schedules':summary,'human_ratings_completed':0,'ratings_required':120,
        'independent_claim_reviews_completed':0,'prepared_claim_units':len(claims),'rating_rows':len(ratings),
        'human_materials':str(folder),'no_window_schedules':0,'new_independent_evaluation':False,
        'extra_utility_claim':'No model can exceed an exact deterministic optimiser on the same fully specified lexicographic objective; human usefulness is a separate unmeasured endpoint.'})

if __name__=='__main__':asyncio.run(execute())
