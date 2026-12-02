"""Opt-in local, constrained-choice grounded provider; not frozen P1-A-v1.

The model ranks supplied windows in one forward pass. JSON and factual claims
are rendered locally, and the unchanged temporal/factual validator is mandatory.
No claim of free-text generation or human usefulness follows from this wrapper.
"""
from copy import deepcopy
from pathlib import Path
import asyncio
import json
import time
from datetime import datetime,date,time as daytime,timedelta,timezone
from zoneinfo import ZoneInfo
from backend.analysis.grounded import validate_output

VERSION='local-constrained-choice-v2'
PROMPT='Choose the best study window among the supplied options. Answer with its single letter only.'

def feasible_slot_exists(payload):
    from backend.analysis.service import SETTINGS
    zone=ZoneInfo(payload['scope']['timezone'])
    lower=datetime.combine(date.fromisoformat(payload['scope']['start']),daytime.min,zone).astimezone(timezone.utc)
    upper=datetime.combine(date.fromisoformat(payload['scope']['end'])+timedelta(days=1),daytime.min,zone).astimezone(timezone.utc)
    def bounds(row):
        a,b=(datetime.fromisoformat(row[k]) for k in ('start','end'))
        if a.tzinfo is None or b.tzinfo is None or a>=b:raise ValueError('INVALID_FEASIBILITY_CONTEXT')
        return a.astimezone(timezone.utc),b.astimezone(timezone.utc)
    busy=[bounds(row) for row in payload['busy_intervals']];buffer=timedelta(minutes=payload['buffer_minutes'])
    slot=timedelta(minutes=SETTINGS['slot_minutes']);grid=SETTINGS['grid_minutes']*60;operations=0
    for row in payload['availability_intervals']:
        a,b=bounds(row);a=max(a,lower);b=min(b,upper)
        epoch=a.timestamp();start=datetime.fromtimestamp(((int(epoch)+grid-1)//grid)*grid,timezone.utc)
        while start+slot<=b:
            operations+=1
            if operations>100000:raise ValueError('FEASIBILITY_OPERATION_CAP')
            if not any(max(start,c-buffer)<min(start+slot,d+buffer) for c,d in busy):return True
            start+=timedelta(seconds=grid)
    return False

class LocalChoiceProvider:
    execution_location='LOCAL'
    def __init__(self,model_path,*,timeout_seconds=30):
        self.path=Path(model_path);self.timeout_seconds=timeout_seconds
        self.model=None;self.tokenizer=None;self.last_trace=None
    def ready(self):return self.path.is_dir()
    def load(self):
        if self.model is not None:return
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
        torch.set_num_threads(2)
        self.tokenizer=AutoTokenizer.from_pretrained(self.path,local_files_only=True)
        self.model=AutoModelForCausalLM.from_pretrained(self.path,local_files_only=True,dtype=torch.float32).eval()
    def complete_sync(self,payload):
        start=time.monotonic();windows=payload['allowed_windows'][:12]
        if not windows:
            if feasible_slot_exists(payload):raise ValueError('EMPTY_ALLOWLIST_WITH_FEASIBLE_SOURCE_SLOT')
            raw={'claims':[],'recommendations':[],'no_window':True}
            validate_output(raw,payload)
            self.last_trace={'version':VERSION,'model_calls':0,'reason':'PROVEN_EMPTY_FEASIBLE_SET'}
            return raw
        # Before the model sees anything, reject a corrupt/stale feasible set.
        for w in windows:
            validate_output({'claims':[],'recommendations':[{'window_id':w['window_id'],'activity':'STUDY'}],'no_window':False},payload)
        self.load()
        load_seconds=time.monotonic()-start
        start=time.monotonic()  # Original benchmark also warms the model first.
        import torch
        labels=[chr(65+i) for i in range(len(windows))]
        options=[{'choice':label,'start':w['start'],'end':w['end']} for label,w in zip(labels,windows)]
        summary=[f for f in payload['facts'] if f.get('type') in {'hours_by_day','tied_lightest_active_days','normalized_session_count'}]
        messages=[{'role':'system','content':PROMPT},{'role':'user','content':json.dumps({'options':options,'scope':payload['scope'],'workload':summary},separators=(',',':'))}]
        encoded=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors='pt',return_dict=True)
        # Tokenizer contract is checked instead of silently substituting tokens.
        ids=[self.tokenizer.encode(label,add_special_tokens=False) for label in labels]
        if any(len(row)!=1 for row in ids):raise ValueError('CHOICE_TOKENIZATION_NOT_SINGLE_TOKEN')
        with torch.inference_mode():logits=self.model(**encoded,logits_to_keep=1).logits[0,-1]
        choice=max(range(len(ids)),key=lambda i:(float(logits[ids[i][0]]),-i))
        if time.monotonic()-start>self.timeout_seconds:raise TimeoutError('TOTAL_DEADLINE_EXCEEDED')
        raw={'claims':[{'fact_id':f['fact_id'],'value':deepcopy(f['value'])} for f in payload['facts']],
            'recommendations':[{'window_id':windows[choice]['window_id'],'activity':'STUDY'}],'no_window':False}
        validate_output(raw,payload)
        self.last_trace={'version':VERSION,'model_calls':1,'input_tokens':encoded['input_ids'].shape[1],
            'chosen_option':labels[choice],'elapsed_seconds':time.monotonic()-start,
            'cold_load_seconds_separate':load_seconds,
            'structured_output':'DETERMINISTIC_RENDERING_OF_CONSTRAINED_MODEL_CHOICE','novel_model_factual_prose':False}
        return raw
    async def complete(self,payload):
        # GroundedAnalyser owns the outer deadline and safe facts-only fallback.
        return await asyncio.to_thread(self.complete_sync,payload)
