"""Create-only development evidence runner; never opens a reserve PDF/page.

Run from repository root. Historical evidence is read-only. Predictions are
sealed before the exposed native-text proxy is loaded for scoring.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['OMP_THREAD_LIMIT'] = '1'
OUT = ROOT / 'outputs/Chapter56_Experiment_Handover'
PAGES = (8,12,18,26,29,51,53,54,64,77,80,119,127,140,150,151,166,183,187,202)
ROOM = re.compile(r'^(?:[A-Z]{1,4}\s*[-–]\s*\d{1,3}[A-Z]?|[A-Z]-?\d{1,3})$', re.I)


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def csv_file(path, rows):
    with Path(path).open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def versions():
    paths = sorted(set(ROOT.glob('backend/**/*.py')) | {Path(__file__)})
    return {'started_utc': datetime.now(timezone.utc).isoformat(),
            'base_commit': subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'git_status': subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),
            'files': {str(p.relative_to(ROOT)): sha(p) for p in paths},
            'formal_evaluation': False, 'reserve_pages_opened': 0}


def prepare(source_root):
    src = Path(source_root) / 'outputs'
    frame = load(src/'Chapter56_CUI_Spring2026_Reserve/source_frame_manifest.json')
    assert tuple(frame['exploratory_sample']) == PAGES
    assert len(frame['unused_technical_candidates']) == 94
    assert not set(PAGES) & set(frame['unused_technical_candidates'])
    sample = src/'Chapter56_CUI_Spring2026_Reserve/exploratory_schedule_sample.json'
    assert sha(sample) == frame['sample_sha256']
    rows = []
    for page in PAGES:
        initial = src/f'Chapter56_Spring2026_Occupancy_Evaluation/captures/page_{page:03d}.json'
        previous = src/f'Chapter56_Spring2026_Stacked_Repair_V3/page_{page:03d}.json'
        record, repaired = load(initial), load(previous)
        images = [initial.with_suffix('.png'), previous.with_name(f'page_{page:03d}_400dpi.png')]
        assert sha(images[0]) == record['image_sha256'] == repaired['original_image_sha256']
        assert sha(images[1]) == repaired['body_image_sha256']
        for image in images:
            dest = OUT/'inputs'/image.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists():
                assert sha(dest) == sha(image)
            else:
                shutil.copy2(image,dest)
            rows.append({'page':page,'path':str(dest.relative_to(OUT)),'sha256':sha(dest)})
    dest = OUT/'inputs/exposed_reference_proxy.json'
    if not dest.exists(): shutil.copy2(sample,dest)
    save(OUT/'data_boundary.json', {'scope':'EXPOSED_DEVELOPMENT_ONLY', 'pages':PAGES,
        'images':rows, 'reference_proxy_sha256':sha(dest), 'source_pdf_sha256':frame['source_sha256'],
        'source_url':frame['source_url'], 'reserve_candidate_page_ids':frame['unused_technical_candidates'],
        'reserve_pages_opened':0, 'reserve_eligibility':'NOT_AUTHORISED_FORMAL_TEST',
        'source_group':'CUI Lahore Spring 2026; same issuing source/layout/term family',
        'grouping_limit':'Exact body deduplication is insufficient to exclude partial/cohort/staff cross-view dependencies. Independent source grouping and audit required before test seal.',
        'sample_independently_complete':frame['independent_completeness_verified'],
        'registered_2024_equivalent':frame['same_scope_as_registered_2024'],
        'reference_limit':'Native-text structural proxy, not independent course-name gold.',
        'no_additional_source_needed':'Real exposed raster and sealed local model already available.'})
    print('Prepared only the 20 authorized development pages.',flush=True)


def legacy_reader():
    path = OUT/'historical/source_snapshot/backend/research/stacked_grid_ocr.py'
    spec = importlib.util.spec_from_file_location('ch56_legacy_stacked', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_page(page):
    from PIL import Image
    from backend.research.shared_grid_ocr import acquire
    from backend.research.stacked_grid_ocr import BODY_POLICY, read_groups, compare
    from backend.services.extraction_adapter import adapt_extraction
    assert page in PAGES
    start = time.monotonic()
    image_path = OUT/f'inputs/page_{page:03d}.png'
    raw, sidecar, _ = acquire(image_path)
    packet = adapt_extraction(raw)
    save(OUT/f'extraction/captures/page_{page:03d}.json',
         {'packet':packet.model_dump(mode='json'),'sidecar':sidecar.model_dump(mode='json')})
    legacy = legacy_reader()
    variants = {'v3_reproduced':None, 'v4':BODY_POLICY,
        'v4_without_chroma':{**BODY_POLICY,'chroma_spread':256},
        'v4_without_margin':{**BODY_POLICY,'raster_margin':3}}
    results = []
    with Image.open(image_path) as image, Image.open(OUT/f'inputs/page_{page:03d}_400dpi.png') as body:
        for name, policy in variants.items():
            try:
                reading = (legacy.read_groups(image,sidecar.pages[0],body_image=body) if policy is None else
                    read_groups(image,sidecar.pages[0],body_image=body,body_policy=policy))
                decoded = (legacy.compare(packet,reading) if policy is None else compare(packet,reading))
                error = None
            except Exception as exc:
                reading,decoded = {'status':'FAILED','regions':[]},{'runs':{},'parity':False}
                error = type(exc).__name__ + ': ' + str(exc)
            dest = OUT/f'extraction/{name}/page_{page:03d}.json'
            save(dest,{'page':page,'variant':name,'policy':policy,'readings':reading,'decoder':decoded,'error':error})
            results.append({'page':page,'variant':name,'path':str(dest.relative_to(OUT)),'sha256':sha(dest)})
    print(f'Extraction page {page}: 4 conditions, {time.monotonic()-start:.1f}s',flush=True)
    return results


def proxy(text):
    parts = text.splitlines()
    if len(parts)>1 and ROOM.fullmatch(parts[-1].strip()): parts.pop()
    return ' '.join(re.findall(r'\w+', ' '.join(parts).casefold()))


def counts(expected, found):
    tp = sum((expected & found).values())
    return tp, found.total()-tp, expected.total()-tp


def metrics(values):
    tp,fp,fn=values
    return {'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,
            'recall':tp/(tp+fn) if tp+fn else None,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}


def extraction():
    boundary = load(OUT/'data_boundary.json')
    for record in boundary['images']:
        assert record['page'] in PAGES and sha(OUT/record['path']) == record['sha256']
    save(OUT/'extraction/plan.json', {**versions(),'pages':PAGES,
        'conditions':['v3_reproduced','v4','v4_without_chroma','v4_without_margin'],
        'frozen_metrics':'Legacy native-cell title proxy and three-field one-to-one multiset matching, unchanged from V3 runner.'})
    with ProcessPoolExecutor(max_workers=3) as pool:
        entries = [record for records in pool.map(extract_page,PAGES) for record in records]
    save(OUT/'extraction/inference_seal.json',{'files':entries,'reserve_pages_opened':0})
    # Scoring is a separate step, after all inference files are sealed.
    reference = OUT/'inputs/exposed_reference_proxy.json'
    assert sha(reference) == boundary['reference_proxy_sha256']
    samples = {s['page']:s for s in load(reference)}
    total = Counter(); rows = []; errors = []; parity = Counter()
    for entry in entries:
        path = OUT/entry['path']; assert sha(path) == entry['sha256']
        data=load(path); sample=samples[entry['page']]; variant=entry['variant']
        parity[variant] += bool(data['decoder']['parity'])
        expected3 = Counter((r['day']+1,r['start'],r['end']) for r in sample['events'])
        expected4 = Counter((r['day']+1,r['start'],r['end'],proxy(r['text'])) for r in sample['events'])
        methods = {'rule_only':data['readings']['regions']}
        for method,run in data['decoder']['runs'].items():
            canonical=run.get('canonical_output')
            methods[method]=[{'day':c['day_of_week'],'start':c['start_time'],'end':c['end_time'],
                'course':c['course_name'] or c['course_code'] or ''} for e in canonical['packet']['events']
                for c in [e['revision']['content']]] if canonical else []
        for method,predictions in methods.items():
            for target,expected,found in [('weekday_start_end',expected3,Counter((r['day'],r['start'],r['end']) for r in predictions)),
                ('strict_title_proxy',expected4,Counter((r['day'],r['start'],r['end'],proxy(r.get('course',''))) for r in predictions))]:
                triple=counts(expected,found)
                rows.append({'variant':variant,'method':method,'target':target,'page':entry['page'],**metrics(triple)})
                for i,value in enumerate(triple):total[(variant,method,target,i)] += value
        refmap={(r['day']+1,r['start'],r['end']):r['text'] for r in sample['events']}
        for r in data['readings']['regions']:
            ref=refmap.get((r['day'],r['start'],r['end']))
            if ref is not None and proxy(ref)!=proxy(r['course']):
                errors.append({'variant':variant,'page':entry['page'],'bbox':r['bbox'],
                    'reference_cell_text':ref,'predicted_course':r['course'],'raw_ocr':r['raw'],
                    'limit':'Development native-text proxy; no independent gold claim.'})
    summary=[]
    for variant,method,target in sorted(set(k[:3] for k in total)):
        summary.append({'variant':variant,'method':method,'target':target,
            **metrics([total[(variant,method,target,i)] for i in range(3)])})
    save(OUT/'extraction/metrics.json', {'scope':'DEVELOPMENT_NOT_FORMAL','rows':summary,
        'parity_pages':dict(parity),'reserve_pages_opened':0,'reference_blocks':217,
        'full_event_accuracy':'NOT_MEASURED_WITH_INDEPENDENT_GOLD'})
    save(OUT/'extraction/error_analysis.json',errors)
    csv_file(OUT/'extraction/metrics.csv',summary)
    csv_file(OUT/'extraction/per_page.csv',rows)
    print(json.dumps(summary),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','extraction'])
    parser.add_argument('--source-root',default=r'C:/Users/Asus/Documents/FYP')
    args=parser.parse_args()
    if args.phase=='prepare':prepare(args.source_root)
    elif args.phase=='extraction':extraction()


if __name__=='__main__':main()
