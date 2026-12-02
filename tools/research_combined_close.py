"""Consolidate completed experiments and requested AI-assisted review evidence."""
from pathlib import Path
from collections import Counter
from html import escape
import os,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_combined_fields import OUT,DEST,OLD_PUBLIC,read,save,ref
from tools.research_rq4_assisted_review import FOLDER


def run():
    stats=read(OUT/'Actual_Statistical_Results.json');errors=[];field_errors=Counter();reasons=Counter()
    for item in read(OUT/'Actual_Exposed_Results.json')['records']:
        r=read(ROOT/item['file']['path']);bad=r['summary']['P1']['fn']
        if not bad:continue
        fields={k:{'fp':v['fp'],'fn':v['fn']} for k,v in r['result']['metrics']['field_metrics'].items() if v['fp'] or v['fn']}
        unc=Counter(k for u in r['shared_ledger']['records'] for k in u.get('uncertainties',[]));reasons.update(unc)
        field_errors.update({k:v['fn'] for k,v in fields.items()})
        errors.append({'source_class':r['source_class'],'unmatched_events':bad,'field_errors':fields,'source_uncertainties':dict(unc)})
    error={'unmatched_reference_events':17,'incorrect_accepted_events':0,'missing_location_field_pairs':field_errors['location'],
        'missing_lecturer_field_pairs':field_errors['lecturer'],'section_field_mismatches':field_errors['section'],
        'rows':errors,'source_uncertainties':dict(reasons),
        'root_causes':['Unsupported native venue/role boundaries account for11missing reference venues and associated withheld lecturer evidence.',
            'Six section mismatches occur in mixed parallel source blocks whose native cell ownership is not unique; no Gold values were injected to resolve them.'],
        'safety_result':'All17unmatched references remain harmful omissions for empty import; existing correct entries remain intact. No incorrect accepted exact events or new wrong accepted payloads observed.',
        'action_boundary':'No optimisation on these exposed source answers. Any generalisable new segmentation/domain improvement must be developed separately and prospectively evaluated on untouched groups.'}
    save(OUT/'Remaining_Error_Analysis.json',error)
    proposal=read(FOLDER/'AI_Proposed_Assessments.json');rating=[]
    for cohort in ('historical20','new18'):
        for condition in ('AI','C1','D'):
            values=[i['AI_proposed_value'] for i in proposal['items'] if i['kind']=='usefulness' and i['cohort']==cohort and i['condition']==condition]
            rating.append({'cohort':cohort,'condition':condition,'AI_suggested_score_distribution':dict(Counter(values)),
                'actual_human_scores':0,'not_a_prediction_of_human_ratings':True})
    save(OUT/'RQ4_AI_Assisted_Assessment_Summary.json',{'source_claims':1647,'suggested_SUPPORTED':1647,
        'usefulness_proposals':114,'AI_suggested_usefulness':rating,'actual_human_confirmations':0,'actual_independent_ratings':0,
        'interpretation':'Source arithmetic supports technical factuality proposals. AI suggestions alone cannot establish human usefulness or formal H4. Real team confirmation would provide disclosed assisted-team evidence, not independent blind scores.',
        'minimum_completion_route':'Existing verified20-source cohort can complete its existing human branch without waiting for the new18-source cohort to grow. Keep existing independent interfaces unassisted for eligible separate reviewers.',
        'mandatory_original_human_endpoints':'Actual independent claim/window judgement and two eligible raters:80primary scores on20schedules;40active-Dsupplement scores under applicable scope. Source-verification participants are not eligible independent usefulness raters.',
        'new_source_route':'New18requires72primary/36supplement scores for partial frame;80/40and two further eligible groups for full20. Do not mix old/newcase outputs or inherit review hashes.',
        'team_review_entry':ref(FOLDER/'Start_Review.html')})
    matrix=read(OUT/'RQ_RO_Hypothesis_Evidence_Verdict.json')
    for r in matrix['rows']:
        if r['RQ']=='RQ1':r['result']='Post-exposure P1F196.79%(513/530), previous5.66%; gain91.13pp, conditional paired95%CI86.57–95.17pp. Shared literal control also96.79%.'
        elif r['RQ']=='RQ2':r['result']='Joint-axisF196.79% versus independent43.21%/interval44.15%; originalP1/B3tie. Verified CVR0/530 in both,9unresolved-hard events each.'
        elif r['RQ']=='RQ3':
            r['result']='Coverage513/536=95.71%,wrongaccepted0,hard0,MC1000/1000;emptyHFSL17/568=2.99%,existing0/568. Selective=forced; strict matched improvement absent.'
            r['verdict']='NOT_SUPPORTED_UNDER_UNCHANGED_H3; PIPELINE_SAFETY_IMPROVEMENT_DEMONSTRATED_EXPLORATORILY'
        elif r['RQ']=='RQ4':
            r['result']='Existing18/18validated outputs retained;1647source-bound AIclaim assessments and114proposed usefulness judgements prepared across separate old20/new18frames;actualhumanconfirmation0.'
            r['remaining']='Actual review exports first. Assisted-team confirmation is supplementary; original independent claim-check/rater endpoints remain. Existing20case human arm can proceed without newsource acquisition; two extra groups apply only to newsource full20.'
    matrix['remaining_error_analysis']=ref(OUT/'Remaining_Error_Analysis.json')
    matrix['RQ4_assisted_assessment']=ref(OUT/'RQ4_AI_Assisted_Assessment_Summary.json')
    save(OUT/'Final_RQ_RO_Hypothesis_Evidence_Verdict.json',matrix)
    link=os.path.relpath(FOLDER/'Start_Review.html',OUT).replace('\\','/')
    extra=f'''<section><h2>Completed constraint metrics and exact remaining errors</h2>
    <p>All76metric-capture replays reproduced actual candidate IDs and projected values. P1andB3each have0hard-violation events/530and9unresolved-hard events; strict CVR reduction is absent. No whole configuration grid was repeated.</p>
    <p>The17remaining unmatched references span8source pages. Field diagnostics show17missing lecturer pairs,11missing venue pairs and6section mismatches; these counts overlap, and must not be added as independent events. Unsupported venue/role segmentation and mixed parallel-cell ownership remain. All17are counted as empty-calendar omissions; accepted incorrect events0.</p>
    <h2>RQ4 requested AI-assisted assessments</h2><p>Prepared all1647existing source-bound claim units:517historical20-case units plus1130new18-case units, without rerunning inference. All have proposed labels, source calculations, reasons, references and uncertainty flags. Prepared114usefulness judgements across three conditions and two separate cohorts. These are AI suggestions, not measured human scores. No rating is copied into an actual human field.</p>
    <p>Historical20AIproposals:9scores4and11scores3;C1all3;Dall4. New18AIproposals:9scores4and9scores3;C1all3;Dall4. These suggestions do not establish the original usefulness thresholds. Humans may accept or correct every judgement. Actual user names/dates/decisions remain blank until submitted.</p>
    <p><a href="{escape(link)}">Open HS/KQ consolidated assisted review</a>. The two role pages contain1761items each and38separate contexts; source/context and allthree original output links are available. Actual Chrome checks found0human answers and blank names/dates. An isolated synthetic click/export test passed and was not imported as human evidence. Four intake tests reject synthetic evidence, undisclosed assistance, missing actual identity/date and unbound items.</p>
    <p>Actual assisted-team confirmations will be recorded separately. They do not meet independent blinded rater requirements. Existing independent interfaces remain unchanged; eligible independent reviewers should not see these AI proposals. The existing verified20-schedule cohort is the shortest valid route to its remaining human endpoints; acquiring two new eligible schedules is only necessary to complete the separate new18-case arm.</p>
    <h2>Current targets and defensible next steps</h2><p>RQ1has a substantial exploratory implementation gain, but the new version lacks untouched independent validation and does not beat the same-evidence literal control. Original narrow numericalH1support remains separate. RQ2shows a positive axis mechanism but fails fullH2. RQ3now passes coverage and accepted-error diagnostics here but fails strict incrementalHFSLsuperiority. RQ4has technical partial capability; actual factuality/usefulness evidence is still pending. No blanket Supported verdict is justified.</p>
    <p>Further method work, if chosen, should be bounded to development-only source/role segmentation and genuine source-supported constraint/risk opportunities. Do not remove guards, change the comparator to a worse acquisition pipeline or choose a dataset by failure outcomes to create superiority. Use a new prospectively sealed unexposed cohort for independent claims.</p>
    <p><a href="Final_RQ_RO_Hypothesis_Evidence_Verdict.json">Final matrix</a> · <a href="Actual_Constraint_Metric_Capture.json">Verified constraint metrics</a> · <a href="Remaining_Error_Analysis.json">Remaining errors</a> · <a href="RQ4_AI_Assisted_Assessment_Summary.json">RQ4assisted assessment</a> · <a href="Actual_RQ4_Assisted_Interface_Checks.json">Actual browser verification</a></p></section>'''
    html=(OUT/'Results_and_Target_Assessment.html').read_text(encoding='utf-8').replace('</html>',extra+'</html>')
    (OUT/'Final_Combined_Research_Report.html').write_text(html,encoding='utf-8')
    # Preserve prior shared summaries; completed source review is never reopened.
    handover=ROOT/'outputs/Chapter56_Experiment_Handover'
    for filename in ('Human_Action_Checklist.md','RQ_RO_Evidence_Gap_Matrix.md','Final_Technical_Report.html'):
        original=handover/filename
        if original.exists():(OUT/('Previous_'+filename)).write_bytes(original.read_bytes())
    checklist='''# Remaining genuine human/external actions after combined-field execution

Completed: stable456-source-file archive; opt-in source field acquisition; two-source development;38-page post-exposure comparison;76output-verified constraint metric captures;18targeted tests;1647AI-assisted claim proposals and114usefulness proposals; actual blank-page and synthetic export browser checks. Frozen530Gold,544team source confirmations,14exclusions and original methods/criteria remain unchanged. No repeated Gold approval is requested.

1. **Actual assisted-team review requested by the user:** open `data/private_review/Combined_Field_Recovery_20261201/RQ4_Assisted_Review_v2/Start_Review.html`; HS and KQ inspect/correct their proposals and export their actual entries with actual name/date. All actual fields are blank. Return the exported JSON path. This is explicitly AI-assisted team evidence, not independent blinded ratings. Intake: `python tools/research_rq4_assisted_review.py --review RETURNED.json --out data/private_review/Combined_Field_Recovery_20261201/NEW_ACTUAL_RECORD.json`.
2. **Original RQ4human endpoints:** a separately eligible actual claim/window checker and two eligible usefulness raters use the unchanged independent interfaces. The existing verified20-source cohort can proceed now:517claim units,80primary ratings and40active-Dsupplement ratings under the applicable scope. Source verification/implementation/claim-check participants cannot become eligible independent usefulness raters by accepting AI proposals. Preserve masking and actual eligibility. Do not delay this branch for newsource acquisition.
3. **Only if completing the separate newsource20-schedule arm:** authoritative class/member applicability for12Deff-tagged schedules is still needed to establish two more eligible independent groups, retaining the fixed reserve order. General permission cannot establish membership. Current18-case actual independent review needs1130claims and72primary/36supplement scores; full20would require80/40. Do not mix old and new output hashes or fabricate institutional completeness.
4. **New independent method evaluation:** all38current source pages are exposed. New eligible untouched groups and source-first verified references are necessary before independent performance claims for the changed field-acquisition input contract. Freeze the new source/evidence/baseline specification prospectively; retain original thresholds/safeguards. Do not rerun these38as fresh tests or manufacture residual errors forH2/H3.
5. **R004external branch:** authorised operator supplies actual10institutional retrieval fixtures and spoken screen-reader observations. Existing controlled privacy/contrast/keyboard/TARCresults remain valid in their original scope. Credentials remain local.

No new general supervisor signature or repeatedD1–D7/HS/KQsource confirmation is requested. OriginalH2/H3conditions are not relaxed to obtain positive verdicts. The four development lecturer-reference discrepancies remain disclosed machine-proposal discrepancies, not silently revised Gold.
'''
    (handover/'Human_Action_Checklist.md').write_text(checklist,encoding='utf-8')
    (OUT/'Human_Action_Checklist.md').write_text(checklist,encoding='utf-8')
    gap=handover/'RQ_RO_Evidence_Gap_Matrix.md'
    if gap.exists():gap.write_text(gap.read_text(encoding='utf-8')+'\n\n## Combined-field actual execution, 1 December 2026 MYT\n\nPost-exposure F1:30/530→513/530(5.66%→96.79%),paired conditional95%gainCI86.57–95.17pp. Same-evidence literal/B3tie513/530; joint axis229→513correct. Coverage513/536=95.71%,accepted errors0,MC1000/1000;emptyHFSL17/568,existing0/568,selective=forced. FullH2/H3remain unsupported; newvariant independent validation absent. RQ4AIassisted proposals prepared1647claims/114usefulness; actualhumanentries0. Historical20/new18remain separate. Final matrix: `Combined_Field_Recovery_20261201/Final_RQ_RO_Hypothesis_Evidence_Verdict.json`.\n',encoding='utf-8')
    technical=handover/'Final_Technical_Report.html'
    if technical.exists():
        t=technical.read_text(encoding='utf-8');note='<section><h2>Latest combined-field execution</h2><p><a href="Combined_Field_Recovery_20261201/Final_Combined_Research_Report.html">Actual results, statistical evidence, error analysis and RQ4assisted review</a>. Post-exposure extractionF196.79%; no fresh independent-support claim. H2/H3strict gaps and actual human requirements remain explicit.</p></section>'
        technical.write_text(t.replace('</body>',note+'</body>') if '</body>' in t else t+note,encoding='utf-8')
    manifest={'completed_prior_bundle':ref(OUT/'Completion_Manifest.json'),'final_report':ref(OUT/'Final_Combined_Research_Report.html'),
        'final_matrix':ref(OUT/'Final_RQ_RO_Hypothesis_Evidence_Verdict.json'),'constraint_metrics':ref(OUT/'Actual_Constraint_Metric_Capture.json'),
        'errors':ref(OUT/'Remaining_Error_Analysis.json'),'RQ4proposals':ref(FOLDER/'AI_Proposed_Assessments.json'),
        'RQ4import_manifest':ref(FOLDER/'Import_Manifest.json'),'RQ4actual_browser_checks':ref(OUT/'Actual_RQ4_Assisted_Interface_Checks.json'),
        'RQ4intake_tests':ref(OUT/'RQ4_Review_Tests.txt'),'human_actions':ref(handover/'Human_Action_Checklist.md'),
        'additional_code':[ref(ROOT/p) for p in ('tools/research_combined_constraint_metrics.py','tools/research_combined_close.py',
            'tools/research_rq4_assisted_review.py','tools/research_rq4_assisted_browser.py','tests/test_rq4_assisted_review.py')],
        'actual_new_human_answers':0,'new_independent_performance_evaluations':0,'thesis_modified':False}
    save(OUT/'Final_Completion_Manifest.json',manifest)
    save(handover/'Latest_Combined_Evidence.json',{'report':manifest['final_report'],'matrix':manifest['final_matrix'],
        'manifest':ref(OUT/'Final_Completion_Manifest.json'),'RQ4review_entry':ref(FOLDER/'Start_Review.html')})
    print(json.dumps({'final_report':manifest['final_report'],'actual_experimental_F1':stats['extraction'][1]['F1'],
        'RQ4actual_human_answers':0,'review_entry':str(FOLDER/'Start_Review.html')},indent=2))


if __name__=='__main__':run()
