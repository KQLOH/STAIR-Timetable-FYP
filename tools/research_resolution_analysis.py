"""Source-format decision and outcome-free group precision/allocation analysis."""
from pathlib import Path
import sys,random,json,csv,math
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import OUT,PRIVATE,FINAL,FINALPRIVATE,read,save,ref,sha


def precision(n,alpha=.05):
    if n<1:raise ValueError('POSITIVE_INDEPENDENT_GROUPS_REQUIRED')
    return 1-alpha**(1/n)


def main():
    groups=read(FINALPRIVATE/'Source_First_Review/Proposed_Dependency_Groups_v2.json')['groups']
    ordered=sorted(groups,key=lambda g:g['dependency_group']);rng=random.Random(20260905);rng.shuffle(ordered)
    validation=ordered[:5];test=ordered[5:]
    # An allocation calculation is not release/eligibility or a source-format fix.
    allocation=[{'proposed_group':g['dependency_group'],'source_classes':g['source_classes'],
        'partition':'validation' if i<5 else 'test','eligible_for_primary_original_family':False} for i,g in enumerate(ordered)]
    roster=[]
    for g in ordered:
        members=sorted(g['source_classes']);rng.shuffle(members)
        roster.append({'group':g['dependency_group'],'source_priority':members,
            'eligibility':'Conditional RQ4 only; verify source completeness/applicability after scope agreement, without model/window outcomes.'})
    source=read(FINALPRIVATE/'Source_First_Review/Source_First_Annotations_v2.json')['records']
    first20={r['source_priority'][0] for r in roster[:20]}
    save(OUT/'Dataset_Eligibility_Decision.json',{
        'decision':'DO_NOT_REQUEST_ALL574_HS_KQ_REVIEWS_FOR_PRIMARY_RQ1_RQ2_RQ3',
        'primary_family_eligibility':'Existing40HTML/Chrome-print sources are not established eligible substitutes for the approved class-body-title PDF family.',
        'static_contract_evidence':[{'file':ref(ROOT/'backend/research/native_source.py'),'fact':'native_readings sets course from measured cell body; it does not resolve a course-code legend.'},
            {'file':ref(ROOT/'backend/research/stacked_grid_ocr.py'),'fact':'stacked_graph constructs course_name from cell text before the venue, with type prefix handling; no course-legend or separate teacher-line resolver.'}],
        'observed_source_format':'New source cells contain course code plus separate lecturer/venue, while full course names are in the legend. Current methods were not developed/verified for that binding. No predictor was run to make this assessment.',
        'boundary':'This is a source-format/estimand eligibility decision, not a measured model failure or proof that no page could parse. Changing the extractor now would violate the frozen-method/no-new-optimisation instruction.',
        'source_history':'Index metadata seen earlier; newly captured source content has no experimental predictions in this workflow. Undocumented prior access remains unknown, not silently cleared.',
        'RQ4_eligibility':'Conditional: source-derived manually verified complete schedules can support grounded analysis without asking the frozen image extractor to read the new format. Needs actual new-term/source/cohort agreement, D2 team verification and source applicability/completeness. Not yet released.',
        'RQ4_provisional_group_capacity':len(groups),'source_records':len(source),'all574_review_requested':False,
        'bounded_acquisition':ref(OUT/'Bounded_Source_Acquisition.json'),'final_transport_results':ref(OUT/'Bounded_Search_Final_Transport_Results.json'),
        'primary_eligible_new_pages_from_bounded_search':0,'original_29_65_allocation_satisfied':False,
        'recommendation':'Keep RQ1-3 primary family/criteria intact and request the actual official class-body-title PDF/archive from its publisher or authorised holder. Stop web searching. In parallel use the independently eligible existing RQ4 output/human tasks; consider the40-source RQ4-only extension rather than spending574reviews on an incompatible primary replacement.'})
    metrics=[{'independent_groups':n,'zero_group_failures_upper95':precision(n),
              'ten_threshold_family_upper95':precision(n,.05/10)} for n in (5,20,25,29,40,64,65,104)]
    options=[
        {'option':'Original29validation/65test','validation_groups':'Depends on actual source grouping','test_groups':'Depends on actual source grouping',
         'status':'NOT_CURRENTLY_AVAILABLE','reason':'0new eligible original-family pages acquired in bounded search.94pages cannot be claimed from40new-format pages.'},
        {'option':'New-format5validation_groups/20test_groups','validation_groups':5,'test_groups':20,
         'validation_pages':sum(len(g['source_classes']) for g in validation),'test_pages':sum(len(g['source_classes']) for g in test),
         'status':'COMPUTED_PROSPECTIVE_ALTERNATIVE_NOT_RECOMMENDED_AS_EQUIVALENT_PRIMARY',
         'reason':'Preserves group separation/one threshold and allows20test groups, but5calibration groups are imprecise and source format/target population differs. Same criteria do not imply the original precision. Needs explicit prospective agreement; not activated.'},
        {'option':'25group nested/cross-fitted evaluation','validation_groups':'Fold-specific','test_groups':25,
         'status':'NOT_RECOMMENDED_FOR_ORIGINAL_SINGLE_FREEZE_CLAIM',
         'reason':'Would estimate a cross-fitted threshold-selection procedure, not the originally frozen single operating point; folds are dependent and cannot be called25independent replications. Does not solve the source-format mismatch.'},
        {'option':'RQ4-only source-based20group extension','validation_groups':'Not an extraction calibration substitute','test_groups':20,
         'status':'STRONGEST_AVAILABLE_CONDITIONAL_NEW_SOURCE_USE',
         'reason':'Retains20schedule/group frame, unchanged factuality/coverage/usefulness standards, strong comparator and eligible human roles. Avoids unsupported extraction-format substitution. Actual source completeness/new-scope agreement required first.'}]
    save(OUT/'Allocation_and_Precision_Results.json',{'provisional_groups':len(groups),'candidate_pages':40,
        'source_group_page_sizes':[len(g['source_classes']) for g in groups],'options':options,'precision':metrics,
        'interpretation':'Exact one-sided binomial limits concern any-error independent-group indicators only, not pooled event risk, HFSL, micro-F1 or a distribution-free guarantee for dependent groups. The10threshold bound is a precision illustration, not a newly imposed original-protocol gate.',
        'power_limit':'Actual power for a.01micro-F1 gain cannot be inferred from page/group counts alone. No new outcome variance is available. A20group study cannot be advertised as equally precise as the original64test groups. Keep actual intervals and accept negative/inconclusive results.',
        'predictions_used':False,'acceptance_thresholds_lowered':False})
    save(PRIVATE/'Unactivated_5_20_Group_Allocation.json',{'selection_seed':20260905,'allocation':allocation,
        'status':'SOURCE_ONLY_COMPUTED_NOT_APPROVED_NOT_RELEASED','predictions_used':False})
    save(PRIVATE/'Conditional_RQ4_Group_Reserve_Order.json',{'seed':20260905,'group_reserve_order':roster,
        'first20_representative_sources':sorted(first20),'first20_proposed_source_records':sum(r['source_class'] in first20 for r in source),
        'selection_rule':'After actual source-scope agreement and eligibility: first20eligible groups, using the first eligible complete source in the fixed within-group priority. Eligibility determined without prediction or feasible-window results. Stop if fewer20eligible.',
        'status':'CANDIDATE_RESERVE_ONLY_NOT20VERIFIED_SCHEDULES','outcome_conditioning':False})
    with (OUT/'Group_Precision.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(metrics[0]));w.writeheader();w.writerows(metrics)
    print(json.dumps({'5group_upper95':precision(5),'20group_upper95':precision(20),'65group_upper95':precision(65),
        'computed_validation_pages':sum(len(g['source_classes']) for g in validation),'computed_test_pages':sum(len(g['source_classes']) for g in test),
        'conditional_RQ4_review_records':sum(r['source_class'] in first20 for r in source)},indent=2))

if __name__=='__main__':main()
