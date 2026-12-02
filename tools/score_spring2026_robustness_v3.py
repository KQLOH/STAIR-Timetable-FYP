"""Matched acquisition/scoring of fixed development degradations; no tuning."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import argparse,sys,json,types
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_corrected_execution import *
from backend.layout.ruled_models import RuledEvidence
from backend.models.event import CanonicalTimetable
from backend.research import stacked_grid_ocr
from backend.research.stacked_grid_ocr import stacked_graph
from backend.reconstruction.decoder import decode
from tools.spring2026_shared_atlas import acquire_tokens
from backend.layout.clock_axis import resolve_axis
R=PRIVATE/'robustness'
def tokens_case(directory):
    destination=directory/'robustness_tokens.json'
    if destination.exists():return str(destination)
    raw=read(directory/'raw_capture.json');sidecar=RuledEvidence.model_validate(raw['sidecar']).pages[0]
    packet=CanonicalTimetable.model_validate(raw['packet'])
    if (directory/'fused_readings.json').exists():
        tokens=acquire_tokens(directory,stacked_grid_ocr,sidecar,packet)
    else:
        # Acquisition stopped at measured-grid rejection; no native crop atlas
        # exists. Both methods retain access to the common original OCR evidence.
        tokens={'source_id':packet.source.source_document_id,'page_id':directory.name,'split':'development',
            'width':sidecar.width,'height':sidecar.height,'image_path':str(directory/'source_200dpi.png'),
            'tokens':[{'token_id':w.evidence_id,'text':w.text,'confidence':w.confidence,'reading_order':w.reading_order,
                'bbox':[w.bbox.x0,w.bbox.y0,w.bbox.x1,w.bbox.y1],'page_num':1} for w in sidecar.words]}
        tokens['raw_text']='\n'.join(w['text'] for w in tokens['tokens'])
        tokens['policy']='Common original OCR only; production crop recognition rejected this degraded grid before event reconstruction.'
    save(destination,tokens);return str(destination)
def main():
    cli=argparse.ArgumentParser();cli.add_argument('stage',choices=['atlas','score']);args=cli.parse_args()
    directories=sorted(R.glob('*/page_*'))
    assert len(directories)==80
    if args.stage=='atlas':
        with ProcessPoolExecutor(max_workers=3) as pool:
            for name in pool.map(tokens_case,directories):print('observed shared atlas '+name,flush=True)
        return
    check_code();settings,config=settings_config();projection=read(DEV/'reference_projection.json')
    from backend.research.spring2026_venue import bind_matcher
    import importlib
    package=types.ModuleType('baselines');package.__path__=[str(H/'baseline_implementations')];sys.modules['baselines']=package
    b2=importlib.import_module('baselines.baseline_b2_axis_v2')
    allrefs=projection['rows'];rows=[];failures=[];fieldmap={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time',
        'location':'venue','session_type':'class_type','lecturer':'lecturer','section':'section','recurrence':'recurrence',
        'teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    for directory in directories:
        page=directory.name;variant=directory.parent.name;number=int(page.split('_')[1]);frame=read(BASE/(page+'.json'))
        refs=[r for r in allrefs if r['scope']['page_id']==page];scope=frame['scope']
        unknown={r['id'] for r in refs if r['fields']['location']['state']=='UNKNOWN'}
        evaluate=bind_matcher(matcher(),unknown) if unknown else matcher().evaluate
        resultfile=directory/'robustness_predictions_v2.json'
        if resultfile.exists():record=read(resultfile)
        else:
            raw=read(directory/'raw_capture.json');predictions={'P1':[],'B2':[]};status='ALGORITHM_REJECTED_GRID';error=None
            if (directory/'fused_readings.json').exists():
                readings=read(directory/'fused_readings.json');readings['day_crops']={int(k):v for k,v in readings['day_crops'].items()}
                packet=CanonicalTimetable.model_validate(raw['packet'])
                try:
                    graph=stacked_graph(packet,readings,settings,body_confidence=True,source_field_segmentation=True)
                    from backend.research.spring2026_controlled_occurrence import contextualize_graph
                    graph=contextualize_graph(graph,frame['controlled_occurrence'])
                    d=decode(graph,settings,'constrained');status=d['canonical_output']['status'] if d['canonical_output'] else d['status']
                    if d['canonical_output']:
                        predictions['P1']=[project_event(e,scope,projection['gold_fields']) for e in CanonicalTimetable.model_validate(d['canonical_output']['packet']).events]
                except (ValueError,KeyError) as exc:status='ALGORITHM_RECONSTRUCTION_REJECTION';error=str(exc)
            tokens=read(directory/'robustness_tokens.json');output=b2.predict(tokens,clock_axis_resolver=resolve_axis)
            for p in output['records']:
                fields={key:p['fields'][field]['value'] for key,field in fieldmap.items() if p['fields'][field]['state']=='PRESENT'}
                predictions['B2'].append({'id':p['prediction_id'],'scope':scope,'fields':fields,'invalid':p['status']!='EVENT'})
            record={'scope':'EXPOSED_DEVELOPMENT_POST_EXPOSURE_ROBUSTNESS','variant':variant,'page':page,'P1_status':status,'error':error,
                'predictions':predictions,'B2_issues':output['issues'],'configuration_digest':config.checksum(),'shared_atlas':ref(directory/'robustness_tokens.json'),
                'reference_values_used_by_recognition':False}
            save(resultfile,record)
        for method in ('P1','B2'):
            metrics=evaluate(record['predictions'][method],refs,projection['mandatory'],projection['conditional'])
            rows.append({'variant':variant,'method':method,'page':page,**{k:metrics['exact_event'][k] for k in ('tp','fp','fn')}})
        if record['P1_status']!='COMPLETE_FINITE_SEARCH':failures.append({'variant':variant,'page':page,'status':record['P1_status'],'error':record['error']})
        print('scored robustness '+variant+' '+page,flush=True)
    from tools.summarize_spring2026_corrections import csvfile
    pages={p['page_id']:p for p in read(CLOSED/'pre01_corpus_bundle.json')['pages'] if p['partition']=='development'}
    groups=sorted({p['dependency_group'] for p in pages.values()})
    indices=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),size=(10000,len(groups)))
    metrics=[];boots={}
    for method in ('P1','B2'):
        for variant in ('clean','blur','jpeg','half'):
            source=[r for r in rows if r['variant']==variant and r['method']==method]
            counts=np.array([[sum(r[k] for r in source if pages[r['page']]['dependency_group']==g) for k in ('tp','fp','fn')] for g in groups])
            t,f,n=counts.sum(axis=0);v=counts[indices].sum(axis=1);den=2*v[:,0]+v[:,1]+v[:,2]
            boots[(method,variant)]=2*v[:,0]/den
            metrics.append({'method':method,'variant':variant,'tp':int(t),'fp':int(f),'fn':int(n),'f1':float(2*t/(2*t+f+n)),
                'algorithm_rejected_pages':sum(r['variant']==variant for r in failures) if method=='P1' else None})
    for r in metrics:
        clean=next(x for x in metrics if x['method']==r['method'] and x['variant']=='clean')
        r['delta_from_clean']=r['f1']-clean['f1']
        r['paired_group_95_CI']=np.quantile(boots[(r['method'],r['variant'])]-boots[(r['method'],'clean')],[.025,.975]).tolist()
    result={'scope':'SUPPLEMENTARY_POST_EXPOSURE_DEVELOPMENT_ROBUSTNESS','pages':20,'clean_cases':20,'degraded_cases':60,
        'references_per_variant':217,'source_dependency_groups':len(groups),'resamples':10000,'seed':20260905,
        'transforms':read(OUT/'R006/robustness_registry.json')['transforms'],'metrics':metrics,'algorithm_rejections':failures,
        'frozen_condition':'Selected corrected PRE02 parameters; no changes based on these outcomes. Same recognition chain with explicit UTF8 execution correction.',
        'acquisition_disclosure':'Matched fresh clean capture supplies the otherwise-missing shared native atlas. Original cached PRE02 clean capture/feasibility is retained separately; neither is silently substituted.',
        'failure_accounting':'Unsupported grids produce zero P1 predictions and all source events remain false negatives. They are algorithm failures, not dropped cases. Original UTF8 failures were retained then resumed.',
        'original_results_preserved':True,'formal_heldout_claim':False}
    save(OUT/'R006/robustness_results_v2.json',result);csvfile(OUT/'R006/robustness_page_counts_v2.csv',rows)
    csvfile(OUT/'R006/robustness_metrics_v2.csv',metrics)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4.6))
    for method in ('P1','B2'):
        data=[next(r for r in metrics if r['method']==method and r['variant']==v) for v in ('clean','blur','jpeg','half')]
        ax.plot(['clean','blur1.5','JPEG40','half-size'],[r['f1'] for r in data],marker='o',label=method)
    ax.set(title='Fixed development robustness:20 pages,217 references',ylabel='Exact-event F1',ylim=(-.03,1.05));ax.legend();fig.tight_layout();fig.savefig(OUT/'R006/5_5_robustness_v2.png',dpi=200);plt.close(fig)
    print(json.dumps(metrics),flush=True)
if __name__=='__main__':main()
