"""Record explicit 1 December 2026 team confirmation; never infer extra facts."""
from pathlib import Path
from collections import Counter
from datetime import date
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINALPRIVATE,read,save,ref,sha
PUBLIC=OUT/'Confirmed_Source_Release_v1';DEST=PRIVATE/'Confirmed_Source_Release_v1'


def confirm():
    PUBLIC.mkdir();DEST.mkdir()
    prior=OUT/'Source_Verification_544_v2';entry=read(prior/'Consolidated_Review_Entry.json')
    assessments=ROOT/entry['assessment_binding']['path'];assert sha(assessments)==entry['assessment_binding']['sha256']
    interface=ROOT/entry['entry']['path'];assert sha(interface)==entry['entry']['sha256']
    package=read(assessments);assert len(package['records'])==544
    confirmation={'record_type':'EXPLICIT_USER_REPORTED_ACTUAL_HS_KQ_TEAM_CONFIRMATION',
        'review_date':'2026-12-01','review_timezone':'Asia/Kuala_Lumpur','review_date_basis':'Explicit date supplied by user,1December2026(MYT); no time of day invented.',
        'statements':[{'reviewer':'HS','statement':'Checked and Approved by HS'},
                      {'reviewer':'KQ','statement':'Checked and Approved by KQ'}],
        'user_statement':'Both HS and KQ have reviewed the prepared Consolidated_544_HS_KQ_v2 assessments and confirmed their satisfaction.',
        'user_scope':'Accept the reviewed source-supported proposals and corrections within the scope of this confirmation. Preserve the14 unresolved lecturer states without guessing missing values. Do not infer institutional completeness or other facts beyond the actual confirmation.',
        'reviewed_assessments':ref(assessments),'reviewed_interface':ref(interface),
        'original_proposals':ref(FINALPRIVATE/'Source_First_Review/Source_First_Annotations_v2.json'),
        'scope_records':544,'single_legend_lecturer_corrections':34,'unresolved_lecturer_states_preserved':14,
        'external_communication_record':None,'individual_signature_or_export_invented':False,
        'not_claimed':['Independent external source verification','Independent RQ4 usefulness ratings','Independent RQ4 claim check','Individual enrolment completeness','Institutional dates or unlisted exceptions'],
        'AI_preparation_provenance_separate':{'assessment_code':ref(ROOT/'tools/research_source_team_review.py'),
            'method':'AI-assisted source-first annotations and literal/geometry cross-check, then actual HS/KQ team review reported explicitly by user.'}}
    save(PUBLIC/'Confirmed_HS_KQ_Review.json',confirmation)
    labels=[]
    for row in package['records']:
        label={'record_id':row['record_id'],'source_class':row['source_class'],'annotation':row['ai_proposed_annotation'],
            'source_evidence':row['source_evidence'],'original_annotation':row['original_proposed_annotation'],
            'accepted_corrections':row['ai_proposed_corrections'],
            'HS_statement':'Checked and Approved by HS','KQ_statement':'Checked and Approved by KQ',
            'confirmation':ref(PUBLIC/'Confirmed_HS_KQ_Review.json'),'review_date':'2026-12-01','review_timezone':'Asia/Kuala_Lumpur',
            'source_uncertainty_preserved':row['ai_proposed_annotation']['field_states']['lecturer']=='UNRESOLVED'}
        labels.append(label)
    assert len(labels)==544 and sum(r['source_uncertainty_preserved'] for r in labels)==14
    assert sum(r['annotation']['field_states']['lecturer']=='PRESENT' for r in labels)==500
    save(DEST/'Team_Confirmed_Annotations_544.json',{'records':labels,'confirmation':ref(PUBLIC/'Confirmed_HS_KQ_Review.json'),
        'status':'TEAM_CONFIRMED_SOURCE_ANNOTATIONS;14UNRESOLVED_FIELDS_RETAINED; NOT_FULL_FORMAL_GOLD_RELEASE',
        'source_absence_is_not_an_error':True,'actual_independent_ratings_or_claim_checks':False})
    unresolved=[{'record_id':r['record_id'],'source_class':r['source_class'],
        'field':'lecturer','state':'UNRESOLVED','candidate_source_literals':r['accepted_corrections']['lecturer']['source_candidates'],
        'selector':r['source_evidence']['selector'],'source':r['source_evidence']['source']} for r in labels if r['source_uncertainty_preserved']]
    save(PUBLIC/'Unresolved_Lecturer_Dispositions.json',{'records':unresolved,'count':14,
        'source_class_counts':dict(Counter(r['source_class'] for r in unresolved)),
        'confirmed_fact':'Team confirmed UNRESOLVED state; no lecturer guessed.',
        'open_evaluation_disposition':'No new exclusion or exact-match field waiver inferred from confirmation. Existing two-DEV venue exception is not extended.',
        'recommended_disposition':'Use applicable EXCLUDED_AMBIGUOUS source-region rule, retain raw labels/evidence and report all14 exclusions. Keep the five affected sources out of the complete-schedule cohort; never filter by prediction quality.'})
    separation=read(OUT/'Prospective_Source_Separation.json');classes={c for g in separation['test_candidate_groups'] for c in g['source_classes']}
    assert classes=={r['source_class'] for r in labels}
    byclass=Counter(r['source_class'] for r in labels)
    sources=[]
    for page in package['pages']:
        assert page['record_count']==byclass[page['source_class']]==page['source_blocks']
        assert page['all_row_geometry_accounted'] and page['class_heading_matches'] and page['clock_interpretations']==1
        assert not page['unmatched_published_grid_selectors'] and not page['source_notices']
        bound=page['source'];assert sha(ROOT/bound['path'])==bound['sha256']
        sources.append({'source_class':page['source_class'],'source':bound,'records':page['record_count'],
            'published_grid_enumeration':'ALL_PUBLISHED_BLOCKS_ACCOUNTED','source_version_heading':page['source_version_heading'],
            'student_enrolment_completeness':'UNKNOWN_NOT_INFERRED','unpublished_exceptions':'UNKNOWN_NOT_INFERRED',
            'undocumented_access_history':'UNKNOWN','institution_issued_PDF':False,
            'source_usage_category':'PUBLIC_INSTITUTIONAL_WEB_TIMETABLE_UNDER_AGREED_SOURCE_EXTENSION',
            'source_owner_permission_document':'NOT_CREATED','predictive_outcome_accessed':False})
    controlled=read(FINALPRIVATE/'Source_First_Review/Controlled_Calendar_Reference_Proposals.json')
    b=controlled['official_semester_bounds'];period=controlled['period']
    assert date.fromisoformat(b['start'])<=date.fromisoformat(period['start'])<=date.fromisoformat(period['end'])<=date.fromisoformat(b['last_class_day'])
    save(PUBLIC/'Completed_Source_Eligibility_Checks.json',{'sources':sources,'pages':38,'records':544,'dependency_groups':24,
        'review':ref(PUBLIC/'Confirmed_HS_KQ_Review.json'),'confirmed_annotations':ref(DEST/'Team_Confirmed_Annotations_544.json'),
        'dependency_evidence':ref(prior/'AI_Source_Verification_Results.json'),'proposed_partition':ref(OUT/'Prospective_Source_Separation.json'),
        'explicit_development_group_excluded':['FA26-BCS-A','FA26-BCS-B'],'additional_unobserved_source_dependencies':'UNKNOWN_NOT_ASSERTED_ABSENT',
        'controlled_calendar':ref(FINALPRIVATE/'Source_First_Review/Controlled_Calendar_Reference_Proposals.json'),
        'controlled_period_is_within_official_semester':True,'institutional_effective_dates_or_actual_exception_absence_claimed':False,
        'formal_Gold_release':'PENDING_UNRESOLVED_RECORD_DISPOSITION_AND_INPUT_COMPATIBILITY',
        'candidate_predictions_accessed':0})
    print(json.dumps({'team_confirmed':544,'lecturer_present':500,'lecturer_source_absent':30,'lecturer_unresolved':14,
        'source_pages_checked':38,'date':'2026-12-01 MYT','candidate_predictions':0},indent=2))


if __name__=='__main__':confirm()
