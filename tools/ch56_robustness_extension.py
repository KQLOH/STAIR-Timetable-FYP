"""Extend Table 5.6 on the next 15 original development pages."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import random

from PIL import Image


def prior_runner(path):
    spec = spec_from_file_location('degradation_protocol', path)
    protocol = module_from_spec(spec)
    spec.loader.exec_module(protocol)
    return protocol


def run_case(job):
    protocol_path, output, page, variant, clean, clean_sha = job
    protocol = prior_runner(protocol_path)
    image = output / f'page_{page:03d}_{variant}.png'
    with Image.open(clean) as original:
        protocol.new_image(original.convert('RGB'), variant).save(image)
    try:
        data = protocol.run_methods(image, page)
    except (RuntimeError, ValueError, KeyError) as error:
        data = {'shared_word_count': None, 'methods': {
            method: {'status': 'FAILED', 'predictions': [], 'error_type': type(error).__name__}
            for method in ('B2', 'P1')}}
    result = output / f'page_{page:03d}_{variant}.json'
    protocol.save(result, {'development_page': page, 'variant': variant,
                           'original_sha256': clean_sha, 'image_sha256': protocol.sha(image), **data})
    return {'page': page, 'variant': variant, 'file': result.name, 'sha256': protocol.sha(result)}


def f1(counts):
    tp, fp, fn = counts
    return 2 * tp / (2 * tp + fp + fn)


def total(cases):
    return tuple(map(sum, zip(*cases, strict=True)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.environ['OMP_THREAD_LIMIT'] = '1'
    protocol = prior_runner(args.protocol)
    previous = protocol.read(protocol.OUT / 'inference_seal.json')
    for relative, expected in previous['code_hashes'].items():
        if protocol.sha(protocol.ROOT / relative) != expected:
            raise ValueError('Published Table 5.6 protocol or implementation changed')
    archive = protocol.read(protocol.OLD / 'run.json')
    pages = sorted(archive['pages'])[5:20]
    if len(pages) != 15 or archive['heldout_pages'] or sorted(archive['pages'])[:5] != [7, 11, 17, 18, 21]:
        raise ValueError('The published 45-page development archive is required')
    dataset = protocol.ReviewedDataset(protocol.BIND)
    for number in pages:
        dataset.development_page(number)
    args.raw.mkdir()
    args.out.mkdir()
    jobs = []
    for capture in archive['captures']:
        page = capture['source_page']
        if page not in pages:
            continue
        path = Path(capture['path'])
        if protocol.sha(path) != capture['sha256']:
            raise ValueError('Archived capture hash changed')
        raster = protocol.read(path)
        image = Path(raster['render_path'])
        if protocol.sha(image) != raster['render_sha256']:
            raise ValueError('Archived clean raster hash changed')
        jobs.extend((args.protocol, args.raw, page, kind, image, raster['render_sha256'])
                    for kind in protocol.VARIANTS)
    if len(jobs) != len(pages) * len(protocol.VARIANTS):
        raise ValueError('Incomplete development raster set')
    with ProcessPoolExecutor(max_workers=5) as pool:
        records = []
        for record in pool.map(run_case, jobs):
            records.append(record)
            print(record['page'], record['variant'], flush=True)
    # Seal every prediction before reference field values enter scoring.
    protocol.save(args.out / 'inference_seal.json', {'records': records, 'pages': pages,
        'protocol_sha256': protocol.sha(args.protocol), 'runner_sha256': protocol.sha(Path(__file__)),
        'verified_prior_code_hashes': previous['code_hashes'],
        'heldout_inference': 0})
    evidence = protocol.development_references(dataset, set(pages))
    refs = {page: protocol.development_references(dataset, {page}) for page in pages}
    counts, page_rows = defaultdict(dict), []
    for record in records:
        page, variant = record['page'], record['variant']
        path = args.raw / record['file']
        if protocol.sha(path) != record['sha256']:
            raise ValueError('Sealed prediction changed')
        for method, capture in protocol.read(path)['methods'].items():
            result = protocol.evaluate(capture['predictions'], refs[page], protocol.CORE, ())['exact_event']
            values = tuple(result[key] for key in ('tp', 'fp', 'fn'))
            counts[method, variant][page] = values
            page_rows.append({'page': page, 'variant': variant, 'method': method, 'status': capture['status'],
                              **dict(zip(('tp', 'fp', 'fn'), values, strict=True))})
    with (args.out / 'page_counts.csv').open('x', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=page_rows[0])
        writer.writeheader()
        writer.writerows(page_rows)
    rng = random.Random(20261128)
    draws = [rng.choices(pages, k=len(pages)) for _ in range(10000)]
    rows = []
    for (method, variant), values in counts.items():
        clean = counts[method, 'clean']
        deltas = sorted(f1(total(values[p] for p in draw)) - f1(total(clean[p] for p in draw)) for draw in draws)
        tp, fp, fn = total(values.values())
        rows.append({'method': method, 'variant': variant, 'tp': tp, 'fp': fp, 'fn': fn,
                     'failed_pages': sum(row['status'] != 'COMPLETED' for row in page_rows
                                         if row['method'] == method and row['variant'] == variant),
                     'f1': f1((tp, fp, fn)), 'delta_from_clean': f1((tp, fp, fn)) - f1(total(clean.values())),
                     'paired_page_bootstrap_percentile_95': [deltas[250], deltas[9749]]})
    protocol.save(args.out / 'robustness.json', {'scope': '15_ADDITIONAL_SPRING2024_DEVELOPMENT_PAGES',
        'pages': pages, 'references': len(evidence), 'transforms': protocol.VARIANTS,
        'bootstrap': '10,000 paired page draws, descriptive only; unverified dependency groups',
        'results': rows, 'formal_r006': False})
    print(json.dumps(rows), flush=True)


if __name__ == '__main__':
    main()
