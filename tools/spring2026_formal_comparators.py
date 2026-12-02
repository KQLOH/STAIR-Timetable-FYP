"""Released test replay: identical OCR atlas for B1/B2/P1, matched P1/B3.

Incremental checkpoints preserve each page and failures. No test-driven repair,
configuration selection, annotation changes or production algorithm edits.
"""
import argparse
from collections import Counter
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time
from types import ModuleType
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
sys.path.insert(0,str(BASE/'selected_production_snapshot'));sys.path.insert(1,str(ROOT))
from backend.models.event import CanonicalTimetable
from backend.layout.ruled_models import RuledEvidence
from backend.reconstruction.models import Graph,digest
from backend.reconstruction.decoder import decode
from backend.research.spring2026_execution import grid_entry,project_event
from backend.layout.clock_axis import resolve_axis
from tools.spring2026_shared_atlas import acquire_tokens
from backend.research import stacked_grid_ocr
from backend.research.integrity import file_sha256

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,separators=(',',':'))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--watch',action='store_true');args=parser.parse_args()
    run=ROOT/'data/private_review/Spring2026_Formal_v1/captures';plan=read(run/'capture_plan.json')
    release=plan['release_evidence'];p=ROOT/release['path']
    if file_sha256(p)!=release['sha256'] or read(p)['status']!='READY_FOR_DECLARED_BRANCHES':raise ValueError('R000 release missing')
    package=ModuleType('baselines');package.__path__=[str(ROOT/'outputs/Chapter56_Experiment_Handover/baseline_implementations')];sys.modules['baselines']=package
    b1=importlib.import_module('baselines.baseline_b1_v1');b2=importlib.import_module('baselines.baseline_b2_axis_v2')
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    mapfields={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time',
        'location':'venue','session_type':'class_type','lecturer':'lecturer','section':'section','recurrence':'recurrence',
        'teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    while True:
        ready=[r for r in plan['pages'] if (run/f'page_{r["page"]:03d}/capture_complete.json').exists()]
        if any(not (run/f'page_{r["page"]:03d}/decoded.json').exists() for r in ready):
            result=subprocess.run([sys.executable,str(ROOT/'tools/spring2026_validation_decode.py'),'--run-directory',str(run)],
                capture_output=True,text=True)
            if result.returncode:raise RuntimeError(result.stderr)
        for entry in ready:
            directory=run/f'page_{entry["page"]:03d}'
            if (directory/'comparators.json').exists():continue
            started=time.perf_counter();raw=read(directory/'raw_capture.json');frame=read(directory/'sealed_frame.json')
            decoded=read(directory/'decoded.json');packet=CanonicalTimetable.model_validate(raw['packet'])
            if not (directory/'shared_baseline_tokens.json').exists():
                shared=acquire_tokens(directory,stacked_grid_ocr,RuledEvidence.model_validate(raw['sidecar']).pages[0],packet)
                save(directory/'shared_baseline_tokens.json',shared)
            else:shared=read(directory/'shared_baseline_tokens.json')
            baselines={'B1':b1.predict(shared),'B2':b2.predict(shared,clock_axis_resolver=resolve_axis)}
            tokens={t['token_id']:t for t in shared['tokens']};capture=read(directory/'fused_readings.json')
            def body_box(ids):
                body=[]
                for key in ids:
                    token=tokens[key];b=token['bbox'];x=(b[0]+b[2])/2;y=(b[1]+b[3])/2
                    if any(r['bbox'][0]<=x<=r['bbox'][2] and r['bbox'][1]<=y<=r['bbox'][3] for r in capture['regions']):body.append(b)
                return [min(b[0] for b in body),min(b[1] for b in body),max(b[2] for b in body),max(b[3] for b in body)] if body else None
            predictions={};boxes={}
            for label,output in baselines.items():
                predictions[label]=[];boxes[label]={}
                for row in output['records']:
                    pid=row['prediction_id'];values={key:row['fields'][field]['value'] for key,field in mapfields.items()
                        if row['fields'][field]['state']=='PRESENT'}
                    predictions[label].append({'id':pid,'scope':frame['scope'],'fields':values,'invalid':row['status']!='EVENT'})
                    boxes[label][pid]=body_box(row['source_token_ids'])
            graph=Graph.model_validate(frame['sealed_stacked_graph'])
            paired={label:decode(graph,settings,mode,include_candidate_groups=True)
                    for label,mode in (('P1','constrained'),('B3','unconstrained'))}
            parity=all(paired['P1']['canonical_output'][key]==paired['B3']['canonical_output'][key]
                       for key in ('candidate_graph_digest','base_score_digest'))
            for label,output in paired.items():
                canonical=output['canonical_output'];events=CanonicalTimetable.model_validate(canonical['packet']).events
                predictions[label]=[project_event(event,frame['scope'],projection['gold_fields']) for event in events]
                lineage=output['execution_metadata']['candidate_groups']
                boxes[label]={event.candidate_id:decoded['body_boxes_by_group'].get(lineage[event.candidate_id]) for event in events}
            save(directory/'comparators.json',{'page':entry['page'],'scope':frame['scope'],'predictions':predictions,
                'body_boxes':boxes,'baseline_raw':baselines,'paired_decoder_raw':paired,'parity':parity,
                'shared_OCR_digest':digest(shared),'selected_configuration_digest':config.checksum(),
                'elapsed_seconds':time.perf_counter()-started,'reference_values_used':False})
            print(f'test page {entry["page"]}: baselines and matched decoders complete; parity={parity}',flush=True)
        done=sum((run/f'page_{r["page"]:03d}/comparators.json').exists() for r in plan['pages'])
        if done==len(plan['pages']):print(f'COMPLETE {done} released test pages',flush=True);return
        if not args.watch:print(f'CHECKPOINT {done}/{len(plan["pages"])} pages',flush=True);return
        time.sleep(5)

if __name__=='__main__':main()
