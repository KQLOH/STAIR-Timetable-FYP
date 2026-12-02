"""Clean conditional A1/A2 and source-derived twenty-schedule FFPR."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.spring2026_corrected_execution import *
from backend.research.corrected_ablations import without_geometry_association,independent_fields
from backend.reconstruction.decoder import decode
from backend.models.event import CanonicalTimetable

def main():
    check_code();assert read(OUT/'R000/release.json')['status']=='RELEASED_POST_EXPOSURE_CORRECTION'
    settings,config=settings_config();projection=read(DEV/'reference_projection.json');allpred={'A1':[],'A2':[]};refs=[];perpage=[]
    # Definition fixed in code freeze before inspecting corrected ablation outputs.
    for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
        data=read(path);dest=path.with_name('corrected_ablations.json');frame=read(ROOT/data['frame']['path'])
        if dest.exists():row=read(dest)
        else:
            base=Graph.model_validate(frame['sealed_stacked_graph']).model_copy(update={'settings_digest':digest(settings.model_dump(mode='json'))})
            a1=without_geometry_association(base)
            # Only now attach scenario: a removed/unknown weekday cannot yield a fabricated date.
            from backend.research.spring2026_controlled_occurrence import contextualize_graph
            a1=contextualize_graph(a1,frame['controlled_occurrence'])
            raw=decode(a1,settings,'constrained',include_candidate_groups=True);packet=raw['canonical_output'];predictions={'A1':[],'A2':[]}
            if packet:
                lineage=raw['execution_metadata']['candidate_groups']
                predictions['A1']=[project_event(e,frame['scope'],projection['gold_fields']) for e in CanonicalTimetable.model_validate(packet['packet']).events
                    if lineage[e.candidate_id] not in data['excluded_groups']]
            full=graph_for_frame(frame,settings)
            for group in full.groups:
                if group.group_id in data['excluded_groups']:continue
                local=full.model_copy(update={'groups':(group,)})
                for event in independent_fields(local,settings):
                    predictions['A2'].append({**project_event(event,frame['scope'],projection['gold_fields']),
                        'invalid':not event.revision.core_fields_present})
            row={'predictions':predictions,'A1_status':(raw['canonical_output']['status'] if raw['canonical_output'] else raw['status']),'A1_unresolved':len(packet['unresolved_candidates']) if packet else len(a1.groups),
                'A1_same_group_ids':[g.group_id for g in base.groups]==[g.group_id for g in a1.groups],
                'A1_nonmasked_fields_unchanged':all(g.domains[f]==a.domains[f] for g,a in zip(base.groups,a1.groups)
                    for f in ('course_code','course_name','location','session_type','lecturer','section')),
                'common_acquisition_geometry_retained':True,'reference_values_supplied':False}
            save(dest,row)
        refs.extend(data['references'])
        for label in allpred:
            allpred[label].extend(row['predictions'][label]);metrics=matcher().evaluate(row['predictions'][label],data['references'],projection['mandatory'],projection['conditional'])
            perpage.append({'method':label,'page':path.parent.name,**metrics['exact_event']})
        print('corrected ablations '+path.parent.name,flush=True)
    metrics={k:matcher().evaluate(v,refs,projection['mandatory'],projection['conditional']) for k,v in allpred.items()}
    save(OUT/'R006/ablations.json',{'scope':'POST_EXPOSURE_COMPONENT_CORRECTION','metrics':metrics,'page_counts':perpage,
        'A1':'Same stacked constructor/body values/confidence; remove cross-region header-to-event field associations, no alternate lexical parser.',
        'A1_limit':'Conditional on common OCR crops/cell inventory; not end-to-end removal of acquisition geometry. No broader causal geometry claim.',
        'A2':'Independent field ranking with original applicable-field normalisation; remove coupled relation/temporal selection. Invalid predictions remain scored.',
        'no_tuning':True})
    raw=read(PRIVATE/'corrected_predictions.json');cohort=read(H/'PRE01_Final_Closure/complete_schedule_manifest_v1.json')
    source=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json');ffpr=[]
    from datetime import datetime
    from zoneinfo import ZoneInfo
    def minute(v):h,m=map(int,v.split(':'));return h*60+m
    def overlaps(a,b,c,d):return max(a,c)<min(b,d)
    for schedule in cohort['schedules']:
        pages=set(schedule['source_page_ids']);refints=[]
        for page in source['pages']:
            if page['page_id'] not in pages:continue
            for case in page['cases']:
                occurrence,=case['expected_payload']['occurrences'];a=datetime.fromisoformat(occurrence['start']).astimezone(ZoneInfo('Asia/Karachi'));b=datetime.fromisoformat(occurrence['end']).astimezone(ZoneInfo('Asia/Karachi'))
                refints.append((a.isoweekday(),a.hour*60+a.minute,b.hour*60+b.minute))
        for method in ('P1','B3'):
            preds=[p['fields'] for p in raw[method] if p['scope']['page_id'] in pages]
            for day in range(1,6):
                for start in range(480,1021,15):
                    end=start+60;free=not any(p.get('weekday')==day and p.get('start') and p.get('end') and overlaps(start,end,minute(p['start'])-15,minute(p['end'])+15) for p in preds)
                    false=free and any(d==day and overlaps(start,end,a-15,b+15) for d,a,b in refints)
                    ffpr.append({'schedule_id':schedule['schedule_id'],'method':method,'day':day,'start':start,'end':end,'free':free,'false_free':false})
    summary={m:{'false_free':sum(r['false_free'] for r in ffpr if r['method']==m),'predicted_free':sum(r['free'] for r in ffpr if r['method']==m)} for m in ('P1','B3')}
    for r in summary.values():r['FFPR']=r['false_free']/r['predicted_free'] if r['predicted_free'] else None
    save(OUT/'R002/FFPR.json',{'schedules':20,'selection_reused':True,'opportunities_per_method':3700,'metrics':summary,'raw':ffpr})
    print(json.dumps({'ablations':{k:v['exact_event'] for k,v in metrics.items()},'FFPR':summary}),flush=True)
if __name__=='__main__':main()
