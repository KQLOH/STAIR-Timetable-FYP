"""Capture missing constraint metrics from existing source captures.

No OCR, new algorithm, settings or labels. Replay is trusted only when every
projected candidate ID/value equals the already preserved execution record.
"""
from pathlib import Path
from collections import Counter
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,DEST,ROOT,read,save,ref


def run():
    from backend.models.event import CanonicalTimetable
    from backend.research.native_source import bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry,project_event
    from backend.research.spring2026_controlled_occurrence import contextualize_graph
    from backend.reconstruction.decoder import decode
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json')
    settings,_=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json');results=[]
    records=read(PUBLIC/'Actual_Independent_Extraction_Results.json')['results']
    for row in records:
        record=read(ROOT/row['file']['path'])
        if record['condition']!='compatible_raw' or not record['P1_bundle']:continue
        packet=CanonicalTimetable.model_validate(record['P1_bundle']['packet'])
        raw=packet.model_copy(update={'events':(),'issues':(),'evidence':tuple(e for e in packet.evidence if e.evidence_id.startswith('ev-'))})
        readings=record['readings'];readings={**readings,'day_crops':{int(k):v for k,v in readings['day_crops'].items()}}
        graph=bind_native_routes(stacked_graph(raw,readings,settings,body_confidence=False,source_field_segmentation=True))
        extra=tuple(e for e in packet.evidence if e.evidence_id.startswith('team-source-authority:'))
        graph=graph.model_copy(update={'evidence':(*graph.evidence,*extra)})
        graph=contextualize_graph(graph,{'week':['2026-12-07','2026-12-13'],'timezone':'Asia/Karachi'})
        scope={'page_id':record['source_class'],'timetable_id':record['source_class']}
        for method,mode in (('P1','constrained'),('B3','unconstrained')):
            output=decode(graph,settings,mode);canonical=output.get('canonical_output')
            if canonical is None:raise ValueError('REPLAY_FAILED:'+record['source_class'])
            events=CanonicalTimetable.model_validate(canonical['packet']).events
            omit=set(record['voided_predictions'][method]);events=tuple(e for e in events if e.candidate_id not in omit)
            predictions=[project_event(e,scope,projection['gold_fields']) for e in events]
            byid=lambda rows:{r['id']:r for r in rows}
            if byid(predictions)!=byid(record['predictions'][method]):raise ValueError('REPLAY_OUTPUT_ID_OR_VALUE_MISMATCH:'+record['source_class']+':'+method)
            failures=sum(any(t.severity=='HARD' and t.passed is False for t in e.validation.traces) for e in events)
            unresolved=sum(any(t.severity=='HARD' and t.passed is None for t in e.validation.traces) for e in events)
            results.append({'source_class':record['source_class'],'method':method,'events':len(events),'events_with_failed_hard_constraint':failures,
                'events_with_unresolved_hard_constraint':unresolved,'CVR':failures/len(events) if events else None,
                'original_ids_and_values_reproduced':True,'original_record':row['file']})
    save(PUBLIC/'Actual_Matched_Constraint_Metrics.json',{'scope':'POST_EXECUTION_METRIC_CAPTURE_REPLAY_OF_UNCHANGED_SOURCE_CAPTURES_NOT_NEW_PERFORMANCE_SAMPLE',
        'rows':results,'aggregate':[{'method':method,'events':sum(r['events'] for r in results if r['method']==method),
            'hard_violation_events':sum(r['events_with_failed_hard_constraint'] for r in results if r['method']==method),
            'unresolved_hard_events':sum(r['events_with_unresolved_hard_constraint'] for r in results if r['method']==method)} for method in ('P1','B3')],
        'full_H2_FFPR_guard_still_requires20eligible_schedules':True,'core_or_Gold_changed':False,'code':ref(Path(__file__))})
    print(json.dumps({'rows':len(results),'P1_hard':sum(r['events_with_failed_hard_constraint'] for r in results if r['method']=='P1'),
        'B3_hard':sum(r['events_with_failed_hard_constraint'] for r in results if r['method']=='B3')},indent=2))


if __name__=='__main__':run()
