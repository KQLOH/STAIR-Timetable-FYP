"""Publish actual execution evidence, preserving prior records and thesis files."""
from pathlib import Path
import sys,json,csv,html,shutil
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINAL,FINALPRIVATE,read,save,ref,sha


def write(path,text):
    with path.open('x',encoding='utf-8') as stream:stream.write(text)


def run():
    stats=read(OUT/'Actual_Statistical_Results.json');agreement=read(OUT/'Confirmed_Amendment_Agreement.json')
    # Close adapter development BEFORE loading candidate review metadata below.
    sources=[ROOT/p for p in ('tools/research_source_standardiser.py','tools/research_source_materialiser.py',
        'tests/test_research_source_standardiser.py')]
    save(OUT/'Standardiser_Development_Freeze.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'source':[ref(p) for p in sources],'literal_expansion_results':ref(OUT/'Standardiser_Development_Results.json'),
        'materialisation_results':ref(OUT/'Standardiser_Materialisation_Results.json'),
        'actual_browser_results':ref(OUT/'Standardiser_Materialised_Browser_Results.json'),
        'test_log':ref(OUT/'Targeted_Test_Log.txt'),'test_sources_accessed_during_development':0,
        'test_proposals_used_for_adapter_development':False,'core_methods_changed':False,
        'restriction':'No further adapter adjustments based on candidate source/Gold/predictions. Raw and source-assisted arms must remain paired and identically shared across baselines.'})
    separation=read(OUT/'Prospective_Source_Separation.json');groups=separation['test_candidate_groups']
    classes=sorted(c for g in groups for c in g['source_classes'])
    proposals=FINALPRIVATE/'Source_First_Review/Source_First_Annotations_v2.json'
    records=read(proposals)['records'];subset=[r for r in records if r['source_class'] in classes]
    groupids={g['dependency_group'] for g in groups}
    reserve=read(FINALPRIVATE/'Execution_Resolution/Conditional_RQ4_Group_Reserve_Order.json')['group_reserve_order']
    reserve=[r for r in reserve if r['group'] in groupids]
    assert len(classes)==38 and len(groupids)==24 and len(subset)==544
    save(OUT/'Candidate_Review_Scope_and_Release.json',{'status':'NEW_SOURCE_TEAM_VERIFICATION_PENDING_NOT_RELEASED',
        'agreed_amendment':ref(OUT/'Confirmed_Amendment_Agreement.json'),'adapter_sealed_before_candidate_metadata_read':ref(OUT/'Standardiser_Development_Freeze.json'),
        'source_first_proposals':ref(proposals),'source_first_csv':ref(FINALPRIVATE/'Source_First_Review/Source_First_Annotations_v2.csv'),
        'existing_review_entry':ref(FINALPRIVATE/'Source_First_Review/Review_Start_HS_KQ.html'),
        'review_only_source_classes':classes,'new_records_requiring_actual_review':len(subset),
        'record_ids':[r['record_id'] for r in subset],'development_sources_excluded':['FA26-BCS-A','FA26-BCS-B'],
        'test_candidate_groups':24,'candidate_pages':38,'actual_new_verified_records':0,
        'actual_new_independent_predictions':0,'historical_approvals_reused_only_for_unchanged_historical_labels':True,
        'RQ4_source_only_reserve_priority':reserve,'RQ4_selection':'First20 eligible complete groups in preserved priority, first eligible complete source in within-group priority. Never inspect recommendation quality/windows to decide eligibility.',
        'RQ4_selected_eligible_complete_schedules':0,
        'remaining_release_requirements':['Actual D2 team confirmation/corrections of the new544 proposals, source completeness/applicability and documented/unknown access history.',
            'Resolve dependency links, excluding entire components linked to the two development pages; seal eligible source/Gold and input rendering.',
            'Bind the agreed historical operating point and frozen code/adapter into applicable new-source release; never bypass original Spring2026-specific verifier with false metadata.'],
        'unresolved_source_format_limit':'Shared literal association/reflow is verified on development only. It does not prove that frozen course/lecturer/venue segmentation generalises. Preserve actual failures and raw comparison in released evaluation.'})
    save(OUT/'Current_Execution_State.json',{'current_amendment_agreement':'CONFIRMED_BY_USER_STATEMENT',
        'authoritative_agreement':ref(OUT/'Confirmed_Amendment_Agreement.json'),
        'initial_pending_record_preserved':ref(OUT/'Amendment_Agreement_Status.json'),
        'actual_supervisor_agreement_date':None,'actual_external_communication_record':None,
        'historical_selection':'COMPLETE_AGREED_POST_EXPOSURE_CALIBRATION','selected_tau':stats['selected_tau'],
        'new_source_release':'NOT_RELEASED','new_independent_predictions':0,
        'no_new_approval_requested':'D1-D7 and AM-20261201-EXEC-01 reused; no invented signature or date.'})
    risks=stats['risk_selection']
    review=FINALPRIVATE/'Execution_Resolution/Review_Package_Downloads.html'
    checklist=f'''# Remaining actual actions after the agreed execution

AM-20261201-EXEC-01 is agreed on the explicit user-provided supervisor confirmation. D1–D7 and all unchanged historical Gold approvals are reused. No approval date, signature or communication is invented. The earlier pending amendment record is preserved as history, not the current status.

1. **HS and KQ — new-source verification only:** use the existing `{FINALPRIVATE/'Source_First_Review/Review_Start_HS_KQ.html'}` and `Source_First_Annotations_v2.csv`. Review only the38 sources/544 record IDs listed in `Candidate_Review_Scope_and_Release.json`; do not repeat the two development pages or old217/1034 labels. Confirm/correct source fields, source absence, printed geometry, publication completeness, class/group applicability and dependencies. Known source inspections are disclosed; undocumented earlier access remains UNKNOWN. No personal blindness or owner permission is invented. This review is team source verification under D2, not usefulness rating or independent claim checking. Actual new confirmations have not been supplied.
2. **Eligible claim checker — existing Phase3 outputs only:** open Claim_Checker via `{review}`. Return actual context/source-bound decisions for517 consolidated units (1474 occurrence links), resolving discrepancies before the required claim lock. The checker must be independent of primary claim preparation. Do not use obsolete1121-unit instructions or label machine suggestions as checked.
3. **Two eligible usefulness raters:** use R1_Primary and R2_Primary in the same existing download page:40 actual ratings each,80 primary total. Each must meet original completed-semester timetable experience and have no implementation/corpus annotation/source verification/claim-check participation. R1/R2 Supplement each require20 additional active-comparator ratings,40 supplementary total, kept separate from primary H4. HS/KQ approvals are not these ratings. Preserve actual identities/eligibility and output hashes; no score imputation.
4. **Authorised R004 operator:** provide/run the ten actual institutional retrieval fixtures through the authorised local account/session, and record actual spoken screen-reader output. Credentials remain private. Existing controlled HTTP/privacy, keyboard/contrast and TARC results are reused and cannot substitute for these observations.

After item1, technical release work binds the eligible source/dependency groups, actual Gold, raw/standardised rendered artifacts, frozen adapter/core and historical tau. Select the first20 eligible complete RQ4 schedules in the preserved source-only group reserve; if fewer20 qualify, report the shortage without favourable-window selection. Candidate predictions remain unopened until release. No additional general review cycle or supervisor signature is requested.
'''
    write(OUT/'Human_Action_Checklist.md',checklist)
    matrix=[
        {'RQ':'RQ1','RO':'RO1','hypothesis':'H1','original_verdict':'Partially Supported','latest_independent_verdict':'NOT_ASSESSABLE_NO_RELEASED_NEW_GOLD',
         'new_actual_evidence':'Historical recovery293TP14FP14FN vs275TP32FP32FN; not competitive-baseline or independent H1 evidence.',
         'retained_evidence':'Research_Phase2_20261201/Statistical_Results.json; strong full-native B2 retained','next_required':'Released eligible new source/Gold; paired raw/source-assisted baseline evaluation.'},
        {'RQ':'RQ2','RO':'RO2','hypothesis':'H2','original_verdict':'Not Supported','latest_independent_verdict':'NOT_ASSESSABLE_NO_RELEASED_NEW_GOLD',
         'new_actual_evidence':'No new R002 inference; Phase2 A01 source-supported intervention preserved; original P1/B3 tie remains.',
         'retained_evidence':'Research_Phase2_20261201/deferred_full_page_results.json','next_required':'Released matched candidate/domain comparisons and20 actual complete schedules.'},
        {'RQ':'RQ3','RO':'RO3','hypothesis':'H3','original_verdict':'Not Supported','latest_independent_verdict':'NOT_ASSESSABLE; HISTORICAL_FULL_H3_NOT_MET',
         'new_actual_evidence':'Historical coverage302/307; risk9/302; zero accepted hard violations; MC1000/1000 full-ledger wins. Recovered selective/forced tie at14/336 empty and9/336 existing. All scores1.0.',
         'retained_evidence':'Prospective_Execution_v1/Actual_Statistical_Results.json','next_required':'Eligible independent matched tests. Strict HFSL superiority remains required; no criteria relaxation.'},
        {'RQ':'RQ4','RO':'RO4','hypothesis':'H4','original_verdict':'Not Supported','latest_independent_verdict':'NOT_ASSESSABLE_MISSING_ACTUAL_HUMAN_EVIDENCE',
         'new_actual_evidence':'No new generation: preserved20/20 valid Phase3 deliveries,9/20 model optimal vs20/20 deterministic. Actual returned ratings/checks not supplied.',
         'retained_evidence':'Research_Phase3_20261201/Statistical_Results.json and unchanged517-unit review bundles','next_required':'Actual eligible ratings, independent claim lock and no-window N/A disclosure; new cohort separately verified/released.'}]
    with (OUT/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(matrix[0]));w.writeheader();w.writerows(matrix)
    recovery=stats['extraction_contrast'];calendar=stats['calendar']
    rows=''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]))+'</td>' for k in ('method','initial_state','policy','harmful','oracle_rows','HFSL','descriptive_group_CI95'))+'</tr>' for r in calendar)
    report=f'''<!doctype html><meta charset="utf-8"><title>STAIR actual agreed execution results</title>
<style>body{{font:16px/1.6 system-ui;max-width:1150px;margin:35px auto;padding:18px;color:#142d43}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #bbc8d0;padding:7px;text-align:left}}pre{{white-space:pre-wrap}}img{{max-width:100%}}</style>
<h1>Actual execution after AM-20261201-EXEC-01 agreement</h1>
<p>The supervisor agreement is recorded from the user's explicit statement and bound to the original amendment hash. No approval date or communication was invented. The frozen Phase2/3 core and thesis are unchanged. These are disclosed historical calibration and matched component results, not new independent formal performance claims.</p>
<h2>Completed final-version historical selection</h2><p>29 pages,29 source dependency groups,307 existing verified references; ten thresholds evaluated and ten feasible under the unchanged selection gates. Selected tau0.50. Accepted302/307 (98.3713%); incorrect9/302 (2.9801% risk); accepted hard violations0. All ten thresholds tie because all307 ranking scores are1.0. Selection is frozen for prospective evaluation, not live calendar authorisation or an original independent PRE03 pass.</p>
<h2>Actual recovery and matched calendar evaluation</h2><p>No recovery275TP/32FP/32FN, micro-F189.5765%; source recovery293TP/14FP/14FN,95.4397%. Paired whole-group bootstrap F1 difference{recovery['micro_F1_difference']:.6f},95% interval{recovery['paired_group_CI95']}.10000 replicates,PCG64seed20260905. This contrast isolates the recovery component on historical data; it is not a new P1-versus-B2 baseline comparison.</p>
<table><tr><th>Method</th><th>Initial state</th><th>Policy</th><th>Harmful</th><th>Oracle rows</th><th>HFSL</th><th>Descriptive95% group interval</th></tr>{rows}</table>
<p>The336-row denominator includes307 required source events and29 no-action remainders. Missing required events remain harmful in the empty-calendar condition. Existing correct calendars preserve rejected events. Mandatory source/approval/adapter safeguards are retained in both policies. The equal-volume full-ledger diagnostic wins{risks['MC_strict_wins']}/1000, but this includes mandatory source gating. Within the eligible ledger the selective/forced arms tie, as do their HFSL values: no isolated score-ranking or abstention superiority is demonstrated. Historical H3 is not fully met; independent H3 remains unassessed.</p>
<img src="Historical_HFSL.png" alt="Historical harmful final-state loss by recovery and initial calendar state">
<h2>Execution correction and source-only adapter</h2><p>The initial historical calendar wrapper filtered excluded sessions from events/routing but not the planner bundle, shifting entry IDs. Its calendar rows are invalidated and retained. V2 synchronises all three lists; the threshold vector is identical. Neither the frozen production planner nor the source oracle was changed. The initial missing optional token-cache failure and targeted payload diagnostics are preserved privately.</p>
<p>On only FA26-BCS-A/B,30/30 exact code/group legend associations expand without fuzzy matching, typed candidates, Gold input or temporal resolution. The first fixed-height rendering clipped titles and retained text; this failure is preserved. Generic normal-flow reflow yields30/30 visible expansions and80/80 retained text nodes inside their blocks in actual offline Chrome checks. Both transformations restore exact original bytes. Ten targeted tests pass. HTML visibility does not certify print/image ingestion or full frozen parser compatibility; raw/standardised conditions must remain paired, and source-assisted findings cannot be advertised as raw-OCR superiority. The adapter is sealed before candidate review metadata is reused.</p>
<h2>Independent test and human evidence boundaries</h2><p>Two probe-group pages are development-only.38 pages/24 provisional source groups (544 new proposals) remain candidate-test-only, with no candidate inference. Actual new D2 verification/completeness/dependency dispositions and applicable source/Gold/input release are missing. The original29/65 allocation is not claimed fulfilled. No new model experiment, human rating, institutional retrieval or spoken observation is invented. Existing20/20 Phase3 valid model deliveries and9/20 versus20/20 optimality comparison are reused; their missing human evidence remains missing.</p>
<h2>RQ/RO conclusions</h2><p>Original verdicts remain RQ1 Partially Supported; RQ2–RQ4 Not Supported. No new independent verdict is upgraded. RO implementation/evaluation progress is distinct from hypothesis support. The new calibration and recovery evidence strengthen the technical account while identifying the remaining all-tied selective-policy limitation. All four RQs, original acceptance standards, strong baselines and safety requirements remain.</p>
<p><a href="Actual_Statistical_Results.json">Actual statistics and intervals</a> · <a href="RQ_RO_Hypothesis_Evidence_Verdict.csv">RQ/RO/H matrix</a> · <a href="Human_Action_Checklist.md">Only remaining actual human actions</a> · <a href="Reproduction_Instructions.txt">Reproduction and evidence status</a></p>
'''
    write(OUT/'Actual_Execution_Report.html',report)
    write(OUT/'Reproduction_Instructions.txt',f'''ACTUAL EXECUTION, NOT A NEW INDEPENDENT TEST
Code: tools/research_historical_calibration.py --correct-calendar-alignment
Analysis: tools/research_prospective_analysis.py
Source adapter: python -X utf8 -B -m tools.research_source_standardiser
Representation reflow: python -X utf8 -B tools/research_source_materialiser.py
Actual browser visibility: python -X utf8 -B tools/research_standardiser_browser_check.py --materialised
Targeted tests: python -X utf8 -B -m pytest tests/test_research_source_standardiser.py -q

Outputs use exclusive creation to preserve evidence. Do not run completed publishers over existing files. For an independent reproduction use a separate workspace/output version, copying the original historical inputs and source-only development copies byte-for-byte. The initial calendar wrapper outputs are retained but superseded by v2 solely for the diagnosed list-alignment defect; old threshold arithmetic remains unchanged.
Raw historical records: {PRIVATE/'historical_pages_v2'} (29 JSON files)
Source-authored oracle: {PRIVATE/'historical_source_oracle.json'} (336 rows)
Frozen selected point: {OUT/'Frozen_Historical_Operating_Point.json'}
All numeric CIs are paired whole-source-group percentile bootstrap10000 seed20260905, descriptive on exposed data. MonteCarlo1000 full-ledger permutations seed20260907, ascending ledger IDs. Scores are ranking values, not calibrated probabilities.

No protected candidate command is provided as an ungated shortcut. New-source eligibility, actual544-record team verification, completeness/dependencies, Gold/derived input seal and applicable release must precede inference. Original core source hashes and all previous results are preserved. No thesis modifications.
''')
    files=[ROOT/p for p in ('tools/research_historical_calibration.py','tools/research_historical_payload_diagnostic.py','tools/research_prospective_execute.py',
        'tools/research_source_standardiser.py','tools/research_source_materialiser.py','tools/research_standardiser_browser_check.py',
        'tools/research_prospective_analysis.py','tools/research_prospective_handover.py','tests/test_research_source_standardiser.py')]
    seal=read(FINAL/'Selected_Implementation_Seal.json')
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in seal['source'])
    save(OUT/'Execution_Reproducibility_Manifest.json',{'code':[ref(p) for p in files],
        'selected_core_unchanged':True,'selected_core_seal':ref(FINAL/'Selected_Implementation_Seal.json'),
        'public_results':[ref(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.suffix in {'.json','.csv','.html','.png','.txt','.md'}],
        'private_replays':[ref(p) for p in sorted((PRIVATE/'historical_pages_v2').glob('*.json'))],
        'actual_candidate_predictions':0,'actual_new_human_approvals_fabricated':0,'thesis_files_modified':False})
    # Preserve the full old summary before adding a narrow current-results link.
    backup=OUT/'Previous_Root_Handover';backup.mkdir()
    handover=OUT.parent.parent
    prefix='Research_Final_Freeze_20261201/Prospective_Execution_v1/'
    for name in ('Human_Action_Checklist.md','RQ_RO_Evidence_Gap_Matrix.md','Final_Technical_Report.html'):
        original=handover/name;shutil.copy2(original,backup/name);text=original.read_text(encoding='utf-8')
        if name.endswith('.html'):
            notice=f'<section><h2>Latest agreed execution —1December2026</h2><p><a href="{prefix}Actual_Execution_Report.html">Actual historical calibration, matched recovery/calendar results and source-adapter evidence</a>. Original report below is preserved historical evidence. No new independent verdict is claimed.</p></section>'
            at=text.find('<h1>');text=text[:at]+notice+text[at:]
        else:
            notice=f'# Latest agreed execution —1December2026\n\nSee [{"remaining actual actions" if name.startswith("Human") else "current RQ/RO/H evidence matrix"}]({prefix}{"Human_Action_Checklist.md" if name.startswith("Human") else "RQ_RO_Hypothesis_Evidence_Verdict.csv"}). Amendment agreement is confirmed; historical29/307 final-version calibration selectedtau0.50. New38-page/24-group test release remains pending actual new-source verification. The following content is preserved historical material; its obsolete claim-unit counts or earlier pending-agreement status must not be treated as current.\n\n'
            text=notice+text
        original.write_text(text,encoding='utf-8')
    print(json.dumps({'historical_calibration':'COMPLETE','tau':stats['selected_tau'],'candidate_pages':38,'candidate_groups':24,
        'new_records_requiring_actual_team_verification':len(subset),'adapter_core_separation':'FROZEN','core_hashes_unchanged':True,'report':str(OUT/'Actual_Execution_Report.html')},indent=2))


if __name__=='__main__':run()
