"""Opt-in development rankers. Original registered C1 and model stay unchanged.

Preferences are explicit experimental inputs, never inferred personal facts.
Model scores rank safe options; they cannot create times or grant authority.
"""
from copy import deepcopy
from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
import json,asyncio,time as clock
from backend.analysis.grounded import validate_output
from backend.analysis.local_choice import LocalChoiceProvider

def ranked_options(payload):
    windows=payload['allowed_windows']
    if len(windows)>12:raise ValueError('RANKING_WINDOW_CAP')
    zone=ZoneInfo(payload['scope']['timezone']);preferences=payload.get('preferences',[])
    if len(preferences)>7:raise ValueError('PREFERENCE_CAP')
    for p in preferences:
        a,b=(time.fromisoformat(p[k]) for k in ('start','end'))
        if a>=b or any(type(d) is not int or d not in range(1,8) for d in p.get('weekdays',range(1,8))):raise ValueError('INVALID_PREFERENCE')
    answer=[]
    for window in windows:
        validate_output({'claims':[],'recommendations':[{'window_id':window['window_id'],'activity':'STUDY'}],'no_window':False},payload)
        a,b=(datetime.fromisoformat(window[k]).astimezone(zone) for k in ('start','end'))
        preferred=not preferences or any(a.isoweekday() in p.get('weekdays',range(1,8)) and a.date()==b.date()
            and time.fromisoformat(p['start'])<=a.time() and b.time()<=time.fromisoformat(p['end']) for p in preferences)
        lower=datetime.combine(a.date(),time.min,zone);upper=lower+timedelta(days=1);intervals=[]
        for busy in payload['busy_intervals']:
            c,d=(datetime.fromisoformat(busy[k]) for k in ('start','end'));c=max(c,lower);d=min(d,upper)
            if c<d:intervals.append((c,d))
        merged=[]
        for c,d in sorted(intervals):
            if merged and c<=merged[-1][1]:merged[-1]=(merged[-1][0],max(d,merged[-1][1]))
            else:merged.append((c,d))
        minutes=sum((d-c).total_seconds()/60 for c,d in merged)
        answer.append({**window,'preferred':preferred,'scheduled_minutes':minutes})
    return answer

def render(payload,chosen):
    raw={'claims':[{'fact_id':f['fact_id'],'value':deepcopy(f['value'])} for f in payload['facts']],
        'recommendations':[{'window_id':chosen,'activity':'STUDY'}],'no_window':False}
    validate_output(raw,payload);return raw

def deterministic_choice(options):
    return min(options,key=lambda w:(not w['preferred'],w['scheduled_minutes'],w['start'],w['window_id']))['window_id']

class ResearchRankingProvider(LocalChoiceProvider):
    """Pointwise Yes/No log-odds avoids letter-position choice as the objective."""
    def complete_sync(self,payload):
        # The inherited async transport dispatches here. Returning the raw
        # ProviderOutput contract keeps the actual GroundedAnalyser on this
        # ranker, rather than accidentally falling back to letter-choice logits.
        result=self.complete_ranked(payload)
        self.last_trace={'version':'pointwise-window-research-v1','model_calls':len(result.get('scores',[])),
            'seconds':result.get('seconds',0),'execution_location':'LOCAL'}
        return result['pointwise']
    def complete_ranked(self,payload):
        options=ranked_options(payload)
        if not options:
            raw=LocalChoiceProvider.complete_sync(self,payload)
            return {'pointwise':raw,'hybrid':raw,'deterministic':raw,'scores':[],'seconds':0}
        self.load();start=clock.monotonic();import torch
        yes=self.tokenizer.encode('Yes',add_special_tokens=False);no=self.tokenizer.encode('No',add_special_tokens=False)
        if len(yes)!=1 or len(no)!=1:raise ValueError('YES_NO_TOKENIZATION')
        minimum=min(w['scheduled_minutes'] for w in options);scores=[]
        for w in options:
            content={'start':w['start'],'end':w['end'],'preferred_intervals':payload.get('preferences',[]),
                'day_scheduled_minutes':w['scheduled_minutes'],'minimum_candidate_day_scheduled_minutes':minimum}
            messages=[{'role':'system','content':'Answer Yes or No. Is this study window within a preferred interval (if supplied) and on a day with the minimum scheduled minutes?'},
                {'role':'user','content':json.dumps(content,separators=(',',':'))}]
            encoded=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors='pt',return_dict=True)
            with torch.inference_mode():logits=self.model(**encoded,logits_to_keep=1).logits[0,-1]
            scores.append(float(logits[yes[0]]-logits[no[0]]))
            if clock.monotonic()-start>self.timeout_seconds:raise TimeoutError('RANKING_DEADLINE')
        key=lambda i:(-scores[i],options[i]['window_id'])
        chosen=min(range(len(options)),key=key)
        pool=[i for i,w in enumerate(options) if w['preferred']] or list(range(len(options)))
        hybrid=min(pool,key=key)
        return {'pointwise':render(payload,options[chosen]['window_id']),'hybrid':render(payload,options[hybrid]['window_id']),
            'deterministic':render(payload,deterministic_choice(options)),'scores':scores,'seconds':clock.monotonic()-start,
            'candidate_ids':[w['window_id'] for w in options],'protocol':'POINTWISE_MODEL_LOG_ODDS; HYBRID_PREFILTER_IS_DETERMINISTIC'}
