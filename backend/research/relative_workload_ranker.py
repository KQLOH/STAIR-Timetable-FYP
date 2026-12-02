"""Local development ranker that exposes workload order as a source-derived cue."""

import json
from time import monotonic

from backend.analysis.batched_ranking import BatchedRankingProvider
from backend.analysis.research_ranking import ranked_options, render


PROMPT = (
    'Answer Yes or No for this safe study window. Answer Yes exactly when '
    'the preference is acceptable and workload position is FIRST. '
    'FIRST means the least scheduled minutes among acceptable options. Otherwise answer No.'
)


class RelativeWorkloadRanker(BatchedRankingProvider):
    """Keep every allowed option and let the model score it using ordinal evidence."""

    def complete_sync(self, payload):
        options = ranked_options(payload)
        if not options:
            return super().complete_sync(payload)
        if not self.ready():
            raise RuntimeError('LOCAL_MODEL_NOT_WARMED')

        preference_required = any(option['preferred'] for option in options)
        best = min(option['scheduled_minutes'] for option in options
                   if option['preferred'] or not preference_required)
        prompts = []
        for option in options:
            context = {
                'window': {key: option[key] for key in ('start', 'end')},
                'preference_acceptable': option['preferred'] or not preference_required,
                'workload_position': 'FIRST' if option['scheduled_minutes'] == best else 'OTHER',
            }
            messages = [{'role': 'system', 'content': PROMPT},
                        {'role': 'user', 'content': json.dumps(context, separators=(',', ':'))}]
            prompts.append(self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True))

        import torch
        before = monotonic()
        yes, no = (self.tokenizer.encode(text, add_special_tokens=False) for text in ('Yes', 'No'))
        if len(yes) != 1 or len(no) != 1 or self.tokenizer.pad_token_id is None:
            raise ValueError('LOCAL_YES_NO_TOKENIZATION')
        encoded = self.tokenizer(prompts, return_tensors='pt', padding=True, add_special_tokens=False)
        with torch.inference_mode():
            logits = self.model(**encoded, logits_to_keep=1).logits[:, -1]
            scores = (logits[:, yes[0]] - logits[:, no[0]]).tolist()
        elapsed = monotonic() - before
        if elapsed > self.timeout_seconds:
            raise TimeoutError('BATCH_RANKING_DEADLINE')
        selected = min(range(len(scores)), key=lambda i: (-scores[i], options[i]['window_id']))
        self.last_trace = {'model_calls': 1, 'seconds': elapsed, 'scores': scores,
                           'all_allowed_options_scored': len(scores), 'execution_location': 'LOCAL'}
        return render(payload, options[selected]['window_id'])
