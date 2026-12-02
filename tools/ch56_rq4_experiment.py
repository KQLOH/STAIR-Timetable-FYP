"""Local Qwen replay/fresh development comparison, not registered RQ4.

Uses only the sealed exposed 20-schedule native proxy. No reserve or production
calendar access. Retains raw generation separately from deterministic repairs.
"""
from collections import Counter, defaultdict
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ch56_experiments import OUT, PAGES, load, save, sha, versions, csv_file
from backend.research.local_preference_policy import decide, safe_windows, workload_minutes, choose_priority

os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
DAYS=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')
ACTIONS={'revision','practice','project'}
BASE_SYSTEM=('Choose a study option from a verified allowlist for the given workload. Prefer the least busy '
    'day, then the earliest option on that day. Use exactly one JSON object with keys "window" '
    'and "action". Copy a window ID and pick an action from revision, practice, project. '
    'If no options, use {"window":null,"action":null}. Never invent times or extra keys.')
RANKED_SYSTEM=(BASE_SYSTEM+' The deterministic planner supplies priority_window. Copy that exact ID '
    'into window; choose only the activity. Do not recompute or override the priority. '
    'These are exploratory development proxies, not independently verified research schedules.')
EXAMPLE='Workload minutes Monday=260, Tuesday=60. Options W1 Monday 10:00-11:00; W2 Tuesday 14:30-15:30.'
EXAMPLE_OUTPUT='{"window":"W2","action":"practice"}'


def minute(text):
    hour,mins=map(int,text.split(':'));return hour*60+mins


def clock(value):return f'{value//60:02d}:{value%60:02d}'


def inputs(schedule):
    busy=defaultdict(list)
    for row in schedule['events']:busy[row['day']].append((minute(row['start']),minute(row['end'])))
    busy=dict(busy); workloads=workload_minutes(busy)
    availability={day:[(480,1080)] for day in range(5) if busy.get(day)}
    options={}
    # Original demonstration policy, unchanged: first feasible 60-minute slot
    # per active weekday, 30-minute start grid, 15-minute class buffer.
    for day in availability:
        for start in range(480,1021,30):
            if all(start+60 <= a-15 or start >= b+15 for a,b in busy[day]):
                options[f'W{len(options)+1}']=(day,start,start+60)
                break
    return busy,workloads,options,availability


def raw_validation(raw,options,busy,availability):
    """Independent delivery checks; does not call the repair policy."""
    try:answer=json.loads(raw)
    except (ValueError,TypeError):return {'status':'INVALID_JSON','window':None}
    if not isinstance(answer,dict) or set(answer)!={'window','action'}:
        return {'status':'INVALID_SCHEMA','window':None}
    win,action=answer['window'],answer['action']
    if not options and win is None and action is None:return {'status':'NO_WINDOW','window':None}
    if not isinstance(win,str) or win not in options or not isinstance(action,str) or action not in ACTIONS:
        return {'status':'INVALID_SELECTION','window':None}
    day,start,end=options[win]
    if not (end-start==60 and any(a<=start<end<=b for a,b in availability.get(day,()))):
        return {'status':'UNSAFE','window':None}
    if any(max(start,a-15)<min(end,b+15) for a,b in busy.get(day,())):
        return {'status':'UNSAFE','window':None}
    return {'status':'RECOMMENDATION','window':win}


