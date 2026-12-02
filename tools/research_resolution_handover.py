"""Close bounded dataset resolution and parallel executable research tasks."""
from pathlib import Path
import sys,json,csv,shutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import OUT,PRIVATE,FINAL,FINALPRIVATE,read,save,ref,sha


def write(name,text):
    with (OUT/name).open('x',encoding='utf-8') as f:f.write(text)


def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def main():
    eligibility=read(OUT/'Dataset_Eligibility_Decision.json');precision=read(OUT/'Allocation_and_Precision_Results.json')
    reviews=read(OUT/'Portable_Review_Bundles.json');prior=read(FINAL/'Final_Experimental_Evidence.json')
    # Fixed-policy external validation is evaluated as a prospective option only.
    save(OUT/'Prospective_Alternative_Assessment.json',{
        'recommendation_now':'Use the already verified existing20-schedule outputs for actual original RQ4 human review; keep original-family RQ1-3 claims/gates intact. Do not request574web-record reviews for primary extraction.',
        'strongest_new_source_use':'Conditional RQ4-only20complete-source-group extension;25provisional groups available. Review only selected eligible source references after actual new-source/scope agreement. Candidate reserve first20representatives have271proposed records, not20verified schedules.',
        'if_only_current_sources_available':'The strongest defensible broader fallback is a prospectively agreed fixed-method/fixed-policy external-validity study on all25groups, with the source-format shift explicit. This preserves more test information than using5groups for unstable calibration. It is not a same-family replacement or a pass of the original PRE03/H3validation requirement.',
        'fixed_policy_fallback':{'groups':25,'pages':40,'threshold':'.50 would be fixed prospectively, not selected from these outcomes',
            'new_threshold_search':False,'new_optimizer_training':False,
            'estimand':'Performance of the already fixed system on a new HTML/browser-print, course-code/legend population; not the original body-title PDF population.',
            'required_agreement':'New source population/format, fixed operating point instead of a new29page threshold-selection set, branch-release separation and claim wording must be explicitly agreed/frozen before predictions. Preserve numeric safety/performance criteria and disclose unassessed original validation terms.',
            'not_equivalent':'A25group independent external test has poorer precision than original64test groups. Original H1-H3 criteria cannot be retrospectively redefined or declared passed by an amended estimand. Negative/inconclusive outcomes remain possible.'},
        '5_20_option':{'validation_groups':5,'validation_pages':6,'test_groups':20,'test_pages':34,
            'decision':'Not preferred: imprecise calibration, fewer independent test units and no solution to source-format mismatch.'},
        'nested_CV':'Not preferred for the original final-system claim: fold-dependent thresholds estimate a different procedure. Do not treat folds as independent replications.',
        'original_29_65_feasibility':'No original-family new class PDF was recovered in the stopped bounded search. The40new-format pages do not count as40eligible primary pages; need an actual94eligible-page frame/group-compatible allocation or an expressly approved different study.',
        'statistical_precision':precision['precision'],'F1_power':'No claim of equal power to detect.01micro-F1. Counts alone do not supply an effect-variance/power estimate. Exact group-failure limits are illustrative, not event/HFSL guarantees or new H3 acceptance rules.',
        'approved_or_executed':False,'new_independent_outcomes':0})
    matrix=[]
    original=list(csv.DictReader((FINAL/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8')))
    latest={
        'RQ1':('Phase2 preserved; new-format pool held out of primary eligibility; no new same-family outcome.',FINAL.parent/'Research_Phase2_20261201/Statistical_Results.json'),
        'RQ2':('Phase2 A01 mechanism evidence and original P1/B3 parity retained; no source-format adaptation.',FINAL.parent/'Research_Phase2_20261201/deferred_full_page_results.json'),
        'RQ3':('Phase3 recovery/selective and forced parity0/237per state retained; no new threshold or artificial errors.',FINAL.parent/'Research_Phase3_20261201/Statistical_Results.json'),
        'RQ4':('Phase3 delivery20/20;minimum-load9/20 versus deterministic20/20. Portable80primary+40optional ratings/517checks ready; actual answers0.',OUT/'Portable_Review_Bundles.json')}
    for r in original:
        matrix.append({'RQ':r['RQ'],'RO':r['RO'],'hypothesis':r['hypothesis'],'original_verdict':r['original_verdict'],
            'selected_candidate_status':latest[r['RQ']][0],'exact_evidence_path':str(latest[r['RQ']][1]),
            'new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','new_protocol_revision_applied':False})
    csvsave('RQ_RO_Hypothesis_Evidence_Verdict.csv',matrix)
    save(OUT/'Actual_Completed_Work_and_Results.json',{
        'frozen_methods_changed':False,'bounded_search':{'initial_candidate_probes':4,'canonical_TLS_retry':1,'indexed_PDF_completion_probes':2,
            'four_query_search_completed':True,'PDF_files_recovered':0,'further_source_search_stopped':True,'TLS_verification_disabled':False},
        'source_eligibility_resolved':'No40web-source substitution for primary original-family extraction; conditional RQ4/external-validity use only, not released.',
        'dataset_review_request_held':'Do not request all574reviews yet; resolve exact new-scope eligibility before new Gold verification.',
        'allocation_calculated':{'validation_pages':6,'validation_groups':5,'test_pages':34,'test_groups':20,'activated':False},
        'portable_review_prepared':{'unique_claim_checks':517,'source_pages_minimised_to':20,'primary_ratings':80,'optional_active_comparator_ratings':40,
            'actual_claim_reviews':0,'actual_usefulness_scores':0,'all_original_occurrences_preserved':1474,
            'source_page_copy_render_matches':20,'archives':5},
        'actual_browser_verification':ref(OUT/'Offline_Review_Browser_Verification.json'),
        'new_R004_verification':read(OUT/'R004_New_Success_Path_Privacy_Results.json'),
        'existing_experimental_statistics_reused':ref(FINAL/'Final_Experimental_Evidence.json'),
        'new_independent_formal_performance_experiments':0,'reason':'No eligible new original-family frame/actual new Gold/source agreement/release. Actual human judgement not supplied. Existing approved RQ4 review and local R004 checks proceed independently; no requirement was bypassed.'})
    statuses=[
        ('New source search','COMPLETED_BOUNDED','4queries;4initialprobes+1certificate-validretry+2indexedprobes;0PDFrecovered;stop.'),
        ('40-source eligibility','RESOLVED_FOR_CURRENT_PROTOCOL','Not a primary original-family substitute; no574review request. ConditionalRQ4/external-validity use requires source-scope agreement.'),
        ('29validation/65test','NOT_FULFILLED','No new eligible original-family class pages. Current40page/25group different-format frame cannot be treated as94eligible pages.'),
        ('RQ4 existing human evaluation','TECHNICALLY_READY; ACTUAL_PEOPLE_PENDING','2portable primary bundles,80real scores required;517context-bound checks with20source pages. New dataset acquisition is not a prerequisite.'),
        ('RQ4 active deterministic control','NUMERIC_RESULTS_REUSED; OPTIONAL_HUMAN_SUPPLEMENT_READY','Retain20/20load-optimal comparator;40additionalscores only under applicable actual study scope. Do not omit the control from AI added-value claims.'),
        ('R004 success-path privacy','COMPLETED_LOCAL_CONTROLLED','2/2successfulHTTP200analysisroutesCache-Control:no-store;mockprovider0actualmodel/externalcalls,0calendarwrites. Prior5errorprobes not repeated.'),
        ('R004 remaining external/accessibility','ACTUAL_FIXTURES/OBSERVATION_MISSING','0/10authorised institutional fixtures; no actual spoken-output observation. Existing15/15contrast and7adverse tests retained in measured scope.'),
        ('Review reproducibility','COMPLETED','5portableZIPs;20/20source-page pixel matches;3actual browser roles loaded with empty answers/name/date;6targeted tests passed.'),
        ('PRE01-03/R000/new R001-003/R006','NOT_RELEASED','No new eligible source/verifiedGold/applicable agreement and release. Historicalvalid evidence retained; no new formal output fabricated.')]
    csvsave('Branch_Completion_Status.csv',[{'branch':a,'status':b,'actual_evidence_or_missing_input':c} for a,b,c in statuses])
    paths={b['role']:str(ROOT/b['archive']['path']) for b in reviews['bundles']}
    write('Human_Action_Checklist.md',f'''# Current actions only — supersedes earlier requests, preserves their evidence

**Do not ask HS/KQ to review all574Fall2026annotations now.** The source-format assessment comes first. Do not repeat unchanged217/1034Gold review or D1–D7approvals.

1. **Source holder / student / supervisor: one data-and-scope resolution.** For the original primary study, obtain the actual official class-body-title PDF/archive and truthful access/dependency evidence sufficient for29validation+65test pages; the bounded current search recovered none. Search snippets/dead URLs are not data. If no such source is reasonably obtainable, agree explicitly whether to retain RQ1–RQ3's existing evidence as their scope limit and use the40sources for RQ4 only, or adopt a separately labelled25group fixed-policy external-validity study. The latter changes population/format and validation estimand; preserve original numerical criteria and do not call it a same-family PRE03 replacement. Do not silently approve it or restart source searching. Only after actual scope eligibility is resolved should HS/KQ verify the selected new references. The outcome-independent conditional RQ4 reserve could limit a20group review to271proposed records, subject to actual completeness/eligibility, rather than all574. Undocumented access stays unknown.
2. **Two genuinely eligible RQ4 raters: return actual scores now, independently of new sources.** Give each only their primaryZIP: R1={paths['R1_Primary']}; R2={paths['R2_Primary']}. Extract and open Start_Review.html. Each supplies40original-condition scores, reasons, identity guesses/confidence and actual eligibility/name/date. Existing implementation/annotation/source-verification/claim-checking participants cannot serve as these raters. Additional20scores per person use the SupplementZIP only under applicable agreed active-comparator scope. Do not delay the original80for unrelated new-data work; do not fabricate either set.
3. **Actual independent claim/window checker: return the517judgements.** Bundle={paths['Claim_Checker']}. It includes20relevant original source pages and controlled context, hides AI suggested labels and condition keys, retains all1474occurrence mappings, and asks only actual verification/correction/judgement. The reviewer must be independent of primary claim-scoring preparation under original§3.6.1; this is separate from D2team Gold review and does not reinstate an external-Gold verifier. Negative cases require source-based reason and critical-field disposition. No names, dates or judgements are prefilled. Retain original exports for import/lock and resolve genuine discrepancies against source.
4. **Authorised R004 operator / accessibility observer: supply only the missing real evidence.** Execute the original10authorised institutional-retrieval fixtures in the approved local environment and record actual spoken screen-reader behaviour. Do not send credentials/tokens or substitute publicCOMSATSdownloads for authenticatedTARUMTretrieval. Existinglocal/privacy/contrast/safety results and the new2successful-response cache checks are reused. No new signatures or retrospective approval dates are requested.

All other executed work/results are in Actual_Completed_Work_and_Results.json. Frozen methods/criteria remain intact. New formal performance outcomes and actual human judgements remain unavailable until these exact inputs exist.
''')
    write('Review_Return_and_Reproduction.md','''# Portable actual-review workflow and reproducibility

Use Portable_Review_Bundles.json for exact private archive paths/hashes. Send each actual reviewer only their directZIP. All source/output content is unchanged; the researcher-only condition/import manifest is not packaged for raters. RaterPrimary bundles contain40items per person (80original scores); supplements add20each only under applicable scope. Claim_Checker contains517atomic/context-bound units, with source references reduced to20original pages;20/20same-renderer pixel matches at0.5scale verify the copied page renditions. Those are source-copy checks, not institutional completeness or human factuality judgements.

Extract the wholeZIP and open Start_Review.html. No server, login or commands are needed for reviewers. Every decision, name, review date and eligibility attestation starts blank. Save drafts/export actualJSON; resume by choosing the savedJSON. Partially answered reviews remain partial. No score is imputed. A selected SUPPORTED/CONTRADICTED/UNVERIFIABLE label is a person's actual judgement only after that person supplies it; the interface has no suggested/default label. Dates are entered by the reviewer, not inferred from download time.

Researcher import: `python -B tools/research_review_import.py --review "ACTUAL_RETURNED_JSON" --out "NEW_PRIVATE_RECORD.json"`. This validates source/version/role, duplicates, label/rating range, supplied date, eligibility and critical negative judgements. It preserves the original export and requires a new output file. It does not auto-create Gold approval, fullH4support or institutional identity verification. Do not feed synthetic tests as human evidence. Real negative/corrected claims retain original proposals/occurrences and require resolution against the packet before final scoring lock.

OriginalH4arithmetic remains tools/research_final_human_analysis.rating_statistics: mean two rater scores/differences within schedule, then median20schedules; bootstrapPCG64seed20260909/10000replicates; missing values,N/A and weighted-kappa rules unchanged. The active deterministic comparison is additional and cannot be silently pooled withC1. Keep all1474original condition occurrences for scoring;517is a review-workload reduction, not a replacement denominator.

Six targeted new workflow/precision tests actually passed; Review_Workflow_Tests.txt. Chrome executed3representative roles and observed empty decision/name/date and0answers; fiveZIPs passed integrity/key-exclusion checks. This is verification of research forms, not R004appWCAGconformance or a human assessment. R004_New_Success_Path_Privacy_Results.json contains2actualHTTP200/no-store tests on invented input with a mock provider. No model, real source, account or calendar operation was used.

Do not rerun exclusive-create scripts over evidence. Use a fresh output namespace for reproduction. Bounded_Source_Search.json and its completion-budget/transport files retain exact URLs/failures, with TLSnever disabled. Frozen source/model/criteria remain the previous Final_Freeze_Manifest.json; only source eligibility, review infrastructure and independent missing local verification were added. No new prediction was run on the40candidate sources and no method was adapted to them.
''')
    write('Dataset_Resolution_and_Recommendation.md','''# Resolved eligibility and strongest feasible route

The40captured timetables are genuine official public sources and the574source annotations remain useful proposals. They are not thereby eligible for the original primary extraction population. New cells contain course codes and lecturer lines; titles occur in a separate legend. The frozen Phase2 cell-body constructor has neither that legend binding nor that separate teacher-line interpretation. This is established by source/contract inspection, not by scoring the candidates. Do not run protected predictions or revise methods on them merely to determine whether this format passes. No574record primary Gold review is requested at this stage.

The bounded source search used four targeted official-domain queries, three public-class siblingURLprobes, the indexedVehariclassURL, one certificate-valid canonical-host retry and two actually indexed Lahore faculty/roomPDFprobes. All reachablePDFpaths returned404; the originalVeharihost hadTLSfailure and its canonical retry404. Search-index text does not establish an available official file. TLSwas not disabled. No new matching-family PDF was acquired. Stop searching rather than repeat guessed URLs or invoke unavailable authenticated accounts.

Primary recommendation: preserve originalRQ1–RQ3population/29–65allocation and frozen methods. Ask the source holder for the actual class PDF/archive/access record; no web-source substitute or source-history claim is manufactured. Complete existingRQ4human evaluation now. This is the strongest immediately executable independent component work and does not depend on newGold.

Conditional new-source use: RQ4can consume manually verified complete schedules without claiming the image extractor understands the new layout.25provisional groups can in principle support20source-group schedules, with eligibility/completeness verified first and generation/window results excluded from selection. The frozen source-only reserve priority could reduce review to271records across20representatives; this is not20already eligible schedules and is not final allocation approval. Keep the new term/source application and existing-source-hash review boundary explicit.

Prospective fallback if primary sources cannot be obtained: a fixed-method/fixed-policy external-validity evaluation on all25groups is scientifically more informative than using5groups to recalibrate and20to test, provided the new format/population and fixed operating point/branch-release amendments are actually agreed before outcomes. This estimates a different, narrower stated claim; it cannot retrospectively pass an original validation requirement or guarantee SupportedH1–H3. A5group/20group alternative was actually computed:6validationpages/34testpages. It retains group separation and one threshold, but calibration precision is weak. Nested/cross-fitted evaluation estimates another procedure and is not equivalent to one frozen final system. No alternative was applied.

For independent group-failure indicators with0observed failures, exact one-sided95%upper limits are45.1%(n=5),13.9%(n=20),11.3%(n=25), versus about4.6%for64groups. These are planning illustrations, not predicted results, event/HFSLbounds or new acceptance criteria. Independence is conditional on actual source audit; page count is not group count. Sample counts alone cannot establish power for the original.01micro-F1margin. A smaller study may provide valid evidence with wider uncertainty, but cannot honestly be advertised as equally precise or be selected after seeing favourable outcomes.

Original academic standard is maintained by retaining the mathematical hypotheses, baseline strength, complete omission/error accounting and release gates. The statistical cost and changed estimand of a feasible alternative are disclosed rather than masked. No claim of empirical superiority over Ng's benchmark follows from source acquisition or review preparation.
''')
    write('Final_Execution_Resolution_Report.html','''<!doctype html><meta charset="utf-8"><title>STAIR execution resolution</title><style>body{font:17px/1.6 system-ui;max-width:1000px;margin:40px auto;padding:20px}h1,h2{color:#234b66}</style>
<h1>Completed bounded resolution and parallel research work</h1><p>SelectedPhase2/Phase3methods and alloriginal criteria/safety controls remain unchanged. No further optimisation or new development phase. Thesis unchanged.</p>
<h2>Dataset eligibility resolved before new verification</h2><p>Do not request all574HS/KQreviews for a primary replacement. The40web/browser-print timetables are a new course-code/legend format outside the established original-family input contract. They remain conditionalRQ4/external-validity sources, not released primaryGold. No candidate prediction was accessed.</p><p>The stopped bounded search recovered0officialPDFs: class siblings404, indexedfaculty/roomPDFs404, VehariTLSfailure with certificate-valid canonical retry404. Original29validation/65test allocation is not fulfilled. The40different-format pages cannot count toward94primaryeligible pages.</p>
<h2>Actual allocation and precision analysis</h2><p>A seeded, group-separated alternative was computed:6pages/5validationgroups and34pages/20testgroups, not activated. Illustrative0-failed-group95%upper limits:45.1%for5,13.9%for20,11.3%for25. These are group-planning quantities, not actual modelerrorrates or new risk gates. The strongest current route is existingRQ4human completion; conditional20groupRQ4source extension after eligibility/scope agreement. If an alternate broader study is necessary, all25groups under a prospectively fixed policy provide more test information than weak5groupcalibration, but must be labelled external validity with a changed population/validation estimand. No protocol amendment was silently applied.</p>
<h2>Independent branches actually advanced</h2><p>Created5portable offline reviewZIPs around unchanged source/output hashes:80original ratings across2raters,40optional active-comparator ratings,517unique claim checks preserving1474occurrences. The checker receives only the20relevant source pages;20/20copied-page rendering matches. AI suggestions/true condition keys are excluded; no answers,names,dates or eligibility confirmations are supplied.</p><p>Chrome actually loaded3representative review roles with empty fields/0answers.5ZIPs passed integrity/key-exclusion checks.6targeted workflow/precision tests passed. Added actualR004success-response privacy verification:2/2HTTP200analysisroutes returnedCache-Control:no-store. Mockprovider only;0actualmodel/externalcalls/0calendarwrites. Earlier5error-path checks and successful15/15contrast/7adverse tests were not rerun.</p>
<h2>Formal results and remaining genuine inputs</h2><p>No new independent formal performance result is claimed. ExistingPhase2development/RQ3recovery/RQ4model results remain authoritative in their original scopes. The selectedmodel's20/20validated delivery and9/20minimum-load score versus20/20deterministic are retained, not relabelled preference satisfaction. Actual human scores/claimchecks remain0.</p><p>Human_Action_Checklist.md is the current sole action list: exact dataset/source-scope resolution;2eligible raters;eligible independent claim/window checker;10authorised institutional fixtures and spoken-output observation. No repeated unchangedGold orD1–D7review. The current checklist supersedes earlier574review requests, preserving their evidence.</p>
<p>Read Actual_Completed_Work_and_Results.json, Allocation_and_Precision_Results.json, Branch_Completion_Status.csv, RQ_RO_Hypothesis_Evidence_Verdict.csv, Portable_Review_Bundles.json and Review_Return_and_Reproduction.md. Originalverdicts remain unchanged; new independent verdicts are not assessable. No target verdict is assumed.</p>''')
    write('Document_Chat_Update.md','''# Current evidence update — no thesis rewrite

This subdirectory supersedes earlier ACTION REQUESTS in the final-freeze handover; historical files/results remain unchanged. Do not request574new-source Gold reviews before source-format/scope eligibility. Do not describe40new timetables as94eligible primary pages,574proposals as verifiedGold, or unsuccessfulHTTPsearches as retrievedPDFdatasets.

Chapter5may add actual source-resolution/limitations and2newlocalR004success-cachechecks (2/2HTTP200,no-store,mockprovider). Do not call offline review-browser checks appaccessibilityconformance. Reuse original15/15contrast/7adverse/error-path/TARCresults in their actual measured scope; realinstitutional0/10and actualspokenscreenreader remain unavailable.

ForRQ4, unchanged selectedPhase3outputs are ready for real review independently of new data. Newportablebundles minimise manual work; no actualscore/claim judgement exists yet.517unique reviews preserve1474condition occurrences and the original scoringdenominators.80primaryratings remain the original two-condition requirement;40extraD ratings are a separateactive-comparator scope. Never present empty fields or machineproposals as actualhuman evidence.

Chapter6must distinguish originalverdicts from newselected-candidate/component status. The computed6/34page split with5/20groups and the25groupfixed-policy alternative are not approved/executednewformalstudies. Precisionfigures are planning bounds for0failures under independentgroups, not experimentalaccuracy or H3riskcertification. Preserve the fourRQ/ROidentity and originalnumericcriteria.
''')
    # Small scientific planning figure; no simulated/estimated experimental scores.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from tools.research_resolution_analysis import precision as bound
    ns=[5,20,25,64];fig,ax=plt.subplots(figsize=(8,4.6));ax.bar([str(n) for n in ns],[100*bound(n) for n in ns],color='#426c94')
    ax.set_xlabel('Independent source groups (assumption)');ax.set_ylabel('One-sided95%upper group-failure limit (%)')
    ax.set_title('Precision illustration with ZERO observed group failures\nPlanning only — no new experiment outcomes')
    fig.tight_layout();fig.savefig(OUT/'Group_Precision_Planning.png',dpi=180);plt.close(fig)
    # New helpers/forms are separate from frozen application/prediction code.
    sources=[ROOT/'tools/research_execution_resolution.py',*sorted((ROOT/'tools').glob('research_resolution*.py')),
             *sorted((ROOT/'tools').glob('research_review*.py')),ROOT/'tests/test_research_review_workflow.py']
    snapshot=PRIVATE/'helper_source_snapshot'
    for path in sources:
        target=snapshot/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
    final=read(FINAL/'Selected_Implementation_Seal.json')
    # New work did not alter any selected method. This is a necessary new-work
    # preservation check, not rerunning original programme audits/tests.
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in final['source'])
    save(OUT/'Resolution_Evidence_Manifest.json',{'frozen_methods':ref(FINAL/'Final_Freeze_Manifest.json'),
        'frozen_method_source_unchanged':True,'helper_sources':[ref(p) for p in sources],'helper_snapshot':str(snapshot),
        'public_evidence':[ref(p) for p in sorted(OUT.iterdir()) if p.is_file()],
        'review_archives':[b['archive'] for b in reviews['bundles']],'private_metadata':[ref(p) for p in sorted(PRIVATE.glob('*.json'))],
        'formal_protocol_revision_applied':False,'candidate_predictions_run':0,'actual_human_judgements_created':0,'thesis_modified':False})
    shortcut=FINAL/'CURRENT_EXECUTION_HANDOVER.md'
    with shortcut.open('x',encoding='utf-8') as f:f.write('Current follow-up: Execution_Resolution/Final_Execution_Resolution_Report.html and Execution_Resolution/Human_Action_Checklist.md. Earlier574review requests are held pending source eligibility; all historical evidence remains unchanged. Frozenmethods are intact.\n')
    print('Completed bounded source/eligibility/allocation resolution, portable actual-review workflow,2newR004checks and final evidence map. No new independent outcome or human judgement fabricated.')

if __name__=='__main__':main()
