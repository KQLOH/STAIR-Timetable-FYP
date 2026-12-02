"""Complete CVR capture; assert same outputs, no new source/model inference."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_combined_fields import OUT,DEST,read,save,ref,setup


def run():
    from backend.models.event import CanonicalTimetable
    from backend.research.native_source import bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_field_acquisition import acquire_fields
    from backend.research.spring2026_controlled_occurrence import contextualize_graph
    from backend.reconstruction.decoder import decode
    from backend.research.spring2026_execution import project_event
    settings,_,projection=setup();results=[]
    for item in read(OUT/'Actual_Exposed_Results.json')['records']:
        record=read(ROOT/item['file']['path']);old=read(ROOT/record['original_record']['path'])
        packet=CanonicalTimetable.model_validate(old['P1_bundle']['packet'])
        packet=packet.model_copy(update={'events':(),'issues':(),'evidence':tuple(e for e in packet.evidence if e.evidence_id.startswith('ev-'))})
        readings=old['readings'];readings={**readings,'day_crops':{int(k):v for k,v in readings['day_crops'].items()}}
        before=bind_native_routes(stacked_graph(packet,readings,settings,body_confidence=False,source_field_segmentation=True))
        graph,_=acquire_fields(before,readings,(ROOT/old['inputs']['source']['path']).read_bytes())
        graph=contextualize_graph(graph,{'week':['2026-12-07','2026-12-13'],'timezone':'Asia/Karachi'})
        expected={p['id']:p for p in record['result']['predictions']};omit=set(record['result']['exclusions'])
        scope={'page_id':record['source_class'],'timetable_id':record['source_class']}
        for method,mode in (('P1','constrained'),('B3','unconstrained')):
            output=decode(graph,settings,mode)
            if not output.get('canonical_output'):raise ValueError('METRIC_CAPTURE_FAILED')
            events=tuple(e for e in CanonicalTimetable.model_validate(output['canonical_output']['packet']).events if e.candidate_id not in omit)
            predictions={e.candidate_id:project_event(e,scope,projection['gold_fields']) for e in events}
            if predictions!=expected:raise ValueError('ACTUAL_OUTPUT_PARITY_FAILED:'+record['source_class']+':'+method)
            results.append({'source_class':record['source_class'],'method':method,'events':len(events),
                'hard_violation_events':sum(any(t.severity=='HARD' and t.passed is False for t in e.validation.traces) for e in events),
                'unresolved_hard_events':sum(any(t.severity=='HARD' and t.passed is None for t in e.validation.traces) for e in events),
                'candidate_ids_and_projected_values_match_original':True})
    aggregate=[{'method':m,'events':sum(r['events'] for r in results if r['method']==m),
        'hard_violation_events':sum(r['hard_violation_events'] for r in results if r['method']==m),
        'unresolved_hard_events':sum(r['unresolved_hard_events'] for r in results if r['method']==m)} for m in ('P1','B3')]
    save(OUT/'Actual_Constraint_Metric_Capture.json',{'scope':'POST_EXECUTION_METRIC_CAPTURE_NOT_NEW_INDEPENDENT_SAMPLE',
        'rows':results,'aggregate':aggregate,'code':ref(Path(__file__))})
    print(json.dumps({'verified_metric_replays':len(results),'aggregate':aggregate},indent=2))


if __name__=='__main__':run()
