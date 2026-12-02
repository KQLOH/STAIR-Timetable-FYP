"""Score frozen validation replay once and run registered PRE-03 selection."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256
from backend.research.frozen_development_ledger import FrozenDevelopmentLedger
from backend.review.selection import FrozenConfiguration,TAU_GRID,select_validation
from backend.review.operating_point import ValidationInput

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)

def main():
    run=ROOT/'data/private_review/Spring2026_PRE03_v1';plan=read(run/'validation_capture_plan.json')
    closed=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2'
    base=ROOT/'data/private_review/Spring2026_PRE02_Binding'
    accepted=base/'field_evidence_v8_glyphs/formal_pre02_cached_v2'
    handover=ROOT/'outputs/Chapter56_Experiment_Handover/PRE03_Execution'
    binding=read(ROOT/'outputs/Chapter56_Experiment_Handover/PRE02_Execution/formal_development_result_v8.json')
    config=FrozenConfiguration.model_validate(read(accepted/'selected_configuration.json'))
    ledger=FrozenDevelopmentLedger(accepted/'development_input.json',accepted/'pre02_selection.json',
        trusted_ledger_sha256=binding['formal_input_sha256'],trusted_selection_sha256=binding['selection_sha256'],
        selected_configuration=config)
    projection=read(base/'authorized_development_v2/reference_projection.json')
    matcher_path=base/'strict_matcher.py'
    if file_sha256(matcher_path)!=config.artifacts['scoring']:raise ValueError('Frozen scorer changed')
    spec=importlib.util.spec_from_file_location('registered_strict_matcher',matcher_path)
    matcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(matcher)
    gold=read(closed/'validation_gold_manifest.json');events=gold['events'];gold_digest=gold['parent_corpus_gold_sha256']
    exclusions=read(closed/'exclusions.json');rows=[];all_predictions=[];all_refs=[];ignored=[];page_counts=[]
    source_sha='33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c'
    for entry in plan['pages']:
        n=entry['page'];page=f'page_{n:03d}';directory=run/page
        decoded=read(directory/'decoded.json');frame=read(directory/'sealed_frame.json')
        reference=[]
        for event in events:
            if event['page_id']!=page:continue
            revision=event['label']['revision'];content=revision['content']
            states={o['field_name']:o['state'] for o in revision['observations']}
            fields={}
            for key,field in projection['gold_fields'].items():
                value=(content.get('course_code') or content.get('course_name')) if field=='course_identity' else content.get(field)
                state='PRESENT' if field=='course_identity' else states[field]
                if state=='NOT_APPLICABLE':state='SOURCE_ABSENT'
                fields[key]={'state':state,'value':value}
            reference.append({'id':event['reference_event_id'],'scope':frame['scope'],'fields':fields})
        kept=[]
        for prediction in decoded['predictions']:
            group=decoded['group_by_candidate'][prediction['id']]
            box=decoded['body_boxes_by_group'].get(group)
            excluded=[]
            for item in exclusions:
                if item['page_id']!=page or not box:continue
                b=[item['evidence'][0]['bbox'][k]*200/72 for k in ('x0','y0','x1','y1')]
                # Registered strict containment; spanning cells remain scored.
                if all(box[j]>=b[j] for j in (0,1)) and all(box[j]<=b[j] for j in (2,3)):
                    excluded.append(item['record_id'])
            if excluded:ignored.append({'page':page,'prediction_id':prediction['id'],'excluded_regions':excluded})
            else:kept.append(prediction)
        metrics=matcher.evaluate(kept,reference,projection['mandatory'],projection['conditional'])
        matched={p for p,r in metrics['exact_pairs']}
        retained_ids={p['id'] for p in kept}
        for row in decoded['routing']:
            if row['ledger_id'] not in retained_ids:continue
            rows.append({k:row[k] for k in ('ledger_id','revision_digest','score','hard_violation')}|{
                'source_page_id':page,'source_sha256':source_sha,'reference_digest':gold_digest,
                'gate_passed':row['gate_passed'] and not row['unresolved_soft_issue'],
                'exact_event_correct':row['ledger_id'] in matched})
        page_counts.append({'page':page,**metrics['exact_event'],'ignored_predictions':len(decoded['predictions'])-len(kept)})
        save(directory/'validation_metrics.json',metrics)
        all_predictions.extend(kept);all_refs.extend(reference)
    overall=matcher.evaluate(all_predictions,all_refs,projection['mandatory'],projection['conditional'])
    data=ValidationInput(origin='INDEPENDENT_VALIDATION_CLAIM',partition='validation',
        pipeline_digest=config.pipeline_digest(),scoring_configuration_digest=config.checksum(),
        pre01_artifact_digest=ledger.pre01_artifact_digest,pre02_artifact_digest=ledger.record['integrity_digest'],
        tau_grid=TAU_GRID,rows=rows)
    save(run/'validation_input.json',data.model_dump(mode='json'))
    save(handover/'b4_mc_registered_procedure.json',{
        'generator':'numpy.random.Generator(numpy.random.PCG64(20260907))',
        'draws':1000,'stable_population_order':'ascending common ledger row_id UTF-8 lexical order',
        'per_draw':'permutation(N), without replacement; first k rows, k=P1 ACCEPT action volume',
        'ranking_inputs':'N and frozen IDs only; no scores, correctness or oracle outcomes',
        'risk':'reference-incorrect intents among first k divided by k, before adapter disposition',
        'strict_win':'P1 risk < draw risk; ties are not wins','zero_k':'not assessable',
        'required_strict_wins':950,'exact_equal_volume_expectation':'total incorrect population / N',
        'ranking_matrix':'materialise at R003, preserve NPZ and SHA-256'})
    result=select_validation(data,ledger.record,ledger)
    save(run/'pre03_selection.json',result)
    save(run/'validation_exact_metrics.json',overall)
    save(run/'excluded_prediction_disposition.json',ignored)
    summary={'stage':'PRE-03','status':result['selection_status'],'formal_validation_selection':True,
        'selected_tau':result['selected_tau'],'pages':len(plan['pages']),'gold_events':len(all_refs),
        'candidate_population':len(rows),'source_excluded_regions':6,'excluded_predictions':len(ignored),
        'exact_event':overall['exact_event'],'threshold_points':result['candidate_vector'],
        'configuration_digest':config.checksum(),'pre03_integrity_digest':result['integrity_digest'],
        'verification':'AI-assisted source preparation, actual HS/KQ team approval under D2; no independent blind review claimed.',
        'origin_token_note':'INDEPENDENT_VALIDATION_CLAIM is the legacy software schema token, not a claim of blind independent human verification.',
        'test_predictions_accessed':0,'pipeline_changed_after_validation':False,
        'excluded_prediction_policy':'Symmetric exclusion of predictions wholly contained within frozen source-ambiguous cells; boundary-spanning predictions remain scored.',
        'criterion':'nonzero ACCEPT; coverage >=0.80; zero accepted hard violations. Minimise risk, then maximise coverage, then smallest tau. No extra risk cap.'}
    save(handover/'formal_validation_result.json',summary)
    for filename,items in [('validation_page_counts.csv',page_counts),('validation_thresholds.csv',result['candidate_vector'])]:
        with (handover/filename).open('x',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(items[0]));writer.writeheader();writer.writerows(items)
    print(json.dumps(summary,ensure_ascii=True),flush=True)

if __name__=='__main__':main()
