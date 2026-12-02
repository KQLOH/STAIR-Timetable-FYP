"""Final evidence consolidation and new-source review access; no inference."""
from pathlib import Path
from collections import Counter
import csv,html,json,sys,shutil
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,P2,P3,P4,read,save,sha,ref


def write(name,text):
    with (OUT/name).open('x',encoding='utf-8') as stream:stream.write(text)


def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def main():
    seal=read(OUT/'Selected_Implementation_Seal.json')
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in seal['source'])
    reference=read(PRIVATE/'Source_First_Review/Source_First_Annotations_v2.json');records=reference['records']
    resolved=read(OUT/'Resolved_Source_Gold_Preparation.json');groups=read(PRIVATE/'Source_First_Review/Proposed_Dependency_Groups_v2.json')['groups']
    probe=read(OUT/'Browser_Print_Probe.json')['records'];prints=read(OUT/'Browser_Print_Renditions.json')['records'];prints+=probe
    assert len(prints)==40 and all(r['pages']==1 for r in prints)
    # Easy access to ONLY new evidence requiring actual D2 team verification.
    folder=PRIVATE/'Source_First_Review';index=[]
    for name in sorted({r['source_class'] for r in records}):
        subset=[r for r in records if r['source_class']==name]
        cols=['record_id','day_of_week','start_time','end_time','course_code','course_name','lecturer','section','session_type','venue']
        body=''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]) if r[k] is not None else 'SOURCE_ABSENT')+'</td>' for k in cols)+'</tr>' for r in subset)
        evidence=''.join('<details><summary>'+html.escape(r['record_id'])+'</summary><pre>'+html.escape(json.dumps(r['source_evidence'],ensure_ascii=False,indent=2))+'</pre></details>' for r in subset)
        page=f'''<!doctype html><meta charset="utf-8"><title>{name} — source review</title><style>body{{font:16px/1.5 system-ui;margin:25px}}table{{border-collapse:collapse}}td,th{{border:1px solid #bbb;padding:6px}}pre{{white-space:pre-wrap}}iframe{{width:100%;height:65vh;border:1px solid #aaa}}</style>
<h1>{name}: new source-first proposals</h1><p>Not verified Gold. Compare the actual captured publication below with every proposed row and its source pointer. The source-name legend is part of the publication. Absent explicit session type is not inferred from a lab venue. Explicit cell lecturer is retained when it is a member of the course's aggregate staff list. Actual HS/KQ fields remain empty.</p>
<p><a href="../new_intake_sources/{name}.html">Captured full HTML</a> | <a href="../browser_print_renditions/{name}.pdf">Browser print rendition</a> (not an institution-issued PDF)</p><iframe src="../browser_print_renditions/{name}.pdf"></iframe>
<table><thead><tr>{''.join('<th>'+c+'</th>' for c in cols)}</tr></thead><tbody>{body}</tbody></table><h2>Exact supporting source evidence</h2>{evidence}'''
        with (folder/(name+'_review.html')).open('x',encoding='utf-8') as stream:stream.write(page)
        index.append(f'<li><a href="{name}_review.html">{name}</a> — {len(subset)} proposed records</li>')
    with (folder/'Review_Start_HS_KQ.html').open('x',encoding='utf-8') as stream:
        stream.write('''<!doctype html><meta charset="utf-8"><title>New source verification — HS/KQ</title><style>body{font:18px/1.6 system-ui;max-width:1000px;margin:35px auto}</style><h1>New Fall2026 source-first verification</h1><p>Only these new40 sources/574 proposals need new actual verification. Do not repeat any unchanged Spring2026/217/1034 record review. All actual approval fields are empty. Verify each field, source absence, geometry, class/group applicability and publication completeness. The proposed dependency groups and controlled calendar week need actual scope confirmation; no source claims actual class-specific effective dates or unlisted makeup/holiday exceptions.</p><p>Open each case, compare source and proposed rows, and record actual HS/KQ decisions/corrections in Source_First_Annotations_v2.csv or provide a truthful scoped confirmation after review. No additional signature form or invented date is required. An actual confirmation must bind this exact CSV/hash. Structural seven-day coverage is not by itself proof of institutional/student completeness.</p><ol>'''+''.join(index)+'</ol>')
    # Source audit is a documented proposal, with known versus unknown history.
    audit=[]
    for r in prints:
        name=r['source_class'];items=[x for x in records if x['source_class']==name]
        audit.append({'source_class':name,'source_html_sha256':r['source_html']['sha256'],'rendition_pdf_sha256':r['derived_pdf']['sha256'],
            'source_version':'2026-11-30 (published heading; not a per-class effective-date assertion)',
            'source_usage_category':'PUBLIC_INSTITUTIONAL_TIMETABLE_WEB_PUBLICATION','new_content_acquired_after_method_freeze':True,
            'known_prior_exposure':'Class index identifiers seen in Phase3; actual per-class content first captured by this recorded acquisition; no experimental predictions run.',
            'undocumented_prior_access':'UNKNOWN','source_owner_licence_or_permission_record':'NOT_CREATED; user authorised public research acquisition, not fabricated owner permission.',
            'records':len(items),'source_first_annotation_status':'PREPARED_NOT_HUMAN_VERIFIED',
            'full_week_geometry':'Seven source day rows and24 clock columns accounted; publication/student completeness still needs actual source review.',
            'original_family_compatibility':'PENDING: new web/print variant uses course codes in cells and full titles in legend; different from original body-title PDF input.',
            'dependency_group':next(g['dependency_group'] for g in groups if name in g['source_classes']),
            'release_status':'NOT_RELEASED'})
    csvsave('Candidate_Source_Audit.csv',audit)
    save(OUT/'Source_Eligibility_and_Partition_Status.json',{'sources':40,'proposed_source_groups':25,'proposed_sessions':574,
        'actual_team_verified_sessions':0,'independent_predictions':0,'original_development_reused_pages':20,
        'original_validation_pages_required':29,'original_test_pages_required':65,'candidate_deficit_against_94_new_pages':54,
        'partition_frozen':False,'reason':'No automatic count reduction, source-family substitution or fabricated eligibility. Current40-source pool alone cannot satisfy29+65. Shared-session groups must remain intact.',
        'RQ4_cohort':'25 provisional groups could support a20-group source-based cohort only AFTER actual completeness/dependency eligibility and applicable new-term protocol agreement. No20 eligible schedules or independent source verification is falsely recorded.',
        'family_difference':'HTML-derived browser prints are actual source renditions, not the institution-issued aSc PDF. Full course names are in a legend, not cell bodies. Frozen source acquisition reads measured cell bodies; do not adapt on these protected sources or claim generalisation before an approved eligible test.',
        'bounded_source_search':'Official homepage/calendar/class selector and40 new-intake sources acquired. Four targeted official Fall2026 PDF searches returned no indexed result; no matching original-family official PDF was found in this bounded search.',
        'new_Gold_review_entry':ref(folder/'Review_Start_HS_KQ.html'),'records_binding':ref(folder/'Source_First_Annotations_v2.csv')})
    # Reuse existing numerical results without presenting another execution.
    p2=read(P2/'Statistical_Results.json');p3=read(P3/'Statistical_Results.json');p4=read(P4/'Statistical_Results.json')
    save(OUT/'Final_Experimental_Evidence.json',{'classification':'CONSOLIDATED_ACTUAL_EXISTING_RESULTS; NO_NEW_INDEPENDENT_INFERENCE',
        'selected_methods':'RQ1/RQ2 Phase2; RQ3 Phase3; RQ4 Phase3. Phase4 interpreter excluded.',
        'RQ1_RQ2':{'statistics':ref(P2/'Statistical_Results.json'),'paired_comparisons':ref(P2/'Paired_Comparisons.csv'),
            'P1_native_TP':217,'P1_native_FP':0,'P1_native_FN':0,'capable_full_native_B2_TP':202,'capable_full_native_B2_FP':15,'capable_full_native_B2_FN':15,
            'token_matched_B2_TP':176,'token_matched_B2_FP':42,'token_matched_B2_FN':41,
            'axis_intervention':'Independent77TP; interval-only79TP; joint217TP. Original native P1/B3 still tied. Development only.'},
        'RQ3':{'reused_statistics':ref(P3/'Statistical_Results.json'),'recovery':p3['recovery'],
            'calendar':p3['calendar'],'paired_contrasts':p3['calendar_contrasts'],
            'attribution':ref(P4/'safety_attribution.json'),'interpretation':'Zero harm in each237-row state for recovered forced and selective. Recovery/combined descriptive gain is not independent selective superiority.'},
        'RQ4':{'reused_statistics':ref(P3/'Statistical_Results.json'),'model':p3['model'],
            'interpretation':'20/20 actual validated recommendations;9/20 minimum-load optimal versus20/20 deterministic; no explicit soft preferences in these requests. No actual usefulness scores/independent claim lock.'},
        'not_selected_failure_evidence':{'phase4':ref(P4/'Statistical_Results.json'),'model_intent_correct_utterances':3,'rule_correct_utterances':15,'constructed_utterances':16,'deployed':False},
        'claim_review':ref(P4/'claim_consolidation.json'),'new_source_preparation':ref(OUT/'Resolved_Source_Gold_Preparation.json'),
        'new_evaluation_result_count':0,'new_source_results_are_not_accuracy_results':True})
    old=list(csv.DictReader((P4/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8')))
    latest={
        'RQ1':('Phase2 nativeP1 217TP; strongest full-nativeB2 202TP; token-matched contrast retained. No independent new source outcome.',P2/'Statistical_Results.json'),
        'RQ2':('Phase2 A01 mechanism gain retained; original P1/B3 parity is unchanged. Same conjunctive guards required.',P2/'deferred_full_page_results.json'),
        'RQ3':('Phase3 3 recovered;0/237 harm in both states; matched recovered forced intent also0. No isolated or independent selective gain.',P3/'Statistical_Results.json'),
        'RQ4':('SelectedPhase3 20/20 delivery;9/20 minimum-load optimal;strong deterministic20/20. Human usefulness and actual claim review missing.',P3/'recommendation_cohort_results.json')}
    csvsave('RQ_RO_Hypothesis_Evidence_Verdict.csv',[{'RQ':r['RQ'],'RO':r['RO'],'hypothesis':r['original_hypothesis'],
        'original_verdict':r['original_verdict'],'final_candidate': 'Phase2' if r['RQ'] in ('RQ1','RQ2') else 'Phase3',
        'actual_evidence':latest[r['RQ']][0],'evidence_path':str(latest[r['RQ']][1]),
        'new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','criterion_binding':str(OUT/'Final_Methodology_Seal_v2.json'),
        'claim_boundary':'Original verdict preserved; desired support is not a predefined result.'} for r in old])
    stages=[
        ('PRE01','SOURCE_PREPARATION_COMPLETED; RELEASE_PENDING','40 sources/574 resolved proposals/25 provisional groups; actual new Gold0; allocation/family/history not confirmed.'),
        ('PRE02','HISTORICAL_SELECTION_REUSED_IN_SCOPE; NEW_VERSION_NOT_FORMALLY_RELEASED','Old grid8316configurations/83160points retained. No unchanged grid rerun or false carry-over release.'),
        ('PRE03','BLOCKED_FOR_NEW_INDEPENDENT_VERSION','No eligible new validation allocation/verified Gold. Historicaltau0.5 is not silently new validation selection.'),
        ('R000','BLOCKED_NEW_DATA_RELEASE','Methods/code sealed; actual new source/Gold/threshold/release prerequisites not complete.'),
        ('R001','BLOCKED_NEW_HELD_OUT; EXISTING_EVIDENCE_REUSED','Original-family eligibility/new allocation/Gold; new web legend variant disclosed, no tuning or inference.'),
        ('R002','BLOCKED_NEW_HELD_OUT; MATCHED_COMPONENT_EVIDENCE_REUSED','Same domains/constraints plus20 eligible complete-schedule FFPR cohort required; original guards retained.'),
        ('R003','BLOCKED_NEW_HELD_OUT; EXISTING_FACTORIAL_REUSED','Same ledger/recovery/approval/oracle; no new source-verified oracle/release yet.'),
        ('R004','EXISTING_EXECUTABLE_EVIDENCE_REUSED; EXTERNAL_COMPONENTS_PENDING','15/15 contrast,5/5 no-store error routes and7 native adverse tests in corrected record; laterTARC6/6 temporal match is supplementary,0 real institutional fixtures/10; spoken screen-reader observation absent.'),
        ('R005','EXISTING_SELECTED_MODEL_RUN_REUSED; HUMAN_AND_NEW_RELEASE_PENDING','20/20 validated Phase3 outputs retained; old517 claim units/120 rating rows reused only under exact old hashes. No actual human scores.'),
        ('R006','EXISTING_MATCHED_ABLATIONS_REUSED; NEW_FORMAL_DEPENDENCIES_PENDING','Preserve Phase2 controls and previous labelled robustness; no unnecessary degradation/pilot/model experiment.')]
    csvsave('Experiment_Execution_Status.csv',[{'stage':a,'actual_status':b,'exact_reason':c} for a,b,c in stages])
    write('Scientific_Method_Selection.md','''# Final selection: scientific justification and limits

This task closes method selection, rather than starting another algorithm-development phase. Final_Methodology_Seal_v2.json binds the selected specification, original criterion clarifications and complete source snapshot. The seal predates any new source prediction; none has been performed. The current user explicitly authorised this selection. It is not a fabricated supervisor amendment, verified dataset or R000 release.

RQ1/RO1 retain Phase2 source-evidence acquisition and constrained reconstruction. Full-native capableB2 and token-matched baselines remain visible; the best baseline is not replaced with its weaker result. This is a scientifically appropriate candidate selection from development outcomes, not a new superiority verdict. Genuine independent outcomes are still necessary.

RQ2/RO2 retain the deferred source-supported clock-domain and A01 intervention, with common alternatives/literal bodies across its controls. Original full-decoder P1/B3 remains separate: a raw-axis mechanism gain cannot retrospectively satisfy the registered H2 predicate. The intervention boundary needs applicable agreement before a new confirmatory interpretation. All original loss/recall/coverage/precision/F1/FFPR guards remain. Native extraction and constraint effects are not conflated.

RQ3/RO3 retain Phase3 recovery before fresh validation and the selective policy. The existing2×2 evidence establishes where the observed recovery benefit occurs. Recovered forced-intent and selective both have zero loss on this development frame, so original selective superiority remains unestablished. A combined-system contrast is labelled as such, with empty-calendar omissions and existing-calendar wrong updates retained. No source recovery, ambiguity gate, mandatory owner approval, adapter or comparator was weakened to make selectivity win.

RQ4/RO4 select the actual Phase3 batched model/window-scoring method. This is justified by verified delivery reliability, a defined substantive learned decision role and the failed alternative. It does not establish optimal decision quality, usefulness or superiority to exact deterministic scheduling. Retain the9/20 versus20/20 negative result and both facts-only/active deterministic controls. The Phase4 interpreter is not adopted or connected to application defaults. Its3/16 versus15/16 constructed result remains failure evidence. Availability-only load optimality is not preference satisfaction; no natural-language personalisation claim is made by the selected final method.

Original Chapter3Table3.8/3.6.4–3.6.5/Table3.9 are bound in Final_Criterion_Clarifications.json: H2FFPR_P1<=FFPR_B3, same20schedules, original grid/buffer/horizon; RQ4 rating bootstrap seed20260909, within-schedule two-rater aggregation and missing/N/A rules. Generic source-group bootstrap remains20260905. Existing exploratory statistics are not rerun to alter their reported seeds.

Against the original STAIR and Ng benchmark, retain the Phase2 Research_Standard_Comparison.md: mathematical boundaries, strong comparators, matched controls, adverse outcomes and reproducibility are preserved. Empirical completeness/AI utility does not yet meet the independent/human evidence standard. No task-specific performance threshold is lowered, no new neural novelty is inferred from a renderer, and the thesis remains unchanged.
''')
    write('Human_Action_Checklist.md',f'''# Only unavoidable remaining actions

Do not review unchanged217/1034 records or reconfirm D1–D7. Current user instructions already authorise final method selection. No new signatures or communication dates are required here.

1. **HS and KQ — actual new-source review:** inspect {folder/'Review_Start_HS_KQ.html'} and the574 proposals in Source_First_Annotations_v2.csv (hash{sha(folder/'Source_First_Annotations_v2.csv')}). Confirm/correct source labels, absent-field dispositions, dependency joins, class/subgroup applicability and complete-schedule eligibility. All actual fields are empty. The62 technical questions were resolved from published source evidence; no old approval was transferred. Record known past inspection/development of these exact new class sources; undocumented access remains unknown.
2. **Student/supervisor — one substantive source/method decision:** confirm the applicable prospective scope for the final Phase2/3 interventions and this Fall2026 HTML/browser-print extension, with titles in legends rather than cell bodies. Do not treat it as an already-approved original-family PDF replacement. OriginalSpring2026 D1allocation20/29/65 remains unchanged. This new pool40pages/25provisional groups cannot fill29+65;54additional eligible pages would be needed to retain those counts, with all dependencies kept together. Do not silently reduce sample size or adapt methods on the protected candidate sources. Confirm controlled-calendar week7–13Dec2026 only as a test assumption within official semester dates, not actual class effective dates. If the new representation is outside the approved family, retain it as a supplementary extension and obtain matching original-family sources instead.
3. **Eligible actual RQ4 participants/checker — existing materials remain valid:** two eligible timetable users must supply their own ratings through {ROOT/'data/private_review/Research_Phase3_20261201/Human_Review/Start_Review.html'};80original C1/AI ratings,120if the activeD condition is adopted. The separate eligible non-originating checker completes {ROOT/'data/private_review/Research_Phase4_20261201/Claim_Review/Unique_Claim_Review.csv'}:517units with1474occurrences preserved. All actual judgements/scores remain missing. HS/KQ's implementation/source-verification roles do not qualify as independent usefulness raters; do not reinstate external Gold review. New outputs/sources cannot inherit these old-hash ratings/checks.
4. **Authorised R004 operator/accessibility observer — only unavailable components:** provide the original10actual authorised institutional retrieval fixtures and actual spoken screen-reader observations. Reuse existing local/privacy/contrast/TARC evidence; public COMSATS source retrieval is not TARUMT authenticated retrieval and is not fabricated as one of those fixtures.

Methods/criteria/code are frozen. Actual dataset Gold/eligibility, applicable new-term scope and formal release are not. No candidate predictions have been accessed and no formal numerical result is invented. These actions are the remaining genuine boundaries to execution, not another general approval framework.
''')
    write('Reproduction_and_Release_Boundaries.md','''# Exact reproducibility and release boundaries

The selected implementation snapshot and full code hashes are in Selected_Implementation_Seal.json; Git HEAD is the existing commit and these hashes identify uncommitted source. Final_Methodology_Seal_v2.json binds unchanged selection plus exact original criterion/seed clarifications. Phase4 neural files remain archived in the source snapshot but are explicitly not selected. No app/database/calendar setting changed.

Source acquisition followed the method seal. Official_Source_Acquisition_native.json, Source_Acquisition_Selection.json and Candidate_Source_Acquisition.json bind actual public URLs/bytes/times. New-intake inclusion was metadata-based before any predictions. The40captured HTML sources, original official calendar, room catalogue and40one-page Chrome print renditions are restricted under data/private_review/Research_Final_Freeze_20261201/. Prints are local renditions, not institution-issued PDFs. The single probe/calendar page received visual inspection; all40print files passed automatic one-page/native-text checks, not40manual visual audits. Initial restricted-network/Chrome failures are disclosed; native authorised retrieval/printing succeeded. No dependency was installed; pdfplumber replaced an unavailable pypdf reader for inspection.

Source reference generation imports no system decoder/model and uses only published DOM/legend/axis evidence. All574labels are proposals until actual D2 team verification. Version1questions remain preserved; version2resolves51exact cell-teacher membership cases and11single catalogued slash-room names without changing source field values. Initial and resolved groups/annotations are retained. Seven-day geometry does not prove individual/student completeness. Source-history unknowns remain unknown.

Targeted tests: `python -B -m unittest discover -s tests -p "test_research_final*.py" -v` executed6tests:2source-reference invariants and4original-rating aggregation/missing-data/kappa cases. Synthetic ratings in tests are not human observations. Actual_Human_Evidence_Status.json correctly reports0scores andN/A usefulness; source-first reference preparation is not a new accuracy experiment.

Existing experimental numerical outputs were reused by hash, not rerun or renamed independent. Final_Experimental_Evidence.json points to the original statistical files and confidence intervals; model/safety outputs and failure evidence remain in their original scopes. Original RQ4 ratings use schedule-level PCG64seed20260909; source-group bootstrap uses20260905. Existing exploratory analyses retain their original reported procedures.

Do not run any predictor on these candidate sources before actual eligibility, Gold and applicable scope/allocation/validation/release gates. The old registered runner contains Spring2026-specific identities/allocation checks and is not silently bypassed for this new source. No executable claim is made that new HTML legend format is supported by the frozen body-title extractor. Any later approved release binding must preserve gates rather than relabel old Spring2026 approvals as new source facts. Do not rerun exclusive-create scripts into these immutable output paths; reproduce in a fresh namespace with the recorded restricted sources/model.
''')
    write('Document_Chat_Evidence_Map.md','''# Final evidence map — thesis unchanged

Start with Final_Experimental_Evidence.json, Scientific_Method_Selection.md and RQ_RO_Hypothesis_Evidence_Verdict.csv. This task finalised method selection and acquired new source material; it did not produce new independent performance outcomes. Do not describe574source annotations as574correct model extractions or as verified Gold.

Chapter5 extraction/constraints: reuse Phase2 statistical results, strongest/full-native versus token-matched baseline distinctions and A01 matched diagnostics. Report original P1/B3 parity separately. Chapter5 safety: retain Phase3 all237row/state outcomes, source recovery and same-recovery forced control; do not infer selective superiority from the combined improvement. Chapter5 recommendations: use selectedPhase3 model20/20delivery,9/20minimum-load optimality versus20/20deterministic, warm timing and paired interval[-.75,-.35] for load optimality; not preference satisfaction. Phase4 neural3/16is failure evidence only. Human usefulness/final critical claims remain N/A without actual ratings/checking.

New source preparation:40Fall2026new-intake publications/574source proposals/25provisional dependency groups; all40one-page prints;62source questions resolved from official catalog/legend. Actual new team-verified records0; new independent predictions0; dataset release not complete. Record different term/HTML legend format and the94page allocation deficit without inventing a methodological agreement.

Chapter6 verdicts remain evidence-led: originalRQ1Partially Supported;RQ2–RQ4Not Supported. New independent verdicts are not assessable. A method freeze, source acquisition or desired verdict is not hypothesis support. Maintain the original four-RQ identity and disclose whether any later approved amended claim differs from the original conjunctive hypothesis.

Use Human_Action_Checklist.md as the sole remaining-action list. Reuse517context-bound old claim units and existing human-rating outputs only under exact old hashes. Preserve all thesis documents and historical originals.
''')
    write('Final_Technical_Report.html',f'''<!doctype html><meta charset="utf-8"><title>STAIR final selected-method freeze</title><style>body{{font:17px/1.6 system-ui;max-width:1000px;margin:40px auto;padding:20px}}h1,h2{{color:#244d68}}</style>
<h1>Final method selection and actual source acquisition</h1><p>No new development phase. RQ1/RQ2 retainPhase2;RQ3 retainsPhase3 recovery and selective policy;RQ4 selectsPhase3 batched grounded model. Phase4 neural interpreter is excluded and preserved as failure evidence. Stable code, original experiments and thesis unchanged.</p>
<h2>Frozen before new independent outcomes</h2><p>Final_Methodology_Seal_v2.json binds final methods, originalH1–H4 criteria, source/model snapshot and original rating-seed clarification. It is a method/code seal, not fabricated dataset release or supervisor approval. Strong baselines, owner approval, source absence/ambiguity, omission accounting and adapter guards remain. No new candidate inference occurred.</p>
<h2>Actual new data work</h2><p>Acquired40officialFall2026new-intake class timetables plus official calendar and room catalogue. Prepared574source-first reference records; all40sources have seven-day grid coverage and private one-page browser prints. Resolved62technical questions using published evidence:51cell lecturers belong to aggregate course staff lists;11slash labels name one catalogued room. Initial evidence/corrections preserved.25provisional shared-session groups; actual new human-verifiedGold0.</p>
<p>These are genuinely newly captured source contents in this recorded workflow, not a proven global historical-non-exposure claim. Source identifiers were visible in earlier index metadata; undocumented access remains unknown. The new web/browser-print format has course codes in cells and titles in a legend. It is not silently declared eligible original-family PDF data.40pages cannot fill the original29validation+65test allocation;54more eligible pages would be required to retain those counts. No favourable-outcome selection or sample-size reduction was applied.</p>
<h2>Actual experimental evidence retained</h2><p>RQ1:Phase2 nativeP1 217TP/0FP/0FN; strongest nativeB2 202TP; token-matchedB2 176TP,42FP,41FN. RQ2:newjoint-axis217TP versus independent77/interval79, with originalnativeP1/B3 still tied. Development evidence only.</p>
<p>RQ3:Phase3 recovered3source-supported readings,217/217matching under existing venue exceptions,215eligible writes;0/237harm in each state. Recoveredforced control also0. No isolated selective superiority. RQ4:actualPhase3 delivery20/20;loadoptimal9/20 versus20/20deterministic;mean warm7.32s. No explicit soft preferences in the20historical requests. Actual usefulness ratings and independent claim checks remain missing. Phase4neural3/16 versusrule15/16retained as negative evidence, not selected.</p>
<h2>Execution boundary and human actions</h2><p>Six targeted source-reference/rating-arithmetic tests passed. No unrelated successful experiment was rerun. Original formal/post-exposure statistics and R004/R006 evidence are reused in their existing scopes. New formalPRE01–R006 release/execution is not falsely claimed: newGold, scope/allocation/format eligibility and applicable threshold/release gates remain unmet. Existing517unique claim units preserve1474occurrences and are ready for actual checking under unchanged source/output hashes.</p>
<p>Human_Action_Checklist.md gives the exact new574record HS/KQ review entry, the one substantive method/source-scope decision, eligible RQ4 scores/checks and genuinely unavailable R004institutional/accessibility observations. No repeated old-label review orD1–D7confirmation is required. Original verdicts remain unchanged; new independent verdicts are not assessable.</p>
<h2>Reproducibility and academic standard</h2><p>See Final_Experimental_Evidence.json, Candidate_Source_Audit.csv, Experiment_Execution_Status.csv, RQ_RO_Hypothesis_Evidence_Verdict.csv, Document_Chat_Evidence_Map.md and Reproduction_and_Release_Boundaries.md. Original research depth/controls and the Ng benchmark comparison are retained; empirical completeness or substantive AI superiority is not claimed. This report supplies evidence, not rewritten thesis chapters.</p>''')
    # Bind the final source-preparation/evaluator additions separately from the
    # immutable selected algorithm seal; none changes prediction methods.
    helpers=[*sorted((ROOT/'tools').glob('research_final*.py')),*sorted((ROOT/'tests').glob('test_research_final*.py'))]
    for path in helpers:
        target=PRIVATE/'final_handover_source'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
    save(OUT/'Final_Handover_Manifest.json',{'method_seal':ref(OUT/'Final_Methodology_Seal_v2.json'),
        'helpers':[ref(p) for p in helpers],'helper_snapshot':str(PRIVATE/'final_handover_source'),
        'public_artifacts':[ref(p) for p in sorted(OUT.iterdir()) if p.is_file()],
        'source_gold':[ref(p) for p in sorted(folder.iterdir()) if p.is_file()],
        'private_source_renditions':[ref(p) for p in sorted((PRIVATE/'browser_print_renditions').glob('*.pdf'))],
        'selected_method_source_hashes_unchanged':True,'new_independent_predictions':0,'thesis_modified':False})
    print(json.dumps({'selected':'Phase2/Phase3; Phase4 interpreter excluded','new_sources':40,'source_proposals':574,
        'provisional_groups':25,'actual_verified_new_Gold':0,'new_independent_predictions':0,'method_seal':str(OUT/'Final_Methodology_Seal_v2.json')},indent=2))

if __name__=='__main__':main()
