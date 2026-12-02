"""Bounded development-only RQ3 diagnosis and actual-review intake.

No candidate inference, model generation or frozen-method changes.
"""
from pathlib import Path
from collections import Counter
import sys,json,argparse
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINAL,read,save,ref,sha
PUBLIC=OUT/'Source_Review_Followthrough_v1'
DEST=PRIVATE/'Source_Review_Followthrough_v1'
REVIEW_DATA=PRIVATE/'Source_Verification_544_v2/AI_Source_Assessments_544.json'


def diagnose():
    from backend.review.registration import RuntimeFeatures,routing_score
    from backend.review.selection import FrozenConfiguration,TAU_GRID
    config=FrozenConfiguration.model_validate(read(FINAL/'Selected_Runtime_Configuration.json')['configuration'])
    captures=sorted((ROOT/'data/private_review/Research_Phase3_20261201/recovery_v2').glob('*.json'))
    assert len(captures)==20
    rows=[];differences=[];states=Counter();original_harm=Counter();metadata=[]
    for path in captures:
        page=read(path);metadata.append(ref(path))
        for row in page['routing']:
            f=row.get('feature_indices')
            if f is None:raise ValueError('MISSING_DEVELOPMENT_FEATURE_TRACE')
            features=RuntimeFeatures(revision_digest=row['revision_digest'],**f)
            recomputed=routing_score(features,config.weights,config.penalty_weight)
            if (None if recomputed is None else float(recomputed))!=row['score']:
                differences.append({'page':page['page'],'ledger_id':row['ledger_id'],'stored':row['score'],'computed':str(recomputed)})
            eligible=row['gate_passed'] and not row['unresolved_soft_issue'] and row['score'] is not None
            rows.append({**row,'page':page['page'],'eligible':eligible})
            states[json.dumps(f,sort_keys=True)]+=1
        for c in page['calendar']:original_harm[c['state']+'/'+c['policy']]+=sum(r['harmful'] for r in c['rows'])
    points=[]
    for threshold in TAU_GRID:
        selected=[r for r in rows if r['eligible'] and r['score']>=threshold]
        points.append({'tau':threshold,'accepted':len(selected),'eligible':sum(r['eligible'] for r in rows),
            'accepted_hard_violations':sum(r['hard_violation'] for r in selected),
            'same_acceptance_set_as_tau050':{r['ledger_id'] for r in selected}=={r['ledger_id'] for r in rows if r['eligible'] and r['score']>=.5}})
    result={'scope':'DEVELOPMENT_ONLY_STORED_TRACE_RECOMPUTATION; NOT_NEW_SELECTION_OR_INDEPENDENT_EXPERIMENT',
        'pages':20,'development_rows':len(rows),'eligible':sum(r['eligible'] for r in rows),
        'score_counts':dict(Counter(str(r['score']) for r in rows)),
        'eligible_score_counts':dict(Counter(str(r['score']) for r in rows if r['eligible'])),
        'feature_vectors':[{'values':json.loads(key),'rows':n} for key,n in states.items()],
        'frozen_weights':list(config.weights),'frozen_penalty_weight':config.penalty_weight,
        'recomputed_scores_match':not differences,'mismatches':differences,'ten_threshold_diagnostic':points,
        'existing_development_calendar_harmful':dict(original_harm),'unchanged_existing_exact_event_metrics':
            {'tp':sum(read(p)['metrics']['exact_event']['tp'] for p in captures),
             'fp':sum(read(p)['metrics']['exact_event']['fp'] for p in captures),
             'fn':sum(read(p)['metrics']['exact_event']['fn'] for p in captures)},
        'source_inputs':metadata,'configuration':ref(FINAL/'Selected_Runtime_Configuration.json'),
        'code_references':[ref(ROOT/p) for p in ('backend/review/registration.py','backend/reconstruction/scoring.py','backend/research/spring2026_execution.py')],
        'root_cause':'Frozen weights(0,0,10000) select completeness minus capped penalty. Eligible development rows all have c1,penalty0; native confidence x0 is explicitly unknown, not fabricated. Recovery removes all development exact-event errors; two ambiguous venues remain separately blocked. There is no remaining eligible development error to demonstrate incremental selective superiority.',
        'defect_found':'NO_SCORE_PROPAGATION_OR_ARITHMETIC_DEFECT_IN_THE217_STORED_DEVELOPMENT_TRACES',
        'correction_applied':'NONE; replacing completeness-only ranking or using historical-calibration errors as training would be a substantive method change, not a bug fix.',
        'recommendation':'Finish the unchanged frozen independent evaluation honestly. A separate prospective study could learn/validate residual-error ranking from source-supported disagreement features on a genuinely disjoint development cohort and reserve a separate untouched test. Retain the same guarded comparator, omission loss and acceptance criteria; do not claim that this guarantees improvement.',
        'candidate_sources_or_predictions_used':False,'historical_calibration_outcomes_used_for_development':False,
        'new_RQ3_method_or_threshold_selected':False}
    save(PUBLIC/'RQ3_Development_Ranking_Diagnostic.json',result)
    print(json.dumps({k:result[k] for k in ('development_rows','eligible','score_counts','recomputed_scores_match','existing_development_calendar_harmful','unchanged_existing_exact_event_metrics')},indent=2))


