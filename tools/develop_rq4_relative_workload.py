"""One development contrast for the grounded ordinal workload cue."""

import os
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.analysis.grounded import validate_output
from backend.analysis.research_ranking import ranked_options
from backend.reconstruction.models import digest
from backend.research.relative_workload_ranker import PROMPT, RelativeWorkloadRanker
from tools.develop_rq4_window_candidates import DETAIL, MODEL_BINDING, OUTPUT
from tools.rq23_development_inputs import ROOT, read, ref, save, sha


def main():
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    prior_path = OUTPUT / 'rq4_window_results.json'
    prior = read(prior_path)
    rows = prior['schedules']
    if prior['scope'] != 'DEVELOPMENT_ONLY' or len(rows) != 20 or not all(
        row['eligible'] and row['day_diversified']['global_best_present'] for row in rows
    ):
        raise ValueError('EXPECTED_BOUND_DEVELOPMENT_COHORT_CHANGED')
    model = read(MODEL_BINDING)
    for file in model['files']:
        if sha(Path(model['path']) / file['name']) != file['sha256']:
            raise ValueError('LOCAL_MODEL_BINDING_CHANGED')
    cases = [(row, DETAIL / f"{row['page']}.json") for row in rows]
    protocol = OUTPUT / 'rq4_relative_workload_protocol.json'
    save(protocol, {
        'formal_release': False, 'scope': 'EXACT_REUSED_20_DEVELOPMENT_SHORTLISTS',
        'prompt': PROMPT, 'model': ref(MODEL_BINDING),
        'main_change': 'Give per-option ordinal workload evidence. The verified context, cap and actual shortlist stay fixed. All options remain available to model selection.',
        'inputs': [ref(prior_path), *(ref(path) for _, path in cases)],
        'code': [ref(Path(__file__)), ref(ROOT / 'backend/research/relative_workload_ranker.py')],
    })
    provider = RelativeWorkloadRanker(model['path'])
    provider.load()
    results = []
    for previous, path in cases:
        old = read(path)['day_diversified']
        payload = old['payload']
        options = ranked_options(payload)
        best = min(w['scheduled_minutes'] for w in options)
        optimal = {w['window_id'] for w in options if w['scheduled_minutes'] == best}
        before = monotonic()
        try:
            raw = provider.complete_sync(payload)
            checked = validate_output(raw, payload)
            wins = [window['window_id'] in optimal for window in checked['recommendations']]
            result = {'status': 'VALIDATED', 'minimum_load_choice': bool(wins) and all(wins),
                      'fact_copy_verified': digest(checked['claims']) == digest(payload['facts']),
                      'recommendations': len(wins)}
            save(DETAIL / 'relative_workload' / path.name, {
                'shortlist_source': ref(path), 'output': checked,
                'trace': provider.last_trace, 'result': result,
            })
        except (ValueError, RuntimeError, TimeoutError) as error:
            result = {'status': 'FAILED', 'minimum_load_choice': False,
                      'error': type(error).__name__, 'recommendations': 0}
        results.append({'page': previous['page'], **result, 'seconds': monotonic() - before,
                        'old_minimum_load_choice': old['optimal_in_full_list']})
        print(previous['page'], result['status'], result['minimum_load_choice'], flush=True)
    save(OUTPUT / 'rq4_relative_workload_results.json', {
        'scope': 'DEVELOPMENT_ONLY', 'protocol': ref(protocol), 'formal_release': False,
        'external_calls': 0, 'human_ratings': 0, 'all_cases': results,
        'limitation': 'The ordinal cue encodes deterministic workload arithmetic. This comparison does not measure human usefulness or a model advantage over exact deterministic ranking.',
    })


if __name__ == '__main__':
    main()