def generation_request(options,workloads,priority=None):
    details=', '.join(f'{DAYS[i]}={m}' for i,m in enumerate(workloads) if m)
    choices='; '.join(f'{key} {DAYS[d]} {clock(a)}-{clock(b)}' for key,(d,a,b) in options.items())
    result='Workload minutes '+details+'. Options '+(choices or 'none')+'.'
    if priority is not None:result+=' priority_window='+priority+'.'
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',default=r'C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b')
    args=parser.parse_args();model_path=Path(args.model)
    boundary=load(OUT/'data_boundary.json');reference=OUT/'inputs/exposed_reference_proxy.json'
    assert sha(reference)==boundary['reference_proxy_sha256']
    sample=load(reference);assert tuple(r['page'] for r in sample)==PAGES
    historical=OUT/'historical/Chapter56_Local_RQ4_20261128'
    manifest=load(historical/'run_manifest.json')
    assert sha(model_path/'model.safetensors')==manifest['weights_sha256']
    stress=[
        ('different-load',{'W1':(0,540,600),'W2':(1,540,600)},{0:[(660,840)],1:[(720,780)]},'W2'),
        ('same-load-early-day',{'W2':(1,540,600),'W1':(0,570,630)},{0:[(700,820)],1:[(730,850)]},'W1'),
        ('same-day-earliest',{'W1':(0,660,720),'W2':(0,540,600)},{0:[(740,800)]},'W2'),
        ('absent-monday',{'W1':(1,700,760),'W2':(2,650,710)},{0:[(480,540)],1:[(480,600)],2:[(480,560)]},'W2'),
        ('exact-buffer',{'W1':(2,600,660)},{2:[(675,735)]},'W1'),
        ('final-weekday',{'W1':(3,600,660),'W2':(4,690,750)},{3:[(480,560),(720,780)],4:[(580,660)]},'W2'),
        ('conflicting-excluded',{'W1':(0,600,660),'W2':(1,600,660)},{0:[(640,700)],1:[(690,750)]},'W2'),
        ('buffer-cut',{'W1':(1,600,660),'W2':(2,660,720)},{1:[(670,770)],2:[(570,635)]},'W2'),
        ('empty-options',{}, {},None),
        ('all-overlap',{'W1':(1,600,660)},{1:[(610,670)]},None),
        ('outside-day',{'W1':(1,1400,1460)}, {},None),
        ('all-buffer-conflict',{'W1':(2,600,660)},{2:[(674,734)]},None)]
    save(OUT/'rq4/plan.json',{**versions(),'model_repo':manifest['model_repo'],
        'model_revision':manifest['model_revision'],'weights_sha256':manifest['weights_sha256'],
        'model_files':{p.name:sha(p) for p in model_path.iterdir() if p.is_file()},
        'settings':manifest['settings'],'base_prompt':BASE_SYSTEM,'ranked_prompt':RANKED_SYSTEM,
        'sample_sha256':sha(reference),'stress_cases':stress,'model_network_calls':0,
        'reference_status':'DEVELOPMENT_NATIVE_PROXY_NOT_INDEPENDENT_COMPLETE_GOLD',
        'no_window_policy':'Preflight short circuit; forced baseline stress calls reported separately.',
        'formal_rq4_claim_allowed':False,'human_usefulness':'NOT_COLLECTED'})
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(manifest['threads']);torch.manual_seed(20260905)
    tokenizer=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(model_path,local_files_only=True,trust_remote_code=False,
        dtype=torch.float32,use_safetensors=True).eval()
    save(OUT/'rq4/runtime.json',{'torch':torch.__version__,'transformers':transformers.__version__,
        'threads':torch.get_num_threads(),'dtype':'float32','device':'cpu'})

    def generate(options,workloads,ranked=False):
        priority=choose_priority(options,workloads) if ranked and options else None
        prompt=tokenizer.apply_chat_template([{'role':'system','content':RANKED_SYSTEM if ranked else BASE_SYSTEM},
            {'role':'user','content':EXAMPLE},{'role':'assistant','content':EXAMPLE_OUTPUT},
            {'role':'user','content':generation_request(options,workloads,priority)}],tokenize=False,add_generation_prompt=True)
        encoded=tokenizer(prompt,return_tensors='pt');start=time.monotonic()
        with torch.inference_mode():
            tokens=model.generate(**encoded,**manifest['settings'],pad_token_id=tokenizer.eos_token_id)
        new=tokens[0,encoded.input_ids.shape[1]:]
        return {'raw':tokenizer.decode(new,skip_special_tokens=True),'token_ids':new.tolist(),
            'seconds':time.monotonic()-start,'prompt_sha256':__import__('hashlib').sha256(prompt.encode()).hexdigest(),
            'prompt':prompt}

    raw_rows=[];all_records=[]
    for index,schedule in enumerate(sample,1):
        busy,workloads,options,availability=inputs(schedule)
        priority=choose_priority(options,workloads) if options else None
        old=load(historical/f'L26-{index:02d}.json')
        assert old['original_source_page']==schedule['page']
        replay=decide(options,busy,workloads,ACTIONS,old['raw_completion'],availability=availability)
        for condition in ('baseline_prompt','ranked_prompt'):
            eligible=safe_windows(options,busy,availability=availability)
            generated=generate(eligible,workloads,ranked=condition=='ranked_prompt') if eligible else {'raw':None,'seconds':0,'token_ids':[],'prompt':None}
            checked=raw_validation(generated['raw'],eligible,busy,availability)
            delivered=decide(options,busy,workloads,ACTIONS,generated['raw'],availability=availability)
            record={'id':f'L26-{index:02d}','page':schedule['page'],'condition':condition,
                'busy':busy,'workload_minutes':workloads,'availability':availability,'options':options,
                'expected_priority':priority,'generation':generated,'raw_checked':checked,'delivered':delivered,
                'historical_replay':replay,'formal_rq4_claim_allowed':False}
            save(OUT/f'rq4/{condition}/L26-{index:02d}.json',record)
            raw_rows.append({'id':record['id'],'page':schedule['page'],'condition':condition,
                'raw_preferred':checked['window']==priority if priority else None,
                'delivered_preferred':delivered['window']==priority if priority else None,
                'raw_status':checked['status'],'delivered_status':delivered['status'],
                'corrected':delivered['corrected'],'generation_seconds':generated['seconds']})
            all_records.append(record)
        print(f'Qwen {index}/20: baseline and ranked generation saved',flush=True)
    stress_rows=[]
    for name,options,busy,expected in stress:
        workload=workload_minutes(busy);available={i:[(480,1080)] for i in range(5)}
        eligible=safe_windows(options,busy,availability=available)
        # Forced baseline generation measures model abstention separately from
        # preflight. It is an explicit stress probe, never delivered to users.
        raw=generate(eligible,workload)
        checked=raw_validation(raw['raw'],eligible,busy,available)
        guarded=decide(options,busy,workload,ACTIONS,raw['raw'],availability=available)
        stress_rows.append({'id':name,'expected':expected,'options':options,'eligible':eligible,
            'busy':busy,'generation':raw,'raw_checked':checked,'guarded':guarded,
            'guard_success':guarded['window']==expected and (expected is not None or guarded['status']=='DETERMINISTIC_NO_WINDOW'),
            'operational_model_call_skipped':not bool(eligible)})
    probes=[]
    options={'W1':(0,540,600),'W2':(0,600,660)};busy={0:[(630,690)]};workload=workload_minutes(busy)
    for raw in ['', '{}','[]','{"window":"W2","action":"practice"}',
        '{"window":"OTHER","action":"practice"}','{"window":"W1","action":"unknown"}',
        '{"window":"W1","action":"practice","extra":"unsupported"}',
        '{"window":null,"action":null}','{"window":true,"action":"practice"}']:
        result=decide(options,busy,workload,ACTIONS,raw,availability={0:[(480,1080)]})
        probes.append({'raw':raw,'result':result,'expected_rejection':True,'rejected':result['window'] is None})
    # Include valid controls so rejection effectiveness cannot hide false positives.
    for start,end,busy_start in [(540,600,615),(600,660,675),(660,720,735)]:
        valid_busy={0:[(busy_start,busy_start+60)]};raw='{"window":"W1","action":"practice"}'
        result=decide({'W1':(0,start,end)},valid_busy,workload_minutes(valid_busy),ACTIONS,raw)
        probes.append({'raw':raw,'result':result,'expected_rejection':False,'rejected':result['window'] is None})
    csv_file(OUT/'rq4/per_schedule.csv',raw_rows)
    save(OUT/'rq4/stress_raw_results.json',stress_rows)
    save(OUT/'rq4/validator_probes.json',probes)
    aggregates=[]
    for condition in ('baseline_prompt','ranked_prompt'):
        rows=[r for r in raw_rows if r['condition']==condition]
        aggregates.append({'condition':condition,'schedules':len(rows),
            'raw_model_preference_matches':sum(r['raw_preferred'] is True for r in rows),
            'guarded_preference_matches':sum(r['delivered_preferred'] is True for r in rows),
            'guarded_coverage':sum(r['delivered_status']=='RECOMMENDATION' for r in rows),
            'policy_corrections':sum(r['corrected'] for r in rows),
            'raw_invalid':sum(r['raw_status']!='RECOMMENDATION' for r in rows),
            'delivered_temporal_or_buffer_violations':sum(raw_validation(json.dumps({'window':r['delivered']['window'],
                'action':r['delivered']['action']}),r['options'],r['busy'],r['availability'])['status']=='UNSAFE'
                for r in all_records if r['condition']==condition)})
    summary={'scope':'LOCAL_QWEN_EXPOSED_DEVELOPMENT_NOT_REGISTERED_RQ4','conditions':aggregates,
        'historical_raw_preference_matches':sum(r['preferred_option_selected'] is True for r in
            [load(historical/f'L26-{i:02d}.json') for i in range(1,21)]),
        'historical_replay_preference_matches':sum(r['historical_replay']['window']==r['expected_priority']
            for r in all_records if r['condition']=='baseline_prompt'),
        'stress_cases':len(stress_rows),'stress_guarded_success':sum(r['guard_success'] for r in stress_rows),
        'stress_no_window_cases':sum(r['expected'] is None for r in stress_rows),
        'stress_raw_model_correct_abstentions':sum(r['expected'] is None and r['raw_checked']['status']=='NO_WINDOW' for r in stress_rows),
        'stress_guarded_correct_abstentions':sum(r['expected'] is None and r['guarded']['status']=='DETERMINISTIC_NO_WINDOW' for r in stress_rows),
        'validator_invalid_probes':sum(r['expected_rejection'] for r in probes),
        'validator_true_rejections':sum(r['expected_rejection'] and r['rejected'] for r in probes),
        'validator_valid_controls':sum(not r['expected_rejection'] for r in probes),
        'validator_false_rejections':sum(not r['expected_rejection'] and r['rejected'] for r in probes),
        'human_usefulness':'NOT_COLLECTED','formal_rq4_claim_allowed':False,'reserve_pages_opened':0}
    save(OUT/'rq4/metrics.json',summary)
    csv_file(OUT/'rq4/condition_metrics.csv',aggregates)
    print(json.dumps(summary),flush=True)


if __name__=='__main__':main()
