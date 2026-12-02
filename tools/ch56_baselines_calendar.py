"""Fresh unchanged B1/B2 replay and blocked calendar previews on exposed pages."""
from collections import Counter
import argparse
import importlib
from pathlib import Path
import shutil
import sys
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ch56_experiments import OUT,PAGES,load,save,sha,versions,counts,metrics,csv_file


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baselines',default=r'C:/Users/Asus/Documents/FYP/baseline fyp/baselines')
    args=parser.parse_args();source=Path(args.baselines)
    frozen=OUT/'baseline_implementations'
    frozen.mkdir(exist_ok=True)
    for name in ['baseline_b1_v1.py','baseline_b2_axis_v2.py','chapter56_rules.py']:
        dest=frozen/name
        if dest.exists():assert sha(dest)==sha(source/name)
        else:shutil.copy2(source/name,dest)
    package=ModuleType('baselines');package.__path__=[str(frozen)];sys.modules['baselines']=package
    b1=importlib.import_module('baselines.baseline_b1_v1')
    b2=importlib.import_module('baselines.baseline_b2_axis_v2')
    from backend.layout.clock_axis import resolve_axis
    save(OUT/'baselines/plan.json',{**versions(), 'files':{p.name:sha(p) for p in frozen.iterdir() if p.is_file()},
        'methods':{'B1':b1.CONFIG,'B2':b2.CONFIG},
        'scope':'Unchanged report-development constructions, NOT registered frozen benchmark baselines.',
        'comparison_limit':'B1/B2 use shared PSM11 only; stacked variants add crop OCR. Improvement cannot be attributed only to constraints.'})
    paths=[]
    for page in PAGES:
        capture=load(OUT/f'extraction/captures/page_{page:03d}.json')
        measured=capture['sidecar']['pages'][0]
        tokens=[{'token_id':w['evidence_id'],'text':w['text'],
            'bbox':[w['bbox'][k] for k in ['x0','y0','x1','y1']], 'page_num':1,
            'confidence':w['confidence'],'reading_order':w['reading_order']} for w in measured['words']]
        dto={'source_id':capture['packet']['source']['source_document_id'],'page_id':f'page_{page:03d}',
            'split':'development','width':measured['width'],'height':measured['height'],'tokens':tokens,
            'raw_text':'\n'.join(s['raw_text'] for s in capture['packet']['evidence']),
            'image_path':str(OUT/f'inputs/page_{page:03d}.png')}
        results={}
        for method,function in [('B1',lambda:b1.predict(dto)),('B2',lambda:b2.predict(dto,clock_axis_resolver=resolve_axis))]:
            try:results[method]={'status':'COMPLETED','output':function()}
            except Exception as exc:results[method]={'status':'FAILED','error':str(exc),'output':{'records':[]}}
        path=OUT/f'baselines/page_{page:03d}.json';save(path,{'page':page,'results':results})
        paths.append({'page':page,'path':str(path.relative_to(OUT)),'sha256':sha(path)})
    save(OUT/'baselines/inference_seal.json',{'files':paths})
    sample={r['page']:r for r in load(OUT/'inputs/exposed_reference_proxy.json')}
    per_page=[]
    for entry in paths:
        path=OUT/entry['path'];assert sha(path)==entry['sha256']
        result=load(path);expected=Counter((r['day']+1,r['start'],r['end']) for r in sample[entry['page']]['events'])
        for method,condition in result['results'].items():
            predictions=Counter(tuple(r['fields'][f]['value'] for f in ['day','start_time','end_time'])
                for r in condition['output']['records'] if r['status']=='EVENT')
            per_page.append({'method':method,'page':entry['page'],'status':condition['status'],
                'raw_candidate_records':len(condition['output']['records']),**metrics(counts(expected,predictions))})
    aggregate=[]
    for method in ['B1','B2']:
        rows=[r for r in per_page if r['method']==method]
        aggregate.append({'method':method,**metrics([sum(r[k] for r in rows) for k in ['tp','fp','fn']]),
            'failed_pages':sum(r['status']=='FAILED' for r in rows)})
    save(OUT/'baselines/metrics.json',{'scope':'EXPLORATORY_THREE_FIELD_DEVELOPMENT','rows':aggregate,'reserve_pages_opened':0})
    csv_file(OUT/'baselines/metrics.csv',aggregate);csv_file(OUT/'baselines/per_page.csv',per_page)
    from fastapi.testclient import TestClient
    from backend.main import app
    previews=[]
    with TestClient(app) as client:
        for page in PAGES:
            data=load(OUT/f'extraction/v4/page_{page:03d}.json')
            canonical=data['decoder']['runs']['P1']['canonical_output']
            packet={**canonical['packet'],'events':canonical['packet']['events']+canonical['unresolved_candidates']}
            bundle={'packet':packet,'reconstruction_status':canonical['status'],'context':{},'assessments':[]}
            response=client.post('/api/calendar/v1/preview',json={'bundle':bundle})
            body=response.json()
            save(OUT/f'calendar/page_{page:03d}.json',{'page':page,'http_status':response.status_code,'response':body})
            previews.append({'page':page,'http_status':response.status_code,
                'write_authorized':body.get('write_authorized'),
                'operations':len(body.get('preview',{}).get('operations',[])),
                'blocked':sum(o['action']=='BLOCKED' for o in body.get('preview',{}).get('operations',[]))})
    summary={'scope':'REAL_EXPOSED_MACHINE_OUTPUT_BLOCKED_PREVIEWS','pages':len(previews),
        'http_200':sum(r['http_status']==200 for r in previews),'write_authorized':sum(r['write_authorized'] is True for r in previews),
        'operations':sum(r['operations'] for r in previews),'blocked':sum(r['blocked'] for r in previews),
        'external_calendar_calls':0,'approved_or_realized_mutations':0,
        'reason':'No authentic registered ACCEPT, owner approval or authoritative temporal context supplied. No synthetic trust attached to real predictions.'}
    save(OUT/'calendar/metrics.json',summary);csv_file(OUT/'calendar/per_page.csv',previews)
    print({'baseline':aggregate,'calendar':summary},flush=True)


if __name__=='__main__':main()
