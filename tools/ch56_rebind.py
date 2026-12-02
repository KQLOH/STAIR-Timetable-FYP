"""Rebuild final field ownership from sealed V4 OCR, without another OCR pass."""
from collections import Counter
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ch56_experiments import OUT,PAGES,load,save,sha,versions,proxy,counts,metrics,csv_file


def main():
    from backend.models.event import CanonicalTimetable
    from backend.research.stacked_grid_ocr import compare,PROFILE
    from fastapi.testclient import TestClient
    from backend.main import app
    source_seal=load(OUT/'extraction/inference_seal.json')
    entries=[r for r in source_seal['files'] if r['variant']=='v4']
    save(OUT/'field_binding_final/plan.json',{**versions(),'profile':PROFILE,'mode':'SEALED_OCR_REPLAY_NOT_NEW_OCR',
        'input_seal_sha256':sha(OUT/'extraction/inference_seal.json')})
    results=[];checked=0;parity=0;previews=[]
    with TestClient(app) as client:
        for entry in entries:
            assert entry['page'] in PAGES
            path=OUT/entry['path'];assert sha(path)==entry['sha256']
            reading=load(path)['readings']
            reading['day_crops']={int(day):value for day,value in reading['day_crops'].items()}
            packet=CanonicalTimetable.model_validate(load(OUT/f'extraction/captures/page_{entry["page"]:03d}.json')['packet'])
            decoded=compare(packet,reading)
            for run in decoded['runs'].values():
                output=run['canonical_output'];spans={s['evidence_id']:s['raw_text'] for s in output['graph']['evidence']}
                for group in output['graph']['groups']:
                    for field in ['course_name','location']:
                        for node in group['domains'][field]:
                            if node['value'] is None:continue
                            span_id,start,end=node['ownership_units'][0].rsplit(':',2)
                            assert spans[span_id][int(start):int(end)]==node['raw']
                            checked+=1
            parity+=bool(decoded['parity'])
            dest=OUT/f'field_binding_final/page_{entry["page"]:03d}.json'
            save(dest,{'page':entry['page'],'readings':reading,'decoder':decoded})
            results.append({'page':entry['page'],'path':str(dest.relative_to(OUT)),'sha256':sha(dest)})
            canonical=decoded['runs']['P1']['canonical_output']
            response=client.post('/api/calendar/v1/preview',json={'bundle':{
                'packet':{**canonical['packet'],'events':canonical['packet']['events']+canonical['unresolved_candidates']},
                'reconstruction_status':canonical['status'],'context':{},'assessments':[]}})
            body=response.json()
            save(OUT/f'calendar_final/page_{entry["page"]:03d}.json',{'http_status':response.status_code,'response':body})
            previews.append({'page':entry['page'],'http_status':response.status_code,
                'write_authorized':body.get('write_authorized'),
                'operations':len(body.get('preview',{}).get('operations',[])),
                'blocked':sum(r['action']=='BLOCKED' for r in body.get('preview',{}).get('operations',[]))})
    save(OUT/'field_binding_final/inference_seal.json',{'files':results,'source_ranges_checked':checked})
    boundary=load(OUT/'data_boundary.json');reference=OUT/'inputs/exposed_reference_proxy.json'
    assert sha(reference)==boundary['reference_proxy_sha256']
    sample={r['page']:r for r in load(reference)}
    triples=Counter();titles=Counter()
    for entry in results:
        result=load(OUT/entry['path']);truth=sample[entry['page']]
        for method,run in result['decoder']['runs'].items():
            values=[e['revision']['content'] for e in run['canonical_output']['packet']['events']]
            expected=Counter((r['day']+1,r['start'],r['end']) for r in truth['events'])
            found=Counter((c['day_of_week'],c['start_time'],c['end_time']) for c in values)
            names=Counter((r['day']+1,r['start'],r['end'],proxy(r['text'])) for r in truth['events'])
            predicted=Counter((c['day_of_week'],c['start_time'],c['end_time'],proxy(c['course_name'] or '')) for c in values)
            for i,value in enumerate(counts(expected,found)):triples[(method,i)]+=value
            for i,value in enumerate(counts(names,predicted)):titles[(method,i)]+=value
    summary={'profile':PROFILE,'parity_pages':parity,'source_ranges_checked':checked,
        'methods':{m:{'weekday_start_end':metrics([triples[(m,i)] for i in range(3)]),
            'strict_title_proxy':metrics([titles[(m,i)] for i in range(3)])} for m in ['P1','B3']},
        'mode':'Source-only graph rebuild from sealed V4 OCR; original V4 predictions preserved.',
        'reserve_pages_opened':0,'formal_evaluation':False}
    save(OUT/'field_binding_final/metrics.json',summary)
    save(OUT/'calendar_final/metrics.json',{'pages':len(previews),'http_200':sum(r['http_status']==200 for r in previews),
        'operations':sum(r['operations'] for r in previews),'blocked':sum(r['blocked'] for r in previews),
        'write_authorized':sum(r['write_authorized'] is True for r in previews),'external_calendar_calls':0,
        'approved_or_realized_mutations':0,'profile':PROFILE})
    csv_file(OUT/'calendar_final/per_page.csv',previews)
    print(summary,flush=True)


if __name__=='__main__':main()
