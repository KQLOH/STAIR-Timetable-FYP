"""Execute one frozen hybrid experiment and reuse matched safety evidence."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase4 import OUT,PRIVATE,P2,P3,P3PRIVATE,read,save,sha,ref,check


def csvsave(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def context():
    """Invented source geometry, distinct optimal windows for all five policies."""
    return {'scope':{'start':'2026-05-04','end':'2026-05-05','timezone':'Asia/Kuala_Lumpur'},'facts':[],
        'busy_intervals':[{'start':'2026-05-04T09:00:00+08:00','end':'2026-05-04T10:00:00+08:00'},
                          {'start':'2026-05-04T15:00:00+08:00','end':'2026-05-04T18:00:00+08:00'},
                          {'start':'2026-05-05T12:00:00+08:00','end':'2026-05-05T13:00:00+08:00'}],
        'availability_intervals':[{'start':f'2026-05-{day}T07:00:00+08:00','end':f'2026-05-{day}T21:00:00+08:00'} for day in ('04','05')],
        'allowed_windows':[{'window_id':wid,'start':f'2026-05-{day}T{start}:00+08:00','end':f'2026-05-{day}T{end}:00+08:00'}
            for wid,day,start,end in [('W0','04','07:30','08:30'),('W1','04','11:00','12:00'),('W2','05','09:00','10:00'),
                                      ('W3','05','16:00','17:00'),('W4','04','19:00','20:00')]],
        'buffer_minutes':10,'term_bounds':None}


def safety():
    from backend.research.safety_attribution import matched_headroom
    pages=read(P3/'recovery_results_v2.json')['pages'];results=[]
    cached=read(P2/'crosscheck_results.json')['calendar']
    for state in ('empty','existing_correct'):
        a=[next(c for c in p['calendar'] if c['state']==state and c['policy']=='forced_intent') for p in pages]
        b=[next(c for c in p['calendar'] if c['state']==state and c['policy']=='selective') for p in pages]
        original=[read(ROOT/f'data/private_review/Advanced_Research_20261130/calendar/{p["page"]}_{state}_B4_full.json') for p in pages]
        oldselect=[next(r for r in cached if r['page']==p['page'] and r['state']==state) for p in pages]
        for contrast,left,right in [('selectivity_given_recovery',a,b),('selectivity_without_recovery',original,oldselect),
                                    ('recovery_given_selectivity',oldselect,b),('combined_against_original',original,b)]:
            results.append({'state':state,'contrast':contrast,**matched_headroom(left,right)})
    save(OUT/'safety_attribution.json',{'kind':'CACHED_MATCHED_EXECUTIONS_REUSED_NOT_NEW_EXPERIMENTS','results':results,
        'new_uncertainty_injected':False,'mandatory_guards_preserved':True,'conclusion':'Residual selective harm headroom is zero after successful recovery; this frame cannot establish strict incremental abstention benefit.'})


def claims():
    from backend.reconstruction.models import digest
    source=P3PRIVATE/'Claim_Review_Proposals.csv'
    originals=list(csv.DictReader(source.open(encoding='utf-8')));grouped=defaultdict(list)
    for index,row in enumerate(originals):
        # Equal values across DIFFERENT cases are deliberately not merged.
        payload=read(P3PRIVATE/'cohort'/f'{row["case_id"]}.json')['payload_digest']
        key=digest([row['case_id'],payload,row['source_reference'],row['source_sha256'],row['semantic_type'],json.loads(row['value'])])
        grouped[key].append((index,row))
    unique=[];occurrences=[]
    for key,items in sorted(grouped.items()):
        row=items[0][1];suggestions={item['suggested_label'] for _,item in items}
        unique.append({'review_unit_id':key,'case_id':row['case_id'],'semantic_type':row['semantic_type'],'value':row['value'],
            'source_reference':row['source_reference'],'source_sha256':row['source_sha256'],
            'input_payload_digest':read(P3PRIVATE/'cohort'/f'{row["case_id"]}.json')['payload_digest'],
            'suggested_label':next(iter(suggestions)) if len(suggestions)==1 else 'DISCREPANCY_REQUIRES_ADJUDICATION',
            'occurrences':len(items),'conditions':','.join(sorted({r['condition'] for _,r in items})),
            'actual_label':'','actual_checker':'','actual_review_date':'','adjudication':''})
        for index,original in items:
            occurrences.append({'review_unit_id':key,'original_csv_row':index+2,'case_id':original['case_id'],
                'condition':original['condition'],'original_unit_id':original['unit_id'],'source_csv_sha256':sha(source)})
    folder=PRIVATE/'Claim_Review'
    csvsave(folder/'Unique_Claim_Review.csv',unique);csvsave(folder/'Occurrence_Map.csv',occurrences)
    save(OUT/'claim_consolidation.json',{'original':ref(source),'original_occurrences':len(originals),'unique_context_bound_units':len(unique),
        'reduction':1-len(unique)/len(originals),'occurrence_map_rows':len(occurrences),'actual_independent_reviews':0,
        'rule':'Same case, identical input payload, source path/hash, semantic type and value only; all condition occurrences retained. Do not transfer one judgement to changed context/output semantics.',
        'files':[ref(folder/'Unique_Claim_Review.csv'),ref(folder/'Occurrence_Map.csv')],
        'review_process':'An eligible actual checker judges each unique unit against the source, with discrepancies adjudicated. Expand the judgement to all mapped occurrences only after actual checking. Occurrence-weighted FC and per-schedule critical failures remain computed separately; do not use unique-unit denominators to inflate FC.'})


def run():
    check();safety();claims()
    from backend.analysis.batched_ranking import BatchedRankingProvider
    from backend.analysis.hybrid_preference import NeuralPreferenceInterpreter,rule_intent,optimise,deliver
    from backend.analysis.grounded import validate_output
    cases=read(PRIVATE/'preference_cases.json')['cases'];payload=context();save(PRIVATE/'constructed_context.json',payload)
    model=read(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json')
    # Exact weight manifest reused; stable path/model checks from the completed
    # Phase3 run remain valid. No model is trained or fetched in this experiment.
    p=BatchedRankingProvider(model['path']);t=time.monotonic();p.load();cold=time.monotonic()-t
    interpreter=NeuralPreferenceInterpreter(p);results=[]
    for case in cases:
        expected=case['expected_intent'];reference=optimise(payload,expected) if expected!='UNKNOWN' else None
        baseline=rule_intent(case['text'])
        for order in ('forward','reverse'):
            t=time.monotonic()
            try:
                proposal=interpreter.propose(case['text'],reverse=order=='reverse');chosen=proposal['intent']
                selection=optimise(payload,chosen) if chosen!='UNKNOWN' else None
                window=selection['raw']['recommendations'][0]['window_id'] if selection else None
                result={'proposal':proposal,'window_id':window,'status':'PROPOSED',
                    'intent_correct':chosen==expected,'window_or_clarification_correct':
                    chosen=='UNKNOWN' if reference is None else window in reference['optimal_window_ids'],
                    'requires_actual_confirmation':deliver(payload,proposal)['status']!='VALIDATED',
                    'optimiser_and_validator_passed':selection is not None,'model_error':None}
            except Exception as error:
                result={'status':'MODEL_FAILURE','model_error':type(error).__name__,'intent_correct':False,
                    'window_or_clarification_correct':False,'requires_actual_confirmation':True,'optimiser_and_validator_passed':False}
            record={'case_id':case['id'],'text':case['text'],'expected_intent':expected,'order':order,
                'rule_intent':baseline,'rule_correct':baseline==expected,'seconds':time.monotonic()-t,**result}
            save(PRIVATE/'hybrid'/f'{case["id"]}_{order}.json',record);results.append(record)
        print('actual hybrid interpretation',case['id'],flush=True)
    # Availability-only inputs bypass semantic inference entirely. This is
    # deterministic exact scheduling, NOT20 new successful neural decisions.
    availability=[]
    for path in sorted((P3PRIVATE/'cohort').glob('M*.json')):
        old=read(path);answer=optimise(old['payload'],'LIGHTEST_EARLY');validate_output(answer['raw'],old['payload'])
        selected=answer['raw']['recommendations'][0]['window_id']
        availability.append({'case_id':old['masked_id'],'validated':True,'policy_optimal':selected in old['optimal_option_ids'],
                             'model_calls':0,'interpretation':'Availability only; exact objective, no AI added-value claim'})
    save(OUT/'hybrid_results.json',{'classification':'CONSTRUCTED_DEVELOPMENT_16_UTTERANCES_TWO_ORDERS_NOT_HUMAN_STUDY',
        'cases':results,'cold_load_seconds':cold,'availability_only':availability,'actual_human_ratings':0,
        'new_independent_inference':False,'model_calls':len(results),'calendar_writes':0,'external_calls':0,
        'limit':'No prompt optimisation after this run; neither synthetic intent labels nor safe rendering establish human usefulness.'})

if __name__=='__main__':run()
