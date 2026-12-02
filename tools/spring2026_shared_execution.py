"""Run one shared-OCR integration comparison on the already exposed pages."""
import argparse
from collections import Counter
import csv
import gzip
import importlib
import importlib.util
import json
from pathlib import Path
import sys
from time import perf_counter
from types import ModuleType

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models.event import CanonicalTimetable
from backend.reconstruction.models import development_settings
from backend.research.integrity import file_sha256
from backend.research.spring2026_evidence import shared_page_input, replay_shared_page

HANDOVER = ROOT/'outputs/Chapter56_Experiment_Handover'
FIELDS = ('day_of_week', 'start_time', 'end_time')
METHODS = ('B1', 'B2', 'P1')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matcher', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--private-raw', type=Path, required=True)
    args = parser.parse_args()
    if not args.private_raw.resolve().is_relative_to((ROOT/'data/private_review').resolve()):
        raise ValueError('Source-backed raw predictions belong in private custody')
    boundary = read(HANDOVER/'data_boundary.json')
    pinned = set(boundary['pages'])
    source = HANDOVER/'inputs/exposed_reference_proxy.json'
    assert file_sha256(source) == boundary['reference_proxy_sha256']
    reference = {row['page']: row['events'] for row in read(source)}
    assert len(pinned) == 20 and pinned == reference.keys()
    baseline_plan = read(HANDOVER/'baselines/plan.json')
    folder = HANDOVER/'baseline_implementations'
    for name in ('baseline_b1_v1.py', 'baseline_b2_axis_v2.py', 'chapter56_rules.py'):
        assert file_sha256(folder/name) == baseline_plan['files'][name]
    package = ModuleType('baselines')
    package.__path__ = [str(folder)]
    sys.modules['baselines'] = package
    b1 = importlib.import_module('baselines.baseline_b1_v1')
    b2 = importlib.import_module('baselines.baseline_b2_axis_v2')
    spec = importlib.util.spec_from_file_location('strict_fyp_matcher', args.matcher)
    matcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(matcher)
    cases = []
    with gzip.open(args.private_raw, 'xt', encoding='utf-8') as raw:
        for page in sorted(pinned):
            started = perf_counter()
            stored = read(HANDOVER/f'extraction/captures/page_{page:03d}.json')
            packet = CanonicalTimetable.model_validate(stored['packet'])
            frame = shared_page_input(packet, stored['sidecar']['pages'][0], page_id=f'page_{page:03d}', split='development',
                                      image_path=HANDOVER/f'inputs/page_{page:03d}.png')
            actual = replay_shared_page(frame, development_settings(), b1.predict, b2.predict)
            scope = {'page_id': page}
            refs = [{'id': f'{page}-ref-{idx}', 'scope': scope, 'fields': {key: {'state': 'PRESENT', 'value': value}
                     for key, value in zip(FIELDS, (event['day']+1, event['start'], event['end']))}}
                    for idx, event in enumerate(reference[page])]
            pred = {}
            for label in ('B1', 'B2'):
                pred[label] = [{'id': f'{label}-{idx}', 'scope': scope, 'invalid': row['status'] != 'EVENT',
                                'fields': {key: row['fields'][name]['value'] for key, name in
                                           zip(FIELDS, ('day', 'start_time', 'end_time')) if row['fields'][name]['state'] == 'PRESENT'}}
                               for idx, row in enumerate(actual[label]['records'])]
            reconstructed = actual['P1']['canonical_output']
            result = reconstructed['packet']['events'] if reconstructed else []
            pred['P1'] = [{'id': row['candidate_id'], 'scope': scope,
                          'fields': {field: row['revision']['content'][field] for field in FIELDS
                                     if row['revision']['content'][field] is not None}}
                          for row in result]
            for label in METHODS:
                score = matcher.evaluate(pred[label], refs, FIELDS, ())
                cases.append({'method': label, 'page': page, 'tp': score['exact_event']['tp'], 'fp': score['exact_event']['fp'],
                              'fn': score['exact_event']['fn'], 'raw_records': len(pred[label]),
                              'invalid': sum(p.get('invalid', False) for p in pred[label]),
                              'evidence_digest': frame['evidence_digest']})
                raw.write(json.dumps({'page': page, 'method': label, 'predictions': pred[label], 'metrics': score})+'\n')
            print(f'{page}: common evidence replays completed in {perf_counter()-started:.3f}s', flush=True)
    rng = np.random.Generator(np.random.PCG64(20260905))
    indices = rng.integers(0, 20, size=(10000, 20))
    aggregates, samples = {}, {}
    for method in METHODS:
        rows = [row for row in cases if row['method'] == method]
        counts = np.asarray([[row['tp'],row['fp'],row['fn']] for row in rows])
        tp, fp, fn = map(int, counts.sum(axis=0))
        aggregates[method] = {'tp': tp, 'fp': fp, 'fn': fn, 'recall': tp/(tp+fn),
                              'precision': tp/(tp+fp) if tp+fp else None, 'f1': 2*tp/(2*tp+fp+fn)}
        bt, bp, bn = counts[indices].sum(axis=1).T
        samples[method] = 2*bt/(2*bt+bp+bn)
    interval = {label: {'p1_minus_comparator_f1': aggregates['P1']['f1']-aggregates[label]['f1'],
                        'page_bootstrap_interval': np.quantile(samples['P1']-samples[label], [.025,.975]).tolist()}
                for label in ('B1', 'B2')}
    summary = {'scope':'EXPOSED DEVELOPMENT, SHARED SPARSE OCR, ONLY DAY AND CLOCK TRIPLET', 'pages':20,
               'reference_regions':sum(map(len,reference.values())), 'counts': aggregates, 'paired_statistics':interval,
               'resamples':10000, 'seed':20260905, 'interpretation':'Descriptive page resampling. Page-level independence not established.',
               'formal':False, 'formal_predictions_accessed':0, 'raw_private_path':str(args.private_raw.relative_to(ROOT)),
               'raw_sha256':file_sha256(args.private_raw), 'matcher_sha256':file_sha256(args.matcher)}
    with (args.out/'shared_exposed_counts.csv').open('x', newline='', encoding='utf-8') as stream:
        writer=csv.DictWriter(stream, fieldnames=list(cases[0])); writer.writeheader(); writer.writerows(cases)
    with (args.out/'shared_exposed_results.json').open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2)
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
