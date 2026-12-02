"""Consolidate completed source assessment and existing RQ evidence only."""
from pathlib import Path
import sys,json,csv,html,shutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_source_team_review import PUBLIC,DEST,REVIEW,OUT,PRIVATE,read,save,ref,sha


def run():
    source=read(PUBLIC/'AI_Source_Verification_Results.json');entry=read(PUBLIC/'Consolidated_Review_Entry.json')
    h=OUT.parent.parent;p2=h/'Research_Phase2_20261201';p3=h/'Research_Phase3_20261201'
    evidence=[p2/'Statistical_Results.json',p3/'Statistical_Results.json',OUT/'Actual_Statistical_Results.json']
    # Assessment of existing numerical records, no reruns or new criteria.
    rows=[
        {'RQ':'RQ1','RO':'RO1','hypothesis':'H1','technical_classification':'DESIRED_COMPARATIVE_GAIN_DEMONSTRATED_ON_DEVELOPMENT',
         'demonstrated':'P1 exact-event F1 1.0 vs strongest full-native B2 0.930876; gain0.069124, paired95% CI[0.037736,0.110577]. Token-matched gain0.190805 CI[0.066333,0.348624]. B1 zero remains visibly weak.',
         'remaining_gap':'Independent generalisation, baseline/input parity and released new-source raw versus source-assisted evaluation. Exposed development intervals are descriptive, not independent hypothesis confirmation.',
         'original_verdict':'Partially Supported','new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','evidence':str(evidence[0]),'desired_outcome_already_assured':'NO'},
        {'RQ':'RQ2','RO':'RO2','hypothesis':'H2','technical_classification':'MECHANISM_GAIN_DEMONSTRATED; FULL_DESIRED_H2_NOT_YET_DEMONSTRATED',
         'demonstrated':'Source-supported raw-axis joint reconstruction217TP vs independent77TP and interval-only79TP. F1 gain0.645161 CI[0.593137,0.697564] vs independent;0.635945 CI[0.586854,0.683721] vs interval-only.',
         'remaining_gap':'Original native P1 and B3 both217TP: no incremental gain there. Axis-component improvement does not establish the full original H2 conjunction of CVR reduction, recall noninferiority, group coverage, precision/F1/gross-loss and FFPR guards on matched complete schedules. These are substantive missing tests, not just independent repetition.',
         'original_verdict':'Not Supported','new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','evidence':str(evidence[0]),'desired_outcome_already_assured':'NO'},
        {'RQ':'RQ3','RO':'RO3','hypothesis':'H3','technical_classification':'DESIRED_MATCHED_SELECTIVE_SUPERIORITY_NOT_YET_DEMONSTRATED',
         'demonstrated':'Phase3 source recovery reaches0/237 HFSL per state, but matched forced also0. Historical29-page recovery improves F1 89.58%→95.44%; coverage302/307, risk9/302, zero accepted hard violations and full-ledger1000/1000 MC wins.',
         'remaining_gap':'Historical recovered selective/forced both14/336 HFSL empty and9/336 existing-correct. Every score1.0: full-ledger MC advantage includes mandatory source rejection, not score ranking. Strict HFSL gain over the matched safeguarded comparator is absent. Independent validation alone cannot turn these ties into demonstrated superiority.',
         'original_verdict':'Not Supported','new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','evidence':str(evidence[2]),'desired_outcome_already_assured':'NO'},
        {'RQ':'RQ4','RO':'RO4','hypothesis':'H4','technical_classification':'TECHNICAL_SUBSET_DEMONSTRATED; DESIRED_HUMAN_USEFULNESS_OUTCOME_INSUFFICIENT_EVIDENCE',
         'demonstrated':'Frozen Phase3 delivers20/20 validator-approved recommendations, zero external calls, warm mean7.324s. Model minimum-load optimal9/20 vs strong deterministic20/20; paired optimality difference−0.55 CI[−0.75,−0.35].',
         'remaining_gap':'Technical delivery and synthetic preference tests do not establish substantive AI usefulness or independently checked factuality. Actual eligible80 primary ratings and517 claim checks are not supplied;40 active-comparator supplementary ratings remain separate. No-window cases0 in the20-source cohort are N/A, not pass. Optimality is a negative diagnostic, not the original usefulness endpoint. At least Partially Supported cannot be promised from execution success alone.',
         'original_verdict':'Not Supported','new_independent_verdict':'NOT_ASSESSABLE_MISSING_HUMAN_EVIDENCE','evidence':str(evidence[1]),'desired_outcome_already_assured':'NO'}]
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    reviewpath=ROOT/entry['entry']['path']
    downloads=PRIVATE.parent/'Execution_Resolution/Review_Package_Downloads.html'
    actions=f'''# Remaining actual human actions — consolidated544-source review

Use `{reviewpath}`. This is one role-selectable review for HS and KQ, reusing the existing38 page evidence views. Each reviewer selects their own role, reviews the prepared source evidence, and exports their own JSON. AI assessments are prefilled; actual decisions, dates and confirmations are blank. No new supervisor approval or historical review is requested.

1. **HS and KQ:544 new annotations and38 page decisions.** Start with48 source discrepancies:34 proposed unique course-legend lecturer additions and14 proposed UNRESOLVED lecturer dispositions where multiple staff are printed but the cell assigns none uniquely. An acceptance refers to the AI-proposed annotation/disposition, shown separately from the unchanged original proposal. Acceptance of UNRESOLVED does not establish a unique lecturer or automatically qualify the record/schedule for release. Resolve actual source dispositions under the existing policies, retaining genuine unknowns. The other496 are proposed source-supported acceptances.102 records have nontrivial associations; these attention categories overlap. Verify page enumeration, class/group applicability and dependencies. Structural completeness does not establish individual enrolment or actual effective dates. The controlled7–13December2026 week remains an evaluation assumption, not institutional fact. Source history stays documented/UNKNOWN where appropriate. No owner permission record is fabricated. No need to repeat old217/1034 approvals or the excluded development group.
2. **Independent RQ4 claim checker:** use Claim_Checker in `{downloads}` for the unchanged517 context-bound units/1474 occurrences. Return actual checks and resolve discrepancies before lock. Independence is from primary claim preparation; do not substitute Gold approval.
3. **Two eligible RQ4 raters:** use R1_Primary/R2_Primary in that existing page:40 ratings each,80 primary total. Preserve original completed-semester timetable experience and exclusions for implementation, annotation, source verification and claim-check involvement. Active-comparator supplements are20 each,40 additional; do not pool them into primary H4. No actual returned judgements have been supplied in this request.
4. **Authorised R004 operator:** complete the ten actual institutional retrieval fixtures and actual spoken screen-reader observations. Existing controlled HTTP/privacy/keyboard/contrast/TARC evidence is reused. Credentials remain in the authorised local flow.

After actual source confirmations, complete correction/adjudication, applicable completeness/dependency dispositions, parser/input compatibility, Gold/input/threshold seals and branch release. Use the existing source-only group reserve for the first20 eligible complete schedules, never recommendation quality or available windows. The new544 proposals are NOT frozen Gold yet. No candidate predictions were accessed. RQ3 matched superiority and RQ4 human usefulness are not already established merely because source review is pending.
'''
    for target in (OUT/'Human_Action_Checklist.md',h/'Human_Action_Checklist.md'):
        shutil.copy2(target,PUBLIC/('Previous_'+('Root_' if target.parent==h else '')+target.name))
        if target.parent==OUT:target.write_text(actions,encoding='utf-8')
        else:
            old=target.read_text(encoding='utf-8');target.write_text('# Current source review and actual actions\n\nUse [the consolidated544-source checklist](Research_Final_Freeze_20261201/Prospective_Execution_v1/Human_Action_Checklist.md).48 concrete lecturer-source discrepancies are now prefilled for disposition. Older checklist content below is retained history.\n\n'+old,encoding='utf-8')
    body=''.join('<section><h2>'+r['RQ']+' / '+r['hypothesis']+'</h2><p><strong>'+html.escape(r['technical_classification'])+'</strong></p><p>'+html.escape(r['demonstrated'])+'</p><p>Remaining gap: '+html.escape(r['remaining_gap'])+'</p><p><a href="'+Path(r['evidence']).as_uri()+'">Exact existing statistical evidence</a></p></section>' for r in rows)
    report=f'''<!doctype html><meta charset="utf-8"><title>544-source assessment and actual RQ outcome gaps</title><style>body{{font:16px/1.6 system-ui;max-width:1050px;margin:35px auto;padding:20px;color:#173144}}pre{{white-space:pre-wrap}}section{{border-top:1px solid #bac7cf;margin-top:22px}}</style>
<h1>544-source review completed at the AI-assisted preparation level</h1><p>38 candidate pages,24 provisional dependency groups.496 existing proposals are source-supported at this machine-assisted level.48 need actual team disposition:34 single-lecturer course-legend additions proposed and14 multi-staff UNRESOLVED states proposed. Original proposal values remain unchanged.102 records have nontrivial associations and are prioritised; these categories overlap. All544 proposed fields, reasons, corrections and exact source links are available in one consolidated interface.</p>
<p><a href="{reviewpath.as_uri()}">Open the one consolidated HS/KQ review</a>. Actual human fields and dates remain blank. Actual Chrome verification loaded544 AI assessments and38 page decisions with zero human answers and no automatic approval. No held-out predictions or new research experiments were executed.</p>
<p>The source-only geometry cross-check found no unmatched grid blocks and reproduced24 components. This is not proof that unobserved dependencies do not exist. Published seven-day grid coverage is not institutional/student completeness. Actual D2 confirmation, dispositions and applicable release checks remain necessary. The superseded initial machine preparation is preserved; it missed legend staff when a cell was blank and is not the current review basis.</p>
<h1>Have the desired RQ outcomes already been demonstrated?</h1><p>No blanket “all targets achieved, only formal validation pending” conclusion is justified. The following assessment uses completed experiments only. No algorithms, methodology, success criteria or frozen methods were changed. Original verdicts remain RQ1 Partially Supported, RQ2–RQ4 Not Supported; independent new-source outcomes remain unassessed. RO implementation progress is distinct from H1–H4 support.</p>{body}
<p><a href="RQ_RO_Hypothesis_Evidence_Verdict.csv">Updated outcome matrix</a> · <a href="AI_Source_Verification_Results.json">Actual source-check findings</a> · <a href="../Human_Action_Checklist.md">One current action checklist</a></p>
<p>RQ4/R004 continue through the existing unchanged reviewer/operator materials. No actual new judgements, live retrievals or spoken observations have been supplied; their results remain unavailable. No model generation or repeated experiment was needed for this assessment. Thesis and frozen application code remain unchanged.</p>'''
    with (PUBLIC/'Source_Review_and_RQ_Assessment.html').open('x',encoding='utf-8') as f:f.write(report)
    rootmatrix=h/'RQ_RO_Evidence_Gap_Matrix.md';shutil.copy2(rootmatrix,PUBLIC/'Previous_Root_RQ_RO_Evidence_Gap_Matrix.md')
    rootmatrix.write_text('# Current technical versus independent evidence assessment\n\n[Latest544-source assessment and RQ outcome gaps](Research_Final_Freeze_20261201/Prospective_Execution_v1/Source_Verification_544_v2/Source_Review_and_RQ_Assessment.html). RQ1 comparative development gain is demonstrated; full H2 remains incomplete; matched H3 superiority is not demonstrated; H4 technical delivery is demonstrated but human usefulness remains unassessed. No verdict upgrade or new experiment.\n\n'+rootmatrix.read_text(encoding='utf-8'),encoding='utf-8')
    save(PUBLIC/'Review_Reproducibility_Manifest.json',{'source_assessment':ref(DEST/'AI_Source_Assessments_544.json'),
        'entry':ref(reviewpath),'interface_verification':ref(PUBLIC/'Actual_Review_Interface_Verification.json'),
        'existing_statistical_evidence':[ref(p) for p in evidence],
        'preparation_code':[ref(ROOT/'tools'/name) for name in ('research_source_team_review.py','research_source_team_review_template.html','research_source_review_validate.py','research_source_review_handover.py')],
        'review_outputs':[ref(p) for p in sorted(PUBLIC.iterdir()) if p.is_file()],
        'new_RQ_experiments_executed':0,'protected_candidate_predictions_accessed':0,'actual_approvals_generated':0,
        'application_or_algorithm_changes':False,'thesis_changes':False,
        'reproduction':'python -X utf8 -B tools/research_source_team_review.py (exclusive outputs; reproduce in a new output version, not over preserved artifacts). No reconstruction/model or protected-inference command is invoked.'})
    print('Published consolidated review, actual48-source-discrepancy findings, current action checklist and evidence-based RQ assessment. No new research experiment.')


if __name__=='__main__':run()
