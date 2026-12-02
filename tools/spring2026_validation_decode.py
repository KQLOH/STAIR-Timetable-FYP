"""Replay the selected production snapshot on authorised validation captures.

Source references supply identity and confirmed absence only. Present reference
values never enter reconstruction. Exclusions are applied afterwards by scorer.
"""
import json
import argparse
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
sys.path.insert(0,str(BASE/'selected_production_snapshot'));sys.path.insert(1,str(ROOT))
from backend.models.event import CanonicalTimetable
from backend.models.evidence import EvidenceSpan
from backend.research.stacked_grid_ocr import stacked_graph
from backend.research.spring2026_execution import grid_entry,decode_page
from backend.reconstruction.models import digest


def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,separators=(',',':'))
def iou(a,b):
    overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return overlap/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-overlap)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-directory',type=Path,default=ROOT/'data/private_review/Spring2026_PRE03_v1')
    args=parser.parse_args();run=args.run_directory.resolve()
    if not run.is_relative_to(ROOT/'data/private_review'):raise ValueError('Private capture directory required')
    plan=read(run/('capture_plan.json' if (run/'capture_plan.json').exists() else 'validation_capture_plan.json'))
    if plan['partition']=='test':
        release=plan['release_evidence'];p=ROOT/release['path']
        if hashlib.sha256(p.read_bytes()).hexdigest()!=release['sha256']:raise ValueError('R000 release changed')
        if read(p)['status']!='READY_FOR_DECLARED_BRANCHES':raise ValueError('Test predictions stay sealed')
    elif plan['partition']!='validation':raise ValueError('Unreleased partition')
    labels=[json.loads(line) for line in (ROOT/'data/private_review/Spring2026_corpus_closure_v1/source_labels_resolved.jsonl').read_text(encoding='utf-8').splitlines()]
    policy=read(BASE/'d5_runtime_cached_v2.json')
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    assert config.checksum()==plan['selected_configuration_digest']
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    for entry in plan['pages']:
        n=entry['page'];directory=run/f'page_{n:03d}'
        if (directory/'decoded.json').exists():continue
        if not (directory/'capture_complete.json').exists():continue
        raw=read(directory/'raw_capture.json');capture=read(directory/'fused_readings.json')
        capture['day_crops']={int(k):v for k,v in capture['day_crops'].items()}
        packet=CanonicalTimetable.model_validate(raw['packet'])
        graph=stacked_graph(packet,capture,settings,body_confidence=True,source_field_segmentation=True)
        spans={s.evidence_id:s for s in graph.evidence};evidence=list(graph.evidence)
        mappings={};boxes={};crosswalk=[]
        source=[r for r in labels if r['source_page']==n]
        for group in graph.groups:
            # Use the original whole cell span, never OCR word boxes, to bind
            # source identity and apply registered region exclusions later.
            candidates=[]
            for row in source:
                box=[row['source_evidence']['bbox'][k]*200/72 for k in ('x0','y0','x1','y1')]
                matches=[s for sid in group.evidence_ids if (s:=spans[sid]).bbox and iou(
                    [s.bbox.x0,s.bbox.y0,s.bbox.x1,s.bbox.y1],box)>.75]
                if matches:candidates.append((row,matches[0]))
            if len(candidates)!=1:
                crosswalk.append({'group_id':group.group_id,'status':'UNASSOCIATED','matches':len(candidates)})
                continue
            row,span=candidates[0];sid=row['source_session_id'];proof='confirmed-source-state:'+sid
            evidence.append(EvidenceSpan(evidence_id=proof,source_document_id=packet.source.source_document_id,
                route='authority',raw_text='Confirmed source-session field applicability '+sid,page=1,
                locator='Frozen D2 team source inventory; absence only, no present values copied from Gold.'))
            absence={}
            for obs in row['revision']['observations']:
                field=obs['field_name']
                if field in {'lecturer','section','session_type','location'} and obs['state']=='SOURCE_ABSENT':
                    if all(node.state=='MISSING' for node in group.domains.get(field,())):
                        absence[field]={'state':'SOURCE_ABSENT','evidence_ids':[proof],
                            'justification':'Source absence confirmed under the approved HS/KQ D2 verification.'}
            mappings[group.group_id]={'source_session_id':sid,'identity_evidence_ids':[proof],'applicability':absence}
            boxes[group.group_id]=[span.bbox.x0,span.bbox.y0,span.bbox.x1,span.bbox.y1]
            crosswalk.append({'group_id':group.group_id,'record_id':row['record_id'],'source_session_id':sid})
        graph=graph.model_copy(update={'evidence':tuple(evidence)})
        frame={'partition':plan['partition'],'scope':{'page_id':f'page_{n:03d}','timetable_id':entry['cohort']},
            'packet':packet.model_dump(mode='json'),'sealed_stacked_graph':graph.model_dump(mode='json'),
            'authority_by_group':mappings,'controlled_occurrence':{'week':['2026-05-04','2026-05-10'],'timezone':'Asia/Karachi'}}
        frame_path=directory/'sealed_frame.json'
        if frame_path.exists() and read(frame_path)!=frame:
            frame_path.rename(directory/'failed_adapter_frame_v1.json')
        if not frame_path.exists():save(frame_path,frame)
        result=decode_page(frame,settings,config,projection['gold_fields'])
        # Candidate IDs map through the selected decoder's own lineage.
        from backend.reconstruction.decoder import decode
        lineage=decode(graph,settings,'constrained',include_candidate_groups=True)['execution_metadata']['candidate_groups']
        save(directory/'decoded.json',{'status':result['status'],'predictions':result['predictions'],
            'routing':result['routing'],'events':[e.model_dump(mode='json') for e in result['events']],
            'group_by_candidate':lineage,'body_boxes_by_group':boxes,'source_crosswalk':crosswalk,
            'frame_digest':digest(frame),'selected_configuration_digest':config.checksum()})
        print(f'validation page {n}: {len(result["predictions"])} decoded predictions',flush=True)


if __name__=='__main__':main()
