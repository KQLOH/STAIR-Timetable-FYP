"""Consolidate confirmed labels, actual partial outcomes and release boundaries."""
from pathlib import Path
import sys,json,csv,html,shutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import OUT,PRIVATE,FINALPRIVATE,PUBLIC,DEST,read,save,ref,sha


def run():
    import numpy as np
    stats=read(PUBLIC/'RQ4_Partial_Statistical_Results.json');results=read(PUBLIC/'Actual_RQ4_Partial_Machine_Results.json')
    # Correct an analysis-wrapper seed binding only; retain the first result and
    # do not rerun inference, reference checking or human-material generation.
    delta=np.array([int(r['model_policy_optimal'])-1 for r in results['cases']])
    draws=np.random.Generator(np.random.PCG64(20260905)).integers(0,18,(10000,18))
    stats['paired_group_percentile_CI95']=np.quantile(delta[draws].mean(1),[.025,.975]).tolist()
    stats['bootstrap_seed']=20260905
    stats['analysis_correction']={'prior_result':ref(PUBLIC/'RQ4_Partial_Statistical_Results.json'),
        'reason':'Machine source-group bootstrap uses approved20260905;20260909 is reserved for eventual human-usefulness aggregation. Original numerical record preserved; no inference or metric change.'}
    save(PUBLIC/'RQ4_Partial_Statistical_Results_v2.json',stats)
    cohort=read(PUBLIC/'Source_Complete_Cohort_Eligibility.json');compat=read(PUBLIC/'Actual_Development_Input_Compatibility.json')
    blocked=[{'stage':'R000 / R001 / R002_DECODER / R003 / extraction R006',
        'status':'BLOCKED_INPUT_COMPATIBILITY_BEFORE_CANDIDATE_INFERENCE',
        'exact_cause':'Frozen coordinate_bands requires9horizontal lines; both designated development sources yield10, in bothraw andstandardised prints. No test parser predictions opened. The body parser also lacks a separately verified course-code/legend/lecturer interface.',
        'evidence':ref(PUBLIC/'Actual_Development_Input_Compatibility.json'),
        'resolution':'Supply eligible original-family unexposed sources, or separately agree/freeze a source-preserving representation/method amendment proven on development first. Do not drop the period-number header, alter core geometry or inject Gold field answers silently.'},
        {'stage':'Full20-schedule R002_FFPR / R005','status':'INCOMPLETE_COHORT',
         'exact_cause':'21source pages in18eligible groups. Five confirmed-ambiguous sources are excluded;12additional sources mix subgroup labels and fail unchanged SECTION_MEMBERSHIP_UNRESOLVED checks. Required20not met.',
         'evidence':ref(PUBLIC/'Source_Complete_Cohort_Eligibility.json'),
         'resolution':'Source-supported group membership/application evidence could establish complete scopes from at least2more groups. Do not guess membership, erase subgroup labels or resample by feasible windows.'},
        {'stage':'RQ4 factuality/usefulness','status':'ACTUAL_HUMAN_ASSESSMENT_PENDING',
         'exact_cause':'New18case outputs have1130distinct source-context claim units/1948occurrences. All actual checker/rater fields blank. Prior517units bind old outputs and cannot certify new hashes.',
         'resolution':'Actual non-originating claim checker and original-eligible usefulness raters review the exact new outputs.72primary and36supplementary ratings are available for18cases; full20requires80/40.'},
        {'stage':'Remaining R004 institutional/spoken checks','status':'EXTERNAL_OBSERVATION_REQUIRED',
         'exact_cause':'Ten real authorised institutional fixtures and actual spoken screen-reader observations not supplied. Existing controlled tests are reused, not relabelled as live evidence.',
         'resolution':'Authorised operator performs these actual observations; credentials stay local.'}]
    save(PUBLIC/'Actual_Branch_Execution_Status.json',{'source_team_review':'CONFIRMED_2026-12-01_MYT','source_annotations':544,
        'eligible_gold_records_content_frozen':530,'approved_EXCLUDED_AMBIGUOUS_regions':14,
        'new_source_extraction_predictions_accessed':0,'new_RQ4_reference_schedule_model_cases_executed':18,
        'formal_twenty_schedule_R005_complete':False,'original_R000_superseded_or_bypassed':False,'branches':blocked})
    source_scope=read(OUT/'Source_Review_Followthrough_v1/RQ_RO_Hypothesis_Evidence_Verdict.csv') if False else None
    with (OUT/'Source_Review_Followthrough_v1/RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8',newline='') as f:matrix=list(csv.DictReader(f))
    for row in matrix:
        row['actual_current_source_status']='HS/KQ confirmed544 on2026-12-01MYT;530 frozen eligible labels;14 authorised exclusions.'
        row['latest_current_result']='Existing development results retained; no independent extraction inference because frozen parser input compatibility fails.'
        row['latest_current_evidence']=str(PUBLIC/'Actual_Branch_Execution_Status.json')
        if row['RQ']=='RQ3':row['latest_current_result']='Stored217development scores recompute correctly;215eligible all1.0. Historical selective/forced tie14/336empty and9/336existing. No new independent calendar results.'
        if row['RQ']=='RQ4':
            row['latest_current_result']='New-source partial18case arm:18/18validated; zero source-checked unsafe windows; machine-proposedFC>=.95in18/18; model-optimal9/18vsD18/18; paired difference−.50CI'+str(stats['paired_group_percentile_CI95'])+'. Actual human FC/usefulness missing.'
            row['latest_current_evidence']=str(PUBLIC/'RQ4_Partial_Statistical_Results_v2.json')
        row['desired_formal_target_achieved']='NOT_ESTABLISHED'
        row['new_formal_verdict']='NOT_ASSESSABLE_INCOMPLETE_RELEASE_OR_REQUIRED_EVIDENCE'
        row['formal_validation_complete']='NO'
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(matrix[0]));w.writeheader();w.writerows(matrix)
    remaining_mixed={k:v for k,v in cohort['source_rejections'].items() if 'UNRESOLVED_LECTURER' not in v}
    actions=f'''# Current actual actions after confirmed HS/KQ review

**Completed:** Checked and Approved by HS; Checked and Approved by KQ. Date1December2026,MYT. Exact original544-record assessment/interface hashes are bound in Confirmed_Source_Release_v1/Confirmed_HS_KQ_Review.json.34lecturer corrections accepted;14lecturer states remain UNRESOLVED and are excluded by the user's explicit EXCLUDED_AMBIGUOUS decision.530eligible annotation records are content-frozen. No further general Gold review or D1–D7/amendment approval is requested.

1. **Only if completing the new20-schedule cohort:** obtain actual source-supported subgroup/student applicability evidence for at least2additional dependency groups. These12sources fail the unchanged mixed-section membership check: {', '.join(sorted(remaining_mixed))}. Existing21eligible pages supply only18groups. The five lecturer-ambiguous sources remain excluded. Do not ask HS/KQ to invent enrolment facts or remove tags. A published grid union is not proof of a unique individual membership.
2. **Actual RQ4 claim checker and two eligible raters:** use `{DEST/'Human_Review_18/Review_Start.html'}` for the exact new18source outputs.1130context-bound claim units require actual independent checking;72primary usefulness ratings (36perrater) and36supplementary active-comparator ratings (18perrater) are ready. These are partial18case materials: full20requires80primary/40supplementary. Names, eligibility, dates and judgements remain empty. Independence of claim preparation is required for the checker; source verification alone is not an invented external-review disqualification. Usefulness raters must satisfy all original experience/role exclusions; HS/KQsource approval is not a rating. Old517-unit packages remain preserved for their old hashes only.
3. **Authorised R004 operator:** perform10real institutional retrieval fixtures and actual spoken screen-reader observations. Existing controlled/privacy/contrast/TARC evidence is reused. Credentials remain private.

A separate technical scope decision is needed before resolving the frozen parser's9-versus10line layout restriction: either provide genuinely unexposed original-family sources or prospectively agree a source-preserving representation/method correction. No automatic optimisation or core change has been started. New-source extraction/calendar inference remains protected; partial RQ4 machine outcomes are disclosed separately and do not pass fullR005/H4.
'''
    for path in (OUT/'Human_Action_Checklist.md',OUT.parent.parent/'Human_Action_Checklist.md'):
        shutil.copy2(path,PUBLIC/('Previous_'+('Root_' if path.parent==OUT.parent.parent else '')+'Human_Action_Checklist.md'))
        path.write_text(actions,encoding='utf-8')
    sections=''.join('<section><h2>'+row['RQ']+' / '+row['hypothesis']+'</h2><p>'+html.escape(row['latest_current_result'])+'</p><p>Desired formal verdict: not established. New formal validation incomplete; original verdict remains '+html.escape(row['original_verdict'])+'.</p></section>' for row in matrix)
    report=f'''<!doctype html><meta charset="utf-8"><title>STAIR confirmed sources and actual new-source execution</title><style>body{{font:16px/1.6 system-ui;max-width:1120px;margin:35px auto;padding:20px;color:#173349}}section{{border-top:1px solid #bbc7cf;margin-top:22px}}img{{max-width:100%}}pre{{white-space:pre-wrap}}</style>
<h1>Confirmed source annotations and actual experimental execution</h1><p><strong>Checked and Approved by HS. Checked and Approved by KQ.</strong> User-confirmed date1December2026MYT, bound to the exact reviewed544-record package. AI-assisted preparation is disclosed separately. No reviewer export, signature, time of day, institutional completeness or independent rating was invented.</p>
<p>530eligible source annotations are content-frozen. The authorised14EXCLUDED_AMBIGUOUS regions and their unresolved lecturer values/evidence remain preserved.34unique-legend lecturer corrections are accepted.38source hashes/geometry enumerations are checked;24provisional groups are retained with unknown undocumented dependencies/access disclosed. Dates/availability are the approved controlled7–13December2026week, not actual institutional meeting/exception claims.</p>
<h2>Actual frozen input compatibility outcome</h2><p>Both excluded development sources, raw and standardised, produce a one-pagePDF with ten horizontal grid lines. All4frozen acquisition attempts fail: STACKED_UNSUPPORTED_GRID:26:10 forBCS-A,25:10 forBCS-B. The frozen parser requires9lines. The standardisedPDF was visually inspected and retains the separate period-number row, stacked clocks, source text and legend; removing source information or changing the decoder to force a pass was not done. This is a measured layout-family incompatibility, not proof of independent test accuracy. No candidate extraction predictions were opened.</p>
<h2>Actual new-source RQ4 partial machine arm</h2><p>Source-only eligibility leaves21pages/18groups:5sources fail unresolved lecturer criteria,12other sources have mixed section membership. Fixed reserve selection, before windows/model outcomes, yields18available cases out of20required. A scope-limited execution seal precedes their inference; no originalSpring2026R000/registered application authority is forged.</p>
<p><strong>18/18 validated deliveries</strong>, mean warm{stats['mean_warm_seconds']:.3f}s,max{stats['max_warm_seconds']:.3f}s,cold{stats['cold_load_seconds']:.3f}s; external calls0. Model minimum-load choices9/18versus deterministic18/18. Paired difference−0.50,conditional group-bootstrap95%CI{stats['paired_group_percentile_CI95']};10000draws,seed20260905. Paired discordance two-sidedp={stats['paired_discordance_p_two_sided']}. This is a negative optimality finding, not a human-usefulness score.</p>
<p>Separate source arithmetic proposesFC>=.95for18/18AIoutputs and finds0unsafe selected windows.1130context-bound unique claim units/1948condition occurrences are prepared, with actual human answers blank. Recommendation coverage18/18is only a partial-frame statistic, not full20case CRC. No-window cases0=>N/A; actual independentFC and usefulness remain unavailable. Delivery18/18exact binomial95%CI[0.814698,1]is conditional on the provisional group assumptions, not proof of population safety or a fullH4pass.</p>
<img src="RQ4_Partial_Comparison.png" alt="Model9of18minimum-load choices versus deterministic18of18">
<h2>Formal targets and defensible next steps</h2>{sections}
<p>RQ1's development comparison remains100%vs93.09%F1; independent new-source validation is blocked by representation compatibility. RQ2's joint-axis mechanism217vs77/79remains promising, while the full originalH2conjunction is not established and nativeP1/B3tie. RQ3's completeness-only ranking produces no eligible score separation; adding residual-error features would be a separately frozen prospective method study, not a bug fix or threshold relaxation. RQ4's delivery/factuality components improve operational evidence, but human benefit over facts-only and the strong deterministic recommendation baseline is still unproved. Do not automatically start another optimisation cycle or promise Supported verdicts.</p>
<p><a href="RQ_RO_Hypothesis_Evidence_Verdict.csv">Updated RQ/RO/H/evidence matrix</a> · <a href="RQ4_Partial_Statistical_Results_v2.json">Actual corrected statistical record</a> · <a href="Actual_Branch_Execution_Status.json">Exact remaining branch dependencies</a> · <a href="{(DEST/'Human_Review_18/Review_Start.html').as_uri()}">Source-bound actual RQ4 reviews</a> · <a href="../Human_Action_Checklist.md">Current action checklist</a></p>
<p>Original results and the first statistical record are preserved. A seed-binding correction uses20260905for machine source-group analysis;20260909is reserved for eventual human usefulness. No model inference was repeated. Frozen core methods, original criteria, baselines, privacy/calendar safeguards and thesis are unchanged. R004's actual10institutional fixtures and spoken observation remain unavailable; existing controlled results are reused honestly.</p>'''
    with (PUBLIC/'Actual_Confirmed_Execution_Report.html').open('x',encoding='utf-8') as f:f.write(report)
    h=OUT.parent.parent
    for name in ('RQ_RO_Evidence_Gap_Matrix.md','Final_Technical_Report.html'):
        path=h/name;shutil.copy2(path,PUBLIC/('Previous_Root_'+name));old=path.read_text(encoding='utf-8');link='Research_Final_Freeze_20261201/Prospective_Execution_v1/Confirmed_Source_Release_v1/Actual_Confirmed_Execution_Report.html'
        if name.endswith('.html'):
            notice='<section><h2>Latest confirmed source/new-source execution</h2><p><a href="'+link+'">544team confirmations,530frozen labels,14authorised exclusions and actual partial18-caseRQ4results</a>. The material below is preserved historical evidence.</p></section>'
            at=old.find('<h1>');new=old[:at]+notice+old[at:]
        else:new='# Latest confirmed-source execution\n\n[Actual results and current verdict matrix]('+link+'). HS/KQ approvals are completed, dated1December2026MYT.530labels frozen;14authorised ambiguous exclusions. NewRQ4partial18/20run completes18validateddeliveries; model-optimal9/18vsD18/18. Full formal targets remain unestablished. Earlier pending source approval notices below are historical.\n\n'+old
        path.write_text(new,encoding='utf-8')
    from tools.research_final import OUT as FINAL
    frozen=read(FINAL/'Selected_Implementation_Seal.json');assert all(sha(ROOT/r['path'])==r['sha256'] for r in frozen['source'])
    save(PUBLIC/'Confirmed_Execution_Reproducibility_Manifest.json',{'core_methods_unchanged':True,'core_seal':ref(FINAL/'Selected_Implementation_Seal.json'),
        'code':[ref(ROOT/'tools'/n) for n in ('research_confirmed_source_release.py','research_confirmed_input_compatibility.py','research_confirmed_rq4.py',
            'research_confirmed_rq4_analysis.py','research_confirmed_review_intake.py','research_confirmed_review_browser.py','research_confirmed_final_report.py')],
        'public_evidence':[ref(p) for p in sorted(PUBLIC.iterdir()) if p.is_file()],
        'new_raw_machine_results':[ref(p) for p in sorted((DEST/'rq4_partial').glob('*.json'))],
        'source_gold':ref(DEST/'Frozen_Gold_530.json'),'all544confirmed_labels':ref(DEST/'Team_Confirmed_Annotations_544.json'),
        'partial_RQ4_input_seal':ref(PUBLIC/'RQ4_Partial_Machine_Execution_Seal.json'),
        'actual_user_HS_KQ_confirmation_reused':True,'actual_human_ratings_created':0,'candidate_extraction_inference':0,
        'new_source_RQ4_model_cases':18,'thesis_modified':False,
        'reproduction':'Existing outputs are exclusive/preserved. Source confirmation: research_confirmed_source_release.py; compatibility: research_confirmed_input_compatibility.py print/check; source/RQ4prepare thenexecute: research_confirmed_rq4.py; source arithmetic/review: research_confirmed_rq4_analysis.py; final seed correction/report: research_confirmed_final_report.py. Reproduce in a new output version, never overwrite the frozen evidence. Actual human import: research_confirmed_review_intake.py --review ACTUAL.json --out NEW_PRIVATE_RECORD.json.'})
    print(json.dumps({'report':str(PUBLIC/'Actual_Confirmed_Execution_Report.html'),'correct_machine_bootstrap_seed':stats['bootstrap_seed'],
        'CI95':stats['paired_group_percentile_CI95'],'actual_RQ4_cases':18,'full_formal_targets_established':False},indent=2))


if __name__=='__main__':run()
