"""One frozen descriptive pass on already-exposed sources; never independent."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_combined_fields import (OUT,DEST,OLD_PUBLIC,OLD_PRIVATE,PRIVATE,FINAL,
    read,save,ref,sha,setup,decode_variant)


def run():
    import pdfplumber
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import digest
    from backend.research.native_source import native_tokens,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_field_acquisition import acquire_fields
    from backend.research.deferred_reconstruction import construct,literal_body
    from tools.spring2026_corrected_execution import matcher
    from tools.research_confirmed_source_release import DEST as CONFIRMED
    settings,config,projection=setup()
    freeze={'status':'POST_EXPOSURE_EXPLORATORY_ONLY_NOT_NEW_FORMAL_EVIDENCE',
        'adapter':ref(ROOT/'backend/research/source_field_acquisition.py'),
        'runner':ref(ROOT/'tools/research_combined_fields.py'),'exposed_runner':ref(Path(__file__)),
        'development':ref(OUT/'Actual_Development_Results_v2.json'),'tests':ref(OUT/'Targeted_Tests.txt'),
        'core_seal':ref(FINAL/'Selected_Implementation_Seal.json'),
        'Gold':ref(CONFIRMED/'Frozen_Gold_530.json'),'source_labels':ref(CONFIRMED/'Team_Confirmed_Annotations_544.json'),
        'oracle':ref(OLD_PRIVATE/'Source_Calendar_Cases.json'),
        'conditions':['compatible_raw'],'tau':.5,'criteria_changed':False,
        'baseline_fairness':'Add source_literal_shared control consuming the identical acquired fields and resolved times. Historical B1/B2 remain unchanged reference results, not evidence-matched decoder contrasts.',
        'stopping_rule':'One pass; no field/clock/scoring optimisation using these outcomes. Execution defects must be isolated and historical runs retained.',
        'exposure_disclosure':'All38pages previously predicted; methods were developed on designated two probes. No genuinely independent performance claim.',
        'new_human_or_methodological_approval_invented':False}
    freeze['execution_correction']={'original_freeze':ref(OUT/'Exposed_Execution_Freeze.json'),
        'preserved_adapter':ref(OUT/'source_field_acquisition_before_wrapped_span_fix.py'),
        'reason':'Native lecturer line wrapping passed whitespace-normalised values but failed contiguous literal ownership. Correct only source offsets/whitespace; no new spelling, reference value or changed criterion.',
        'previous14completed_pages_reused':'They completed only the unchanged exact-substring branch. New fallback is invoked only where that old branch raised; no old successful output changes.'}
    save(OUT/'Exposed_Execution_Freeze_v2.json',freeze)
    labels=read(CONFIRMED/'Team_Confirmed_Annotations_544.json')['records']
    sources=read(OLD_PUBLIC/'Actual_Independent_Extraction_Results.json')['results']
    cases={r['page_id']:[{'record_id':c['reference_event_id'],'expected_payload':c['expected_payload']} for c in r['cases']]
           for r in read(OLD_PRIVATE/'Source_Calendar_Cases.json')['pages']}
    results=[]
    for item in sources:
        old=read(ROOT/item['file']['path'])
        if old['condition']!='compatible_raw':continue
        name=old['source_class'];target=DEST/(name+'_exposed.json')
        if target.exists():
            row=read(target);results.append({'source_class':name,'file':ref(target),'summary':row['summary']});continue
        packet=CanonicalTimetable.model_validate(old['P1_bundle']['packet'])
        packet=packet.model_copy(update={'events':(),'issues':(),'evidence':tuple(e for e in packet.evidence if e.evidence_id.startswith('ev-'))})
        readings=old['readings'];readings={**readings,'day_crops':{int(k):v for k,v in readings['day_crops'].items()}}
        pdf=ROOT/old['inputs']['pdf']['path'];source=ROOT/old['inputs']['source']['path']
        with pdfplumber.open(pdf) as doc:
            # The raster sizes are fixed by the original200dpi capture.
            from PIL import Image
            raster=next((OLD_PRIVATE/folder/(name+'_compatible_raw.png') for folder in ('execution_v2','execution')
                         if (OLD_PRIVATE/folder/(name+'_compatible_raw.png')).exists()))
            with Image.open(raster) as image:width,height=image.size
            tokens=native_tokens(doc.pages[0],{'source_id':packet.source.source_document_id,'page_id':name,
                'width':width,'height':height,'tokens':[],'raw_text':''})
        before=bind_native_routes(stacked_graph(packet,readings,settings,body_confidence=False,source_field_segmentation=True))
        graph,ledger=acquire_fields(before,readings,source.read_bytes())
        result=decode_variant(graph,packet,readings,tokens,old['source_regions'],labels,name,cases[name],config,settings,projection,'exploratory')
        # Strong literal control uses exactly the same source fields/times, without
        # schema/temporal joint search. No deliberately degraded baseline.
        controls={'source_literal_shared':[],'A01_independent':[],'A01_interval_only':[],'A01_joint':[]}
        ranges=[tuple(r['raw'] for r in slot['readings']) for slot in readings['axis']['observations']]
        excluded={r['record_id'] for r in labels if r.get('source_uncertainty_preserved')}
        for group in graph.groups:
            cell=next((s for s in graph.evidence if s.evidence_id in group.evidence_ids and s.bbox and
                any([s.bbox.x0,s.bbox.y0,s.bbox.x1,s.bbox.y1]==r['bbox'] for r in readings['regions'])),None)
            if not cell:raise ValueError('CELL_PROVENANCE_NOT_UNIQUE')
            box=cell.bbox
            words=[w for w in tokens['tokens'] if box.x0<=(w['bbox'][0]+w['bbox'][2])/2<=box.x1 and box.y0<=(w['bbox'][1]+w['bbox'][3])/2<=box.y1]
            if words and all(any(a['record_id'] in excluded and a['bbox'][0]-1<=(w['bbox'][0]+w['bbox'][2])/2<=a['bbox'][2]+1
                and a['bbox'][1]-1<=(w['bbox'][1]+w['bbox'][3])/2<=a['bbox'][3]+1 for a in old['source_regions']) for w in words):continue
            region=next(r for r in readings['regions'] if r['bbox']==[box.x0,box.y0,box.x1,box.y1])
            fields=literal_body(group)
            for f in ('start_time','end_time'):
                present={n.value for n in group.domains[f] if n.state=='PRESENT'}
                if len(present)==1:fields[f]=next(iter(present))
            candidates={'source_literal_shared':fields,**{'A01_'+k:v for k,v in construct(group,region,ranges,
                same_day_axis_confirmed=readings['axis']['status']=='RESOLVED_UNIQUE')['candidates'].items()}}
            for method,values in candidates.items():
                projected={k:(values.get('course_code') or values.get('course_name') if f=='course_identity' else values.get(f)) for k,f in projection['gold_fields'].items()}
                controls[method].append({'id':group.group_id,'scope':{'page_id':name,'timetable_id':name},
                    'fields':{k:v for k,v in projected.items() if v is not None},
                    'invalid':not projected.get('start') or not projected.get('end') or projected['start']>=projected['end']})
        scores={method:matcher().evaluate(rows,old['references'],projection['mandatory'],projection['conditional']) for method,rows in controls.items()}
        good={a for a,b in result['metrics']['exact_pairs']}
        accepted=[r for r in result['routing'] if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5]
        summary={'P1':result['metrics']['exact_event'],'B3':result['B3_metrics']['exact_event'],
            'previous_P1':old['metrics']['P1']['exact_event'],
            'controls':{k:v['exact_event'] for k,v in scores.items()},'accepted':len(accepted),
            'incorrect_accepted':sum(r['ledger_id'] not in good for r in accepted),'hard_violation_events':result['hard_violation_events'],
            'calendar':[{k:v for k,v in r.items() if k!='rows'} for r in result['calendar']]}
        row={'source_class':name,'scope':'POST_EXPOSURE_EXPLORATORY','original_record':item['file'],
            'shared_ledger':ledger,'result':result,'control_predictions':controls,'control_metrics':scores,'summary':summary}
        save(target,row);results.append({'source_class':name,'file':ref(target),'summary':summary})
        print(name,json.dumps(summary),flush=True)
    save(OUT/'Actual_Exposed_Results.json',{'scope':'POST_EXPOSURE_EXPLORATORY','records':results,'new_independent_evaluations':0,
        'freeze':ref(OUT/'Exposed_Execution_Freeze_v2.json'),'method_tuning_after_exposed_results':False})


if __name__=='__main__':run()
