"""Versioned post-exposure defect-correction evaluation; original runs immutable.

No reference values enter reconstruction. Only development chooses parameters;
validation chooses tau. All other exposed outputs are explicit replications.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.reconstruction.models import digest,Graph,canonical_bytes
from backend.research.integrity import file_sha256
from backend.research.spring2026_execution import grid_entry,decode_page,graph_for_frame,project_event,payload_digest,run_configuration
from backend.research.spring2026_pre02 import documented_axes
from backend.review.selection import FrozenConfiguration,TAU_GRID
H=ROOT/'outputs/Chapter56_Experiment_Handover'
OUT=H/'Post_Exposure_Correction_20261129'
PRIVATE=ROOT/'data/private_review/Spring2026_Corrected_v1'
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
DEV=BASE.parent/'authorized_development_v2'
CLOSED=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2'
TEST=ROOT/'data/private_review/Spring2026_Formal_v1/captures'
VAL=ROOT/'data/private_review/Spring2026_PRE03_v1'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,allow_nan=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}
def matcher():
    p=DEV.parent/'strict_matcher.py'
    assert file_sha256(p)=='f0f021c4531fdadfcdcbc8952764a8d6df4f7b454d59eb58040ca0ca908964af'
    spec=importlib.util.spec_from_file_location('unchanged_matcher',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
def freeze():
    files=sorted((ROOT/'backend').rglob('*.py'))+sorted((ROOT/'tools').glob('spring2026_correct*.py'))+[ROOT/'config/m4-development.json']
    files += [ROOT/p for p in ('frontend/student.css','frontend/styles.css','frontend/sandbox-calendar.css')]
    manifest={'kind':'POST_EXPOSURE_DEFECT_CORRECTION','recorded_at':datetime.now(timezone.utc).isoformat(),
        'original_runs_preserved':True,'criteria_unchanged':True,'approvals_reused':'D1-D7 and all completed D2 confirmations',
        'files':[ref(p) for p in files],
        'declared_changes':['pre-search approved calendar context','conservative occurrence dependency decomposition',
        'source-bound revision identity','full adapter eligibility in PRE02','API no-store and visible input boundaries',
        'registered metric units and clean conditional component ablations'],
        'limits':'Exposed data: never label this a fresh untouched confirmatory run. No model/prompt/schema/deadline change.'}
    save(OUT/'corrected_code_freeze.json',manifest)
    policy=read(BASE/'d5_runtime_cached_v2.json')
    policy['artifacts']={**policy['artifacts'],'code':digest(manifest),'candidates':file_sha256(ROOT/'backend/research/spring2026_controlled_occurrence.py'),
        'rules':file_sha256(ROOT/'backend/reconstruction/constraints.py'),'calendar':file_sha256(ROOT/'backend/research/spring2026_execution.py')}
    save(OUT/'corrected_runtime.json',policy)
def check_code():
    manifest=read(OUT/'corrected_code_freeze.json')
    for x in manifest['files']:
        if file_sha256(ROOT/x['path'])!=x['sha256']:raise ValueError('Corrected frozen code changed: '+x['path'])
def pre02():
    from backend.research.spring2026_grid_reuse import exact_active_grid
    check_code();policy=read(OUT/'corrected_runtime.json');projection=read(DEV/'reference_projection.json')
    frames=[read(p) for p in sorted(BASE.glob('page_*.json'))];assert len(frames)==20
    oracle_path=ROOT/'data/private_review/Spring2026_development_reference/primary_review_v1/controlled_finalization/controlled_calendar_oracle.json'
    report_data=read(DEV/'pre01_gate_report.json');assert report_data['status']=='READY'
    report=SimpleNamespace(model_dump=lambda **_:report_data)
    directory=OUT/'PRE02'
    from backend.research.spring2026_venue import bind_matcher
    masked={r['id'] for r in projection['rows'] if r['fields']['location']['state']=='UNKNOWN'}
    assert len(masked)==2
    evaluate=bind_matcher(matcher(),masked)
    status=exact_active_grid(out=directory,frames=frames,oracle=read(oracle_path),oracle_digest=file_sha256(oracle_path),
        policy=policy,references=projection['rows'],evaluate=evaluate,mandatory=projection['mandatory'],
        conditional=projection['conditional'],fields=projection['gold_fields'],
        page_scope={f['scope']['page_id']:f['original_source_sha256'] for f in frames},
        reference_digest=projection['gold_sha256'],report=report,save=save)
    if status is None:raise RuntimeError('Exact reuse proof failed; do not substitute estimated grid results')
    selection=read(directory/'pre02_selection.json')
    feasible=[r for r in selection['candidate_vector'] if r['feasible']]
    winner=next((r for r in feasible if r['configuration_digest']==selection['selected_configuration_digest']),None)
    if winner:
        axes=tuple(round(v*10000) for v in winner['parameter_tuple'])
        _,config=grid_entry(axes,policy);save(directory/'selected_configuration.json',config.model_dump(mode='json'))
    save(directory/'summary.json',{'status':status,'configurations':len(selection['candidate_vector']),
        'threshold_points':10*len(selection['candidate_vector']),'feasible_configurations':len(feasible),
        'selected':winner,'scope':'POST_EXPOSURE_DEFECT_CORRECTION','actual_full_adapter_eligibility':True})
    print(json.dumps(read(directory/'summary.json')),flush=True)
def settings_config():
    config=FrozenConfiguration.model_validate(read(OUT/'PRE02/selected_configuration.json'))
    settings,current=grid_entry(tuple(round(v*10000) for v in config.parameter_tuple()),read(OUT/'corrected_runtime.json'))
    assert current==config
    return settings,config
def references(partition,page,scope):
    projection=read(DEV/'reference_projection.json');rows=[]
    for e in read(CLOSED/(partition+'_gold_manifest.json'))['events']:
        if e['page_id']!=page:continue
        rev=e['label']['revision'];c=rev['content'];states={o['field_name']:o['state'] for o in rev['observations']};fields={}
        for key,field in projection['gold_fields'].items():
            value=(c.get('course_code') or c.get('course_name')) if field=='course_identity' else c.get(field)
            state='PRESENT' if field=='course_identity' else states[field]
            fields[key]={'state':'SOURCE_ABSENT' if state=='NOT_APPLICABLE' else state,'value':value}
        rows.append({'id':e['reference_event_id'],'scope':scope,'fields':fields})
    return rows
def excluded_groups(frame,old):
    excluded=set();exclusions=read(CLOSED/'exclusions.json');page=frame['scope']['page_id']
    for gid,box in old['body_boxes_by_group'].items():
        for e in exclusions:
            if e['page_id']!=page or not box:continue
            b=[e['evidence'][0]['bbox'][k]*200/72 for k in ('x0','y0','x1','y1')]
            if all(box[j]>=b[j] for j in (0,1)) and all(box[j]<=b[j] for j in (2,3)):excluded.add(gid)
    return excluded
def replay_partition(partition):
    check_code();settings,config=settings_config();projection=read(DEV/'reference_projection.json')
    run=VAL if partition=='validation' else TEST
    plan=read(run/('validation_capture_plan.json' if partition=='validation' else 'capture_plan.json'))
    from backend.reconstruction.decoder import decode
    for entry in plan['pages']:
        page=f'page_{entry["page"]:03d}';dest=PRIVATE/partition/page/'decoded.json'
        if dest.exists():continue
        frame=read(run/page/'sealed_frame.json');old=read(run/page/'decoded.json')
        d=decode_page(frame,settings,config,projection['gold_fields']);graph=graph_for_frame(frame,settings)
        p=decode(graph,settings,'constrained',include_candidate_groups=True)
        lineage=p['execution_metadata']['candidate_groups'];excluded=excluded_groups(frame,old)
        kept=[pred for pred in d['predictions'] if lineage[pred['id']] not in excluded]
        refs=references(partition,page,frame['scope']);m=matcher().evaluate(kept,refs,projection['mandatory'],projection['conditional'])
        good={p for p,r in m['exact_pairs']};routes=[];bygroup={lineage[r['ledger_id']]:r for r in d['routing']}
        for group in graph.groups:
            if group.group_id in excluded:continue
            r=bygroup.get(group.group_id)
            routes.append({**r,'group_id':group.group_id,'page_id':page,'exact_event_correct':r['ledger_id'] in good} if r else {
                'ledger_id':'unresolved:'+page+':'+group.group_id,'group_id':group.group_id,'page_id':page,
                'score':None,'gate_passed':False,'hard_violation':False,'unresolved_soft_issue':True,'review_eligible':False,
                'exact_event_correct':False,'revision_digest':digest(['unresolved',page,group.group_id])})
        save(dest,{'status':d['status'],'predictions':kept,'routing':routes,'metrics':m,'references':refs,
            'lineage':lineage,'excluded_groups':sorted(excluded),'events':[e.model_dump(mode='json') for e in d['events']],
            'bundle':d['bundle'].model_dump(mode='json') if d['bundle'] else None,
            'P1_raw':p,'configuration_digest':config.checksum(),'frame':ref(run/page/'sealed_frame.json')})
        print(f'corrected {partition} {page}: {m["exact_event"]}',flush=True)
def validation():
    replay_partition('validation')
    from backend.review.operating_point import ValidationInput,freeze_selection
    _,config=settings_config();selection=read(OUT/'PRE02/pre02_selection.json');rows=[]
    for path in sorted((PRIVATE/'validation').glob('page_*/decoded.json')):
        d=read(path)
        for r in d['routing']:
            rows.append({k:r[k] for k in ('ledger_id','revision_digest','score','hard_violation','exact_event_correct')}|{
                'source_page_id':r['page_id'],'source_sha256':'33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c',
                'reference_digest':read(CLOSED/'validation_gold_manifest.json')['parent_corpus_gold_sha256'],
                'gate_passed':r['gate_passed'] and not r['unresolved_soft_issue']})
    data=ValidationInput(origin='INDEPENDENT_VALIDATION_CLAIM',partition='validation',pipeline_digest=config.pipeline_digest(),
        scoring_configuration_digest=config.checksum(),pre01_artifact_digest=selection['pre01_artifact_digest'],
        pre02_artifact_digest=selection['integrity_digest'],tau_grid=TAU_GRID,rows=rows)
    save(OUT/'PRE03/validation_input.json',data.model_dump(mode='json'));result=freeze_selection(data)
    save(OUT/'PRE03/pre03_selection.json',result);print(json.dumps(result),flush=True)
def release():
    check_code();_,config=settings_config();p2=read(OUT/'PRE02/pre02_selection.json');p3=read(OUT/'PRE03/pre03_selection.json')
    assert p2['status']=='SELECTED_NON_THRESHOLD_CONFIGURATION' and p3['selected_tau'] is not None
    assert p3['pre02_artifact_digest']==p2['integrity_digest'] and p3['pipeline_digest']==config.pipeline_digest()
    save(OUT/'R000/release.json',{'status':'RELEASED_POST_EXPOSURE_CORRECTION','recorded_at':datetime.now(timezone.utc).isoformat(),
        'code':ref(OUT/'corrected_code_freeze.json'),'pre02':ref(OUT/'PRE02/pre02_selection.json'),
        'pre03':ref(OUT/'PRE03/pre03_selection.json'),'config_digest':config.checksum(),
        'references':[ref(CLOSED/n) for n in ('pre01_corpus_bundle.json','validation_gold_manifest.json','test_gold_manifest.json','exclusions.json')],
        'source_oracle':ref(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_oracle.json'),
        'original_approvals':ref(H/'PRE01_Final_Closure/confirmed_branch_decisions.json'),
        'branches':['R001','R002','R003','R004','R006'],'R005':'Unchanged original condition reused; no model retry',
        'exposure_disclosure':'Versioned corrective replication; no claim of fresh untouched test evidence.'})
def test():
    assert read(OUT/'R000/release.json')['status']=='RELEASED_POST_EXPOSURE_CORRECTION'
    replay_partition('test')
    from backend.reconstruction.decoder import decode
    settings,config=settings_config();projection=read(DEV/'reference_projection.json')
    for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
        dest=path.with_name('B3.json')
        if dest.exists():continue
        d=read(path);frame=read(ROOT/d['frame']['path']);graph=graph_for_frame(frame,settings)
        b=decode(graph,settings,'unconstrained',include_candidate_groups=True);lineage=b['execution_metadata']['candidate_groups']
        packet=b['canonical_output'];assert packet is not None
        from backend.models.event import CanonicalTimetable
        preds=[project_event(e,frame['scope'],projection['gold_fields']) for e in CanonicalTimetable.model_validate(packet['packet']).events
            if lineage[e.candidate_id] not in d['excluded_groups']]
        m=matcher().evaluate(preds,d['references'],projection['mandatory'],projection['conditional'])
        save(dest,{'predictions':preds,'metrics':m,'raw':b,'parity':all(d['P1_raw']['canonical_output'][key]==packet[key]
            for key in ('candidate_graph_digest','base_score_digest'))})
    score()
def score():
    projection=read(DEV/'reference_projection.json');m=matcher();totals={};rows=[];raw={};rules=[]
    pages={r['page_id']:r for r in read(CLOSED/'pre01_corpus_bundle.json')['pages']}
    for method in ('B1','B2','P1','B3'):
        predictions=[];references_all=[]
        for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
            d=read(path);page=path.parent.name
            if method in ('P1','B3'):
                record=d if method=='P1' else read(path.with_name('B3.json'))
                preds=record['predictions'];metrics=record['metrics']
                canon=record['P1_raw' if method=='P1' else 'raw']['canonical_output']
                failed={gid for f in canon['findings'] if f['severity']=='HARD' and f['passed'] is False for gid in f['group_ids']}
                lineage=record['P1_raw' if method=='P1' else 'raw']['execution_metadata']['candidate_groups']
                rules.append({'page':page,'method':method,'violating_events':sum(lineage[p['id']] in failed for p in preds),
                    'predicted_events':len(preds),'unknown_C01':sum(f['rule_id']=='C01' and f['passed'] is None for f in canon['findings'])})
            else:
                # Exact same unaffected baseline outputs and registered exclusions.
                existing=[json.loads(line) for line in (ROOT/'data/private_review/Spring2026_Formal_v1/test_scoring_raw.jsonl').read_text(encoding='utf-8').splitlines()]
                record=next(r for r in existing if r['method']==method and r['page']==page)
                preds=record['predictions'];metrics=record['metrics']
            rows.append({'method':method,'page':page,'group':pages[page]['dependency_group'],**metrics['exact_event']})
            predictions.extend(preds);references_all.extend(d['references'])
        totals[method]=m.evaluate(predictions,references_all,projection['mandatory'],projection['conditional']);raw[method]=predictions
    groups=sorted({r['group'] for r in rows});rng=np.random.Generator(np.random.PCG64(20260905))
    indices=rng.integers(0,len(groups),size=(10000,len(groups)));boot={}
    for method in totals:
        counts=np.array([[sum(r[k] for r in rows if r['method']==method and r['group']==g) for k in ('tp','fp','fn')] for g in groups])
        v=counts[indices].sum(axis=1);den=2*v[:,0]+v[:,1]+v[:,2];boot[method]=2*v[:,0]/den
    intervals={m:{'difference':totals['P1']['exact_event']['f1']-totals[m]['exact_event']['f1'],
        'paired_95_CI':np.quantile(boot['P1']-boot[m],[.025,.975]).tolist()} for m in ('B1','B2','B3')}
    coverage=sum(len(read(p)['routing']) for p in (PRIVATE/'test').glob('page_*/decoded.json'))
    cvr={m:{'violations':sum(r['violating_events'] for r in rules if r['method']==m),
        'events':sum(r['predicted_events'] for r in rules if r['method']==m),
        'unknown_C01':sum(r['unknown_C01'] for r in rules if r['method']==m)} for m in ('P1','B3')}
    save(OUT/'R001_R002/results.json',{'scope':'POST_EXPOSURE_DEFECT_CORRECTION','metrics':totals,'paired_intervals':intervals,
        'bootstrap':{'draws':10000,'seed':20260905,'dependency_groups':len(groups),'unit':'whole dependency groups'},
        'CVR':cvr,'event_group_coverage':{'retained_evaluated_groups':coverage,'eligible_groups':716},
        'baseline_reuse':'B1/B2 unchanged predictions, matcher and source references; no repeated inference',
        'constraint_findings':rules,'page_counts':rows})
    save(PRIVATE/'corrected_predictions.json',raw)
    print(json.dumps({'metrics':{k:v['exact_event'] for k,v in totals.items()},'CVR':cvr,'coverage':coverage}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['freeze','pre02','validation','release','test','score'])
    args=parser.parse_args();OUT.mkdir(exist_ok=True);PRIVATE.mkdir(exist_ok=True)
    globals()[args.stage]()
