"""Opt-in batched local ranking. Same validator and no calendar authority."""
import json,time
from backend.analysis.research_ranking import ResearchRankingProvider, ranked_options, render

class BatchedRankingProvider(ResearchRankingProvider):
    def __init__(self,model_path,*,timeout_seconds=30,preference_packet=True,batch_mode=True):
        super().__init__(model_path,timeout_seconds=timeout_seconds)
        self.preference_packet=preference_packet
        self.batch_mode=batch_mode

    def load(self):
        super().load()
        self.tokenizer.padding_side='left'

    def ready(self):
        # Readiness includes prewarming, not just existence of a weights folder.
        return self.model is not None and self.tokenizer is not None

    def complete_sync(self,payload):
        if not payload['allowed_windows']:
            return super().complete_sync(payload)
        if not self.ready():raise RuntimeError('LOCAL_MODEL_NOT_WARMED')
        options=ranked_options(payload)
        pool=[w for w in options if w['preferred']] or options
        minimum=min(w['scheduled_minutes'] for w in pool)
        prompts=[]
        for window in options:
            content={'candidate':{k:window[k] for k in ('start','end')},
                'within_explicit_preference':window['preferred'],'preferred_candidates_exist':any(w['preferred'] for w in options),
                'day_scheduled_minutes':window['scheduled_minutes'],'minimum_minutes_among_preferred_candidates':minimum}
            messages=[{'role':'system','content':'Answer Yes or No. A good study window respects the explicit preference when possible, then minimises scheduled minutes among those preferred candidates.'},
                      {'role':'user','content':json.dumps(content,separators=(',',':'))}]
            if not self.preference_packet:
                content={'start':window['start'],'end':window['end'],'preferred_intervals':payload.get('preferences',[]),
                    'day_scheduled_minutes':window['scheduled_minutes'],
                    'minimum_candidate_day_scheduled_minutes':min(w['scheduled_minutes'] for w in options)}
                messages=[{'role':'system','content':'Answer Yes or No. Is this study window within a preferred interval (if supplied) and on a day with the minimum scheduled minutes?'},
                    {'role':'user','content':json.dumps(content,separators=(',',':'))}]
            prompts.append(self.tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True))
        import torch
        start=time.monotonic()
        if self.tokenizer.pad_token_id is None:raise ValueError('BATCH_PAD_TOKEN_REQUIRED')
        # Left padding aligns real final tokens; retain only final logits to bound memory.
        yes,no=(self.tokenizer.encode(x,add_special_tokens=False) for x in ('Yes','No'))
        if len(yes)!=1 or len(no)!=1:raise ValueError('YES_NO_TOKENIZATION')
        scores=[]
        for block in ([prompts] if self.batch_mode else [[prompt] for prompt in prompts]):
            encoded=self.tokenizer(block,return_tensors='pt',padding=True,add_special_tokens=False)
            with torch.inference_mode():
                logits=self.model(**encoded,logits_to_keep=1).logits[:, -1]
                scores.extend((logits[:,yes[0]]-logits[:,no[0]]).tolist())
            if time.monotonic()-start>self.timeout_seconds:raise TimeoutError('BATCH_RANKING_DEADLINE')
        elapsed=time.monotonic()-start
        if elapsed>self.timeout_seconds:raise TimeoutError('BATCH_RANKING_DEADLINE')
        # No deterministic preference prefilter in this model condition; it must earn its result.
        chosen=min(range(len(options)),key=lambda i:(-scores[i],options[i]['window_id']))
        answer=render(payload,options[chosen]['window_id'])
        self.last_trace={'version':'batched-preference-pointwise-v1','model_calls':1 if self.batch_mode else len(options),
            'preference_packet':self.preference_packet,'batch_mode':self.batch_mode,'candidates':len(options),
            'scores':scores,'seconds':elapsed,'execution_location':'LOCAL','calendar_authority':False}
        return answer
