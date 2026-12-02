"""Full-event diagnostic for a newly defined, shared raw-clock intervention."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,PRIVATE,BASE,DEV,OLD,read,save,ref

def register():
    save(OUT/'deferred_full_protocol.json',{'scope':'EXPOSED_DEVELOPMENT_MECHANISM_DIAGNOSTIC; informed by earlier phase2 axis outcomes',
        'not_original_B3':True,'intervention':'Common literal body construction and raw printed clock domains; independent / T01-only / joint source-axis consistency.',
        'shared':'Same native source body, same measured cells, literal clock domains, candidate cap and source context; no P1-selected body values supplied to a baseline.',
        'guard':'Unresolved body alternatives stay unresolved; malformed outputs are retained for evaluation, never calendar eligible.',
        'counts':'All20 development pages and217 references; no selection by favourable outcomes.',
        'original_H2':'Unchanged; this new A01 axis-stage intervention cannot retroactively support original T01/R01/C01 decoder H2.',
        'code':[ref(ROOT/'backend/research/deferred_reconstruction.py'),ref(Path(__file__))]})

def run():
    for record in read(OUT/'deferred_full_protocol.json')['code']:
        if ref(ROOT/record['path'])!=record:raise ValueError('DEFERRED_CODE_CHANGED')
    from backend.models.event import CanonicalTimetable
    from backend.research.native_source import native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry
    from backend.research.deferred_reconstruction import construct
    from backend.reconstruction.models import digest
    from tools.development_evidence_policy_v30 import box_for
    from tools.development_improvement_v30 import evaluate
    settings,_=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(DEV/'reference_projection.json');rows=[]
    for path in sorted(BASE.glob('page_*.json')):
        frame=read(path);page=path.stem;captured=read(OLD/page/'fused_readings.json')
        tokens=read(PRIVATE/'native_v2'/f'{page}.json')['shared_evidence']
        readings=native_readings(captured,tokens)
        graph=bind_native_routes(stacked_graph(CanonicalTimetable.model_validate(frame['packet']),readings,settings,
            body_confidence=False,source_field_segmentation=True))
        ranges=[tuple(r['raw'] for r in slot['readings']) for slot in captured['axis']['observations']]
        predictions={key:[] for key in ('independent','interval_only','joint')};bindings=[]
        for group in graph.groups:
            box=box_for(group,graph)
            regions=[r for r in readings['regions'] if max(abs(a-b) for a,b in zip(box,r['bbox']))<1]
            if len(regions)!=1:raise ValueError('DEFERRED_BODY_ASSOCIATION')
            result=construct(group,regions[0],ranges,same_day_axis_confirmed=captured['axis']['status']=='RESOLVED_UNIQUE')
            bindings.append({'group':group.group_id,'body':result['shared_body_digest'],'domain':result['shared_domain_digest']})
            for method,values in result['candidates'].items():
                fields={key:(values.get('course_code') or values.get('course_name') if field=='course_identity' else values.get(field))
                        for key,field in projection['gold_fields'].items()}
                invalid=not fields.get('start') or not fields.get('end') or fields['start']>=fields['end']
                predictions[method].append({'id':group.group_id,'scope':frame['scope'],
                    'fields':{k:v for k,v in fields.items() if v is not None},'invalid':invalid})
        references=[r for r in projection['rows'] if r['scope']['page_id']==page]
        record={'page':page,'binding_digest':digest(bindings),'predictions':predictions,'metrics':{}}
        for method,preds in predictions.items():
            metrics=evaluate(preds,references);record['metrics'][method]=metrics
            rows.append({'page':page,'method':method,'invalid_intervals':sum(p['invalid'] for p in preds),**metrics['exact_event']})
        save(PRIVATE/'deferred_full'/f'{page}.json',record)
    save(OUT/'deferred_full_page_results.json',rows)

if __name__=='__main__':{'register':register,'run':run}[sys.argv[1]]()