def validate_actual_review(path,*,expected_role=None):
    """Validate a human-supplied export; never generate an approval or Gold."""
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:raise ValueError('DUPLICATE_REVIEW_KEY')
            obj[k]=v
        return obj
    data=json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
    expected=read(REVIEW_DATA);scope={r['record_id']:r for r in expected['records']}
    pages={p['source_class'] for p in expected['pages']}
    if data.get('version')!='actual-source-team-review-544-v1' or data.get('role') not in ('HS','KQ'):raise ValueError('REVIEW_VERSION_OR_ROLE')
    if expected_role and data['role']!=expected_role:raise ValueError('WRONG_REVIEWER_ROLE')
    if data.get('assessment_binding')!=ref(REVIEW_DATA):raise ValueError('ASSESSMENT_BINDING_CHANGED')
    proposal=PRIVATE.parent/'Source_First_Review/Source_First_Annotations_v2.json'
    if data.get('source_proposal_binding')!=ref(proposal):raise ValueError('ORIGINAL_PROPOSAL_BINDING_CHANGED')
    answers=data.get('records',{});page_answers=data.get('pages',{})
    if not isinstance(answers,dict) or not isinstance(page_answers,dict) or not set(answers)<=scope.keys() or not set(page_answers)<=pages:raise ValueError('REVIEW_SCOPE_MISMATCH')
    decisions={'ACCEPT_PROPOSAL','CORRECT','UNRESOLVED','EXCLUSION_PROPOSED'}
    for record_id,answer in answers.items():
        if not isinstance(answer,dict) or answer.get('decision') not in decisions:raise ValueError('INVALID_ACTUAL_DECISION')
        if answer['decision']!='ACCEPT_PROPOSAL' and not str(answer.get('notes','')).strip():raise ValueError('ACTUAL_DISPOSITION_REASON_REQUIRED')
    for name,answer in page_answers.items():
        if answer.get('decision') not in {'ACCEPT_PUBLISHED_GRID_SCOPE','CORRECTION_REQUIRED','UNRESOLVED'}:raise ValueError('INVALID_PAGE_DECISION')
        if answer['decision']!='ACCEPT_PUBLISHED_GRID_SCOPE' and not str(answer.get('notes','')).strip():raise ValueError('PAGE_DISPOSITION_REASON_REQUIRED')
    return {'actual_export':ref(Path(path)) if Path(path).is_relative_to(ROOT) else {'path':str(Path(path).resolve()),'sha256':sha(Path(path))},
        'role':data['role'],'actual_review_date_supplied':data.get('actual_review_date'),
        'record_decisions':len(answers),'page_decisions':len(page_answers),
        'complete':set(answers)==scope.keys() and set(page_answers)==pages,
        'corrections_or_open_dispositions':[k for k,a in answers.items() if a['decision']!='ACCEPT_PROPOSAL'],
        'accepted_unresolved_source_records':[k for k,a in answers.items() if a['decision']=='ACCEPT_PROPOSAL' and scope[k]['ai_proposed_annotation']['field_states']['lecturer']=='UNRESOLVED'],
        'source_bindings_verified':True,'gold_freeze_granted':False,'prediction_release_granted':False,
        'disclosure':'Human-supplied review export, not independent external verification. Acceptance of an UNRESOLVED annotation does not resolve the field or establish complete-schedule eligibility.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--actual-review',type=Path);args=parser.parse_args()
    PUBLIC.mkdir(exist_ok=True);DEST.mkdir(exist_ok=True)
    if args.actual_review:
        result=validate_actual_review(args.actual_review.resolve());save(DEST/(result['role']+'_actual_review_validated.json'),result)
        print(json.dumps(result,indent=2))
    else:diagnose()
