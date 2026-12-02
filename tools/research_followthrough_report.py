"""Publish bounded follow-through findings; reuse actual existing experiments."""
from pathlib import Path
import sys,json,csv,html,shutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_source_review_followthrough import OUT,PRIVATE,PUBLIC,DEST,read,save,ref


def run():
    diagnostic=read(PUBLIC/'RQ3_Development_Ranking_Diagnostic.json')
    previous=OUT/'Source_Verification_544_v2';entry=read(previous/'Consolidated_Review_Entry.json')
    with (previous/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    details={
        'RQ1':('Development comparative gain demonstrated; final Supported verdict not yet established.','No new independent test: actual new Gold/eligibility/input compatibility and release still pending.','Retain frozen Phase2 P1 and strongest B2; run paired raw/source-assisted independent evaluation after genuine release, without tuning on its outcomes.'),
        'RQ2':('Joint-axis mechanism gain demonstrated; complete desired H2 conjunction not yet established.','Original native P1/B3 still tie. Component results alone do not establish full CVR/noninferiority/FFPR criteria on matched complete schedules. New independent evaluation incomplete.','Retain frozen source-supported joint-axis methods and matched controls; measure all original guards and complete-schedule outcomes. Report any zero-headroom original contrast separately, not as constraint superiority.'),
        'RQ3':('Desired strict matched selective-abstention superiority not demonstrated.','All215 eligible development scores1.0; two unresolved rows0.875 remain blocked. All217 scores correctly propagated. Recovery leaves no eligible development errors; ten thresholds accept identical sets. Historical selective/forced also tie, with nonzero residual loss.','Complete the frozen evaluation honestly. If further research is justified, separately preregister residual-error ranking with source-disagreement/recovery features and disjoint development plus untouched evaluation data. Do not change this frozen run, train on historical calibration/test errors or weaken the guarded control.'),
        'RQ4':('Technical delivery subset demonstrated; desired at-least-Partially-Supported conclusion remains unestablished.','Actual independent claim lock and eligible usefulness ratings missing; strong deterministic optimality comparator outperforms model9/20 vs20/20. Optimality is a negative diagnostic, not a substitute for original usefulness judgement.','Finish existing517-unit independent claim checks and80 primary usefulness ratings; keep40 active-comparator ratings supplementary and original eligibility/aggregation. Evaluate real human value before proposing another model change.')}
    for r in rows:
        r['latest_target_assessment'],r['remaining_exact_gap'],r['recommended_next_solution']=details[r['RQ']]
        r['new_independent_formal_validation_complete']='NO'
        r['new_independent_results_generated_this_task']='NO'
        if r['RQ']=='RQ3':r['additional_development_diagnostic']=str(PUBLIC/'RQ3_Development_Ranking_Diagnostic.json')
        else:r['additional_development_diagnostic']='Not rerun; unchanged completed evidence reused.'
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    status={'source_review_entry':entry['entry'],'source_review_scope':'Existing544-record/38-page package reused unchanged.',
        'actual_new_HS_KQ_submissions_received_in_this_task':0,'actual_new_RQ4_submissions_received_in_this_task':0,
        'human_input_requested':'One consolidated asynchronous request for actual source-review scope/exports and RQ4 returned-file paths; no prior D1-D7 or amendment reconfirmation.',
        'genuine_remaining_source_dispositions':{'unique_legend_lecturer_proposals':34,'multi_staff_UNRESOLVED_proposals':14,'source_supported_unchanged_proposals':496,'page_scope_decisions':38},
        'release':'NOT_GRANTED: pending actual new source confirmation/adjudication, completeness/dependency disposition, parser/input compatibility and Gold/input seals.',
        'candidate_independent_inference_executed':0,'formal_experiments_repeated':0,
        'RQ3_development_only_diagnostic':ref(PUBLIC/'RQ3_Development_Ranking_Diagnostic.json'),
        'human_review_intake_code':ref(ROOT/'tools/research_source_review_followthrough.py'),
        'RQ4_parallel_route':'Existing20-output cohort can be rated/claim-checked independently of new544 source release. No actual returned judgement is fabricated.',
        'R004_parallel_route':'Existing controlled tests reused; ten authorised real institutional fixtures and actual spoken screen-reader observations still need the real operator. New-source Gold is not their dependency.',
        'unchanged_applicable_approvals':'D1-D7 and confirmed AM-20261201-EXEC-01 retained; no extra supervisor approval introduced.'}
    save(PUBLIC/'Actual_Execution_and_Remaining_Inputs.json',status)
    sections=''.join('<section><h2>'+r['RQ']+' / '+r['hypothesis']+'</h2><p><strong>'+html.escape(r['latest_target_assessment'])+'</strong></p><p>'+html.escape(r['demonstrated'])+'</p><p>Exact gap: '+html.escape(r['remaining_exact_gap'])+'</p><p>Recommended solution: '+html.escape(r['recommended_next_solution'])+'</p><p>Formal new independent validation: incomplete. Original verdict: '+html.escape(r['original_verdict'])+'.</p></section>' for r in rows)
    review=(ROOT/entry['entry']['path']).as_uri()
    report=f'''<!doctype html><meta charset="utf-8"><title>STAIR source-review follow-through and actual RQ evidence</title><style>body{{font:16px/1.6 system-ui;max-width:1100px;margin:35px auto;padding:20px;color:#183346}}section{{border-top:1px solid #bbc7ce;margin-top:22px}}pre{{white-space:pre-wrap}}</style>
<h1>Source_Verification_544_v2 follow-through</h1><p>The existing544-record review is unchanged and <a href="{review}">ready for actual HS/KQ review/export</a>. No actual new confirmations or eligible RQ4 judgement files have been supplied in this task. An instruction to obtain approval is not approval. Nothing is recorded as approved and no candidate predictions are accessed.</p>
<p>Pending actual source decisions:496 source-supported proposals,34 proposed single-legend lecturer additions,14 proposed multi-staff unresolved dispositions, and38 source-page completeness/applicability decisions. Acceptance of an unresolved annotation is not unique resolution or complete-schedule eligibility. Use the existing source-only reserve; never select schedules by available study windows or recommendation results.</p>
<h2>Completed bounded RQ3 development diagnosis</h2><p>Recomputed all217 stored development ranking scores from their frozen feature vectors and configuration. All217 match.215 eligible rows have x0,r1,c1,penalty0 and score1.0. Two unresolved venue rows have c0.875 and remain separately gated. All ten thresholds select the same215 rows. Existing development evidence remains217TP/0FP/0FN and selective/forced both0/237 harmful states per initial condition. No score-propagation bug was found, no weight or algorithm changed, and no completed calendar replay was repeated.</p>
<p>The selected weights(0,0,10000) score completeness minus penalty. Unknown native recognition confidence is deliberately not fabricated. A complete but incorrect payload can therefore remain highly ranked; hard structural validity is not proof of semantic correctness. This is a feature/selection limitation, not evidence that lowering thresholds or bypassing guards would help. Historical calibration outcomes were not used as training data.</p>
<h2>Execution and parallel branches</h2><p>No new independent experiment is scientifically eligible before the actual new Gold/dispositions and release checks. RQ4 human evaluation on the existing20 outputs and authorised R004 observations can proceed independently of that new-source release, but cannot be performed by inventing human responses or institutional observations. Their existing interfaces and output bindings are reused.</p>
<p>A validated human-export intake is implemented as research tooling only. Four synthetic intake tests passed: empty drafts cannot freeze/release, changed bindings are rejected, unexplained corrections are rejected, and accepting an unresolved annotation retains the source eligibility issue. These tests are not human research evidence or R004 certification.</p>
<h1>Targets versus actual evidence</h1>{sections}
<p>Exact existing evidence and statistical intervals are retained in <a href="RQ_RO_Hypothesis_Evidence_Verdict.csv">the updated RQ/RO/H/evidence matrix</a>. No independent RQ verdict is upgraded. RO implementation progress is distinct from hypothesis support. No optimisation cycle was initiated; frozen RQ1/RQ2 and all core methods, safeguards, acceptance criteria and thesis files are unchanged.</p>
<p><a href="RQ3_Development_Ranking_Diagnostic.json">Actual217-row development diagnosis</a> · <a href="Actual_Execution_and_Remaining_Inputs.json">Execution status and exact inputs</a> · <a href="Review_Intake_Test_Log.txt">Actual intake test log</a></p>'''
    with (PUBLIC/'Actual_Followthrough_Report.html').open('x',encoding='utf-8') as f:f.write(report)
    checklist=OUT/'Human_Action_Checklist.md';shutil.copy2(checklist,PUBLIC/'Previous_Human_Action_Checklist.md')
    text=checklist.read_text(encoding='utf-8');checklist.write_text('Current follow-through: the existing544-record package is unchanged. Actual new HS/KQ confirmation/export and eligible RQ4 judgement paths have been requested; none are supplied yet in this task. Use the exact review below. No additional supervisor approval or historical re-review is required. Development-only score diagnosis found no propagation defect; it does not grant test release.\n\n'+text,encoding='utf-8')
    h=OUT.parent.parent;matrix=h/'RQ_RO_Evidence_Gap_Matrix.md';shutil.copy2(matrix,PUBLIC/'Previous_Root_Evidence_Matrix.md')
    prefix='Research_Final_Freeze_20261201/Prospective_Execution_v1/Source_Review_Followthrough_v1/'
    matrix.write_text('# Latest bounded follow-through\n\n[Updated RQ/RO/H target assessment and exact evidence]('+prefix+'Actual_Followthrough_Report.html). All217 development scores recompute correctly; frozen ranking supplies no eligible score separation. No new independent inference or verdict upgrade. Actual source/rater confirmations remain pending.\n\n'+matrix.read_text(encoding='utf-8'),encoding='utf-8')
    save(PUBLIC/'Reproducibility_Manifest.json',{'new_tools':[ref(ROOT/p) for p in ('tools/research_source_review_followthrough.py','tools/research_followthrough_report.py','tests/test_source_review_intake.py')],
        'development_inputs':diagnostic['source_inputs'],'configuration':diagnostic['configuration'],
        'output_records':[ref(p) for p in sorted(PUBLIC.iterdir()) if p.is_file()],
        'source_review_reused':entry,'actual_source_review_changes':False,
        'method_changes':False,'test_predictions_accessed':0,'human_approvals_fabricated':0,'thesis_changes':False,
        'reproduction':'Development diagnosis: python -X utf8 -B tools/research_source_review_followthrough.py; exclusive outputs, use a new output version for reproduction. Actual export intake: same tool --actual-review PATH_TO_REAL_REVIEW.json. Intake validates a supplied export; it cannot invent approval, adjudicate an ambiguous field, freeze Gold or release inference.'})
    print(str(PUBLIC/'Actual_Followthrough_Report.html'))


if __name__=='__main__':run()
