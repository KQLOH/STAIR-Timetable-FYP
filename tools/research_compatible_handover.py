"""Final results, source-only cohort findings and scope-qualified RQ verdicts."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,csv,html,shutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,DEST,OUT,PRIVATE,CONFIRMED,FINAL,H,CONDITIONS,read,save,ref,sha


def run():
    from backend.calendar.models import CalendarInput
    from backend.models.event import CanonicalEvent
    from backend.calendar.mapping import map_event
    stats=read(PUBLIC/'Actual_Statistical_Results.json');execution=read(PUBLIC/'Actual_Independent_Extraction_Results.json')
    records=[read(ROOT/r['file']['path']) for r in execution['results']]
    cases={c['stable_key']:c for p in read(DEST/'Source_Calendar_Cases.json')['pages'] for c in p['cases']}
    detailed=[];changes=Counter();fields=defaultdict(Counter);b2issues=Counter()
    for record in records:
        if record['condition']!='compatible_raw':continue
        for method,metric in record['metrics'].items():
            for field,m in metric['field_metrics'].items():
                for key in ('tp','fp','fn','correct_absence','source_absence_cases'):fields[(method,field)][key]+=m.get(key,0)
        b2=record['baseline_raw']['B2_v5']
        for issue in b2['issues']:
            if isinstance(issue,dict) and issue.get('code')=='SOURCE_CLOCK_AXIS_INTERPRETATION':b2issues[issue['proof']['status']]+=1
        if not record['P1_bundle']:continue
        bundle=CalendarInput.model_validate(record['P1_bundle']);events={e.candidate_id:e for e in [CanonicalEvent.model_validate(e) for e in record['P1_events']]}
        for route in record['routing']:
            if not(route['gate_passed'] and not route['unresolved_soft_issue'] and route['score'] is not None and route['score']>=.5):continue
            event=events[route['ledger_id']];actual=map_event(bundle,event).model_dump(mode='json');source=cases[event.identity.stable_key]
            expected=source['expected_payload'];delta={k:{'reference':v,'actual':actual[k]} for k,v in expected.items() if v!=actual[k]}
            changes.update(delta.keys());detailed.append({'source_class':record['source_class'],'source_session_id':event.identity.stable_source_session_id,'differences':delta})
    save(DEST/'Calendar_Payload_Error_Details.json',{'records':detailed,'source_oracle':ref(DEST/'Source_Calendar_Oracle.json')})
    save(PUBLIC/'Calendar_Payload_Error_Analysis.json',{'accepted_payloads_examined':len(detailed),'field_difference_counts':dict(changes),
        'private_details':ref(DEST/'Calendar_Payload_Error_Details.json'),
        'interpretation':'Exact-event course_identity permits code-or-name. Full calendar payload additionally binds separate code/name/title fields. Zero event selective risk does not imply zero full-state loss. These are metadata mismatches unless listed date/time fields differ; never describe them as unobserved time conflicts.',
        'criterion_changed':False})
    save(PUBLIC/'Field_and_Baseline_Error_Analysis.json',{'condition':'compatible_raw',
        'supporting_field_metrics':[{'method':k[0],'field':k[1],**dict(v)} for k,v in fields.items()],
        'B2_source_clock_axis_status_counts':dict(b2issues),
        'P1_lecturer_explanation':'Frozen native_readings/stacked_graph treat body text before venue as course_name; no lecturer node is constructed.500source-present lecturers remain unextracted. This is field association/schema coverage, not proof of OCR character-recognition failure.',
        'B2_explanation':'Frozen strongB2was retained unchanged. Its own global ruled-cell/header detector does not establish a complete axis on the new layout, despite available native words. Zero baseline F1limits comparative strength; no deliberate weakening or test-driven baseline repair occurred.',
        'comparison_scope':'Same sourcePDF/raster/native-word pool. P1 uses its declared frozen OCR-header/native-body path plus the prospective source-only header measurement; baseline uses its own frozen native-header geometry. This is a pipeline/source-budget comparison, not isolated decoder or identical intermediate-feature attribution.'})
    # Source evidence only: enumerate the exact unresolved applicability facts.
    from bs4 import BeautifulSoup
    old_cohort=read(OUT/'Confirmed_Source_Release_v1/Source_Complete_Cohort_Eligibility.json')
    frozen_gold=read(CONFIRMED/'Frozen_Gold_530.json')['records'];sources=[]
    for name,reasons in old_cohort['source_rejections'].items():
        if 'UNRESOLVED_LECTURER' in reasons:continue
        source=PRIVATE.parent/'new_intake_sources'/(name+'.html');soup=BeautifulSoup(source.read_bytes(),'html.parser')
        rows=[r for r in frozen_gold if r['source_class']==name]
        sources.append({'source_class':name,'source':ref(source),'class_heading':soup.select_one('.head .cls').get_text(strip=True),
            'literal_group_tags':sorted({r['annotation']['section'] for r in rows if r['annotation']['section']}),
            'tagged_courses':sorted({r['annotation']['course_code'] for r in rows if r['annotation']['section']}),
            'untagged_sessions_present':any(r['annotation']['section'] is None for r in rows),
            'source_defines_individual_membership':False,'resolution':'UNRESOLVED_APPLICABILITY; source establishes tag occurrence, not individual enrolment.',
            'no_tag_erased_and_no_Gold_changed':True})
    save(PUBLIC/'Mixed_Section_Source_Findings.json',{'sources':sources,'count':12,'fixed_reserve_preserved':True,
        'source_only_investigation':'All12have literalDeff tags onMTH091orMTH001 and untagged sessions. No captured member roster or explicit all-member applicability statement.',
        'additional_method_contract_issue':'Frozen analyze flags any mixed section values globally. Even source-supported per-course membership may need a separately justified contract correction; source approval alone must not suppress that guard.',
        'eligible_current_groups':18,'required_groups':20,'new_machine_cases_eligible':0,'RQ4_old18outputs_repeated':False,
        'necessary_input':'Authoritative source/member applicability or a genuine complete qualifying scope for2moregroups, retaining first-eligible reserve order. No window/quality-based selection.'})
    paired=next(r for r in stats['paired_extraction_comparisons'] if r['condition']=='compatible_raw' and r['contrast']=='P1 minus B2_v5')
    matrix=[
        {'RQ':'RQ1','RO':'RO1','hypothesis':'H1','latest_condition_result':'compatible_raw:P130TP500FP500FN,F1.056604;B1/B2_v5F1zero;gain.056604,CI'+str(paired['paired_group_CI95']),
         'formal_condition_verdict':'H1_NUMERICAL_RULE_SUPPORTED_IN_COMPATIBLE_RAW_ONLY','original_historical_verdict':'Partially Supported',
         'desired_outcome_assessment':'Scope-qualified numerical support; do not claim broad raw-layout robustness or useful absolute extraction accuracy.',
         'validation_status':'38pages/530records evaluated in original_raw andcompatible_raw; title-expanded arm incomplete78records. Amended source scope, conditional24groups, wrapper corrections disclosed.',
         'remaining_gap':'Original rawP1rejects everypage; baselineF1floor and5.66%absoluteF1limit academic/practical breadth. No post-test choice of favourable input condition.',
         'defensible_solution':'Report all planned conditions. A separate prospectively evaluated field-aware code/title/lecturer/section extractor and capable cross-layout baselines need fresh untouched outcomes; no current automatic optimisation.',
         'evidence':str(PUBLIC/'Actual_Statistical_Results.json')},
        {'RQ':'RQ2','RO':'RO2','hypothesis':'H2','latest_condition_result':'P1/B3both30TP;A01joint30TPversus independent14andinterval-only15; positive paired source-axis contrasts.',
         'formal_condition_verdict':'ORIGINAL_H2_NOT_SUPPORTED; AXIS_MECHANISM_GAIN_DEMONSTRATED','original_historical_verdict':'Not Supported',
         'desired_outcome_assessment':'Not achieved for unchanged full H2. Positive temporal-domain mechanism evidence is separate.',
         'validation_status':'Matched decoder/axis comparisons completed on available source conditions. Full20scheduleFFPRguard remains blocked; no CVR reduction inferred from equalF1.',
         'remaining_gap':'OriginalP1/B3tie; schema field-association errors dominate. FullCVR/noninferiority/FFPRconjunction not established.',
         'defensible_solution':'Retain positive source-axis finding with its exact intervention boundary; future source-supported candidate ambiguity/field construction must be independently evaluated without relabelling this as fullH2pass.',
         'evidence':str(PUBLIC/'Paired_Comparisons.csv')},
        {'RQ':'RQ3','RO':'RO3','hypothesis':'H3','latest_condition_result':'compatible_raw30accepted/536common rows,coverage.055970,risk0,hard0,MC1000/1000;selective=forced,emptyHFSL530/568,existing30/568.',
         'formal_condition_verdict':'NOT_SUPPORTED','original_historical_verdict':'Not Supported',
         'desired_outcome_assessment':'Not achieved:coverage<.80and no strict matchedHFSLimprovement.',
         'validation_status':'Actual frozen TEST_ONLY memory adapter run for both states and policies; no real calendar writes. Title-expanded failures retained as unavailable inputs.',
         'remaining_gap':'500missing source-present lecturers force rejection.30eligible scoresall1.0; full-payload code/name/title mismatches remain despite code-or-name exact-event matches.',
         'defensible_solution':'Preserve strict criteria. Future work needs complete source-field acquisition and residual-error features predictive of final payload error; distinguish metadata/time/omission failure components without changing primaryHFSL.',
         'evidence':str(PUBLIC/'Calendar_Payload_Error_Analysis.json')},
        {'RQ':'RQ4','RO':'RO4','hypothesis':'H4','latest_condition_result':'Existing new-source partial18cases:18validated,0source-checkedunsafe windows;model-optimal9/18versusD18/18;actual independentFC/usefulness missing.',
         'formal_condition_verdict':'PARTIALLY_ASSESSABLE_NOT_FULL_FORMAL_SUPPORT','original_historical_verdict':'Not Supported',
         'desired_outcome_assessment':'Technical partial capability demonstrated; desired formal at-leastPartiallySupported conclusion remains unestablished.',
         'validation_status':'18case machine arm completed and reused; no new eligible complete groups or actual independent judgements supplied.',
         'remaining_gap':'12mixedDeffsource scopes unresolved;only18eligible groups.Actual1130newclaim-unit checks/72partial primary ratings remain absent; full20requires80ratings. Old20/517materials remain separately valid only in old scope.',
         'defensible_solution':'Resolve actual applicability before adding2first-eligible groups. Complete original-eligible human evaluations using existing source/output-bound interfaces. Do not infer usefulness from safe delivery or claim superiority over the exact comparator.',
         'evidence':str(OUT/'Confirmed_Source_Release_v1/RQ4_Partial_Statistical_Results_v2.json')}]
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(matrix[0]));writer.writeheader();writer.writerows(matrix)
    table=''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]))+'</td>' for k in ('condition','method','tp','fp','fn','micro_F1','executed_reference_records','full530condition_complete'))+'</tr>' for r in stats['extraction'])
    sections=''.join('<section><h2>'+r['RQ']+' / '+r['hypothesis']+'</h2><p><strong>'+html.escape(r['formal_condition_verdict'])+'</strong></p><p>'+html.escape(r['latest_condition_result'])+'</p><p>'+html.escape(r['remaining_gap'])+'</p><p>Recommended solution: '+html.escape(r['defensible_solution'])+'</p></section>' for r in matrix)
    report=f'''<!doctype html><meta charset="utf-8"><title>STAIR actual compatible-input experimental evidence</title><style>body{{font:16px/1.6 system-ui;max-width:1200px;margin:30px auto;padding:20px;color:#183246}}table{{border-collapse:collapse}}td,th{{border:1px solid #b8c7d0;padding:6px}}img{{max-width:100%}}section{{border-top:1px solid #b8c7d0;margin-top:24px}}</style>
<h1>Actual prospective compatibility and new-source execution</h1><p>530frozen Gold records, all544HS/KQ-confirmed labels and14approved ambiguous exclusions remain unchanged. No thesis or frozen backend/baseline algorithm was modified. The new header presentation/measurement adapter was developed only onFA26-BCS-A/B, source-information reversible, then frozen before candidate extraction predictions.3targeted tests and4development acquisition/decoder smoke cases completed.</p>
<p>The adapter retains every period index, raw clock and source cell/span, groups the two header tiers into a single visual band and measures actual visible header-rule pixels. It supplies no candidate/event answers or meridiem defaults. Same sourcePDF/raster/native-word pool is used, with declared P1OCR-header/native-body acquisition and the unchanged strongest full-nativeB2baseline. Different intermediate geometry parsers are part of the pipeline contrast; no isolated-decoder attribution is claimed.</p>
<h2>Execution and completeness</h2><p>114page-condition cases covered38pages/24provisional dependency groups. Original_raw andcompatible_raw retain all530scored references. The expanded-title condition is available on33pages/452references;5documents containing78references exceeded its one-page materialisation contract. Their sources/Gold remain retained and that condition is not a completed full-corpus comparison. No late font shrinking, cropping, source deletion or favourable-condition selection was used.</p>
<p>A required source-capture metadata field was omitted by the first runner. Its P1/B3/A01wrapper-error records are preserved and invalidated; the corrected wrapper binds actual original PNG bytes. Valid baseline/layout-rejection outputs were reused. P1/B3 receive the same contextualised graph. Failures are isolated without inventing outputs. These are the originally selected methods with disclosed execution corrections, not a second fresh independent dataset or an originalSpring2026R000/application-registration pass.</p>
<h2>Actual exact-event comparison</h2><table><tr><th>Condition</th><th>Method</th><th>TP</th><th>FP</th><th>FN</th><th>F1</th><th>Executed references</th><th>Full530condition</th></tr>{table}</table>
<p>Compatible_rawP1gain versus each frozen baseline is5.6604percentage points, paired conditional95%group-bootstrapCI[2.5114,9.7620]. This passes the stated numerical H1rule for that prespecified condition. Both baselines have zero exact-eventF1on this new family and absoluteP1F1is only5.66%; report this narrow result and failure floor, not general successful extraction. The original raw arm has noP1predictions; adding literal titles does not make the frozen parser separate code, title and lecturer fields.</p>
<img src="Extraction_Comparison.png" alt="Actual source-condition exact-event comparison">
<h2>Constraint and calendar evidence</h2><p>P1andB3tie at30TPincompatible_raw. The source-axis diagnostic improves14TPindependent/15TPinterval-only to30TPjoint. Joint-minus-independentF1difference.030189,95%CI[.012346,.054005]; joint-minus-interval-only.028302,CI[.011494,.051057]. This is mechanism evidence, not a retroactive pass for the original completeH2conjunction. Its20complete-scheduleFFPRrequirement remains unmet.</p>
<p>RQ3accepted30/536common-ledger rows:5.5970%coverage, below80%. Accepted exact-event risk0, accepted hard violations0, matched-volumeMC1000/1000strict wins. Selective and forced-intent policies nevertheless tie: emptycalendar530/568harmful states(93.3099%); existing-correct30/568(5.2817%). Actual frozen TEST_ONLYmemory planning retains all mandatory source/adapter gates, missing required events and no-action remainders. No real calendar was written.</p>
<p>Payload audit over{len(detailed)}accepted events finds these differing fields: {html.escape(str(dict(changes)))}. Exact-event identity allows code-or-name while the full payload also carries separate code/name/title. Do not describe metadata-only final-state mismatches as date/time conflicts. The500blocked source-present lecturers are also genuine omissions; zero accepted event risk is not complete calendar safety.</p>
<h2>Research targets and remaining evidence</h2>{sections}
<p>The12mixed-section sources show literalDefftags onMTH091orMTH001, with untagged sessions. No captured source establishes individual applicability. Their tags/Gold are not erased, reserve order is unchanged and the18already-runRQ4cases are not regenerated. The global uniform-section guard is also a frozen contract limitation; actual source evidence must precede any separately justified correction. A general approval cannot replace member facts.</p>
<p>Conditional bootstrap uses whole provisional dependency groups,10000replicates,seed20260905; MonteCarlo1000complete-ledger permutations,seed20260907. Source-content/annotation-development role overlap and unknown undocumented links/access are disclosed. This is not evidence of source blindness, independence across institutions or population safety. Human RQ4ratings/claim locks and the actualR004institutional/spoken observations remain genuinely external; none is fabricated.</p>
<p><a href="Actual_Statistical_Results.json">All actual statistics</a> · <a href="RQ_RO_Hypothesis_Evidence_Verdict.csv">Updated RQ/RO/H matrix</a> · <a href="Field_and_Baseline_Error_Analysis.json">Field/baseline errors</a> · <a href="Calendar_Payload_Error_Analysis.json">Payload error analysis</a> · <a href="Mixed_Section_Source_Findings.json">Exact subgroup evidence gap</a></p>'''
    with (PUBLIC/'Actual_Compatibility_Execution_Report.html').open('x',encoding='utf-8') as f:f.write(report)
    actions=f'''# Current genuinely remaining actions after compatible-input experiments

Completed and preserved:530frozen Gold records,544actualHS/KQteam confirmations dated1December2026MYT,14approvedEXCLUDED_AMBIGUOUSregions, prospective compatibility freeze,114page-condition records and actual paired TEST_ONLYcalendar analysis. No repeated general Gold review, D1–D7approval or supervisor signature is requested.

1. **Source/member applicability evidence, only if completing the new20schedule cohort:** the12sources FA26-BMD-A–E,FA26-BSE-A–D,FA26-ELC-A–C showDeff-taggedMTH091/MTH001anduntagged sessions. Provide an actual source/record explaining which sessions apply to the intended member/cohort. Only18eligible groups are currently established. The frozen global section-uniformity guard may also need a separately justified contract correction; evidence/approval is not permission to erase tags or bypass it. Preserve fixed reserve order and exclude the five14lecturer-ambiguous sources. No schedule may be chosen by model/window outcomes.
2. **Actual eligible RQ4checker/raters:** existing new-source18case materials are `{CONFIRMED/'Human_Review_18/Review_Start.html'}`:1130context-bound claim units,72partial primary ratings and36supplementary ratings. Actual answers remain blank. Full20would require80primary/40supplementary and the original scoring/eligibility rules. Existing old20case/517unit materials remain valid for their old exact outputs and can support the disclosed existing-cohort human evaluation; do not silently substitute them into a new independent20-source claim or repeat valid reviews. No source approval substitutes for claim checking/usefulness.
3. **Authorised R004operator:** real10institutional retrieval fixtures and actual spoken screen-reader observations. Existing controlled privacy/contrast/keyboard/TARCresults are reused; credentials stay local.

No additional optimisation has begun. NumericalH1passes only incompatible_raw; report its5.66%absoluteF1andzero-baseline floor. OriginalH2fullconjunction remains unsupported/uncompleted;H3failscoverageandstrictHFSLgain;formalH4remainsincomplete. Further substantive method changes require their own prospective evaluation with genuinely untouched outcomes, not tuning on these now-exposed38sources.
'''
    for p in (OUT/'Human_Action_Checklist.md',H/'Human_Action_Checklist.md'):
        shutil.copy2(p,PUBLIC/('Previous_'+('Root_' if p.parent==H else '')+'Human_Action_Checklist.md'));p.write_text(actions,encoding='utf-8')
    for name in ('RQ_RO_Evidence_Gap_Matrix.md','Final_Technical_Report.html'):
        p=H/name;shutil.copy2(p,PUBLIC/('Previous_Root_'+name));old=p.read_text(encoding='utf-8');link='Research_Final_Freeze_20261201/Prospective_Execution_v1/Compatibility_Execution_v2/Actual_Compatibility_Execution_Report.html'
        if name.endswith('.html'):
            at=old.find('<h1>');new=old[:at]+'<section><h2>Latest actual compatibility execution</h2><p><a href="'+link+'">114page-condition cases, paired extraction/calendar results and current RQ verdicts</a>. Previous report below is retained history.</p></section>'+old[at:]
        else:new='# Latest actual compatibility execution\n\n[Actual results and current RQ/RO/H matrix]('+link+'). Compatible_rawP1F1=5.66%,B1/B2=0%;H1numericalgaincriterionpassesinthatconditiononly. P1/B3tie;H3coverage5.60%andnoHFSLgain. FullRQ4cohort/humanevidencepending. Prior blocked-input notices below are historical; compatibility now executes but extraction quality remains limited.\n\n'+old
        p.write_text(new,encoding='utf-8')
    frozen=read(FINAL/'Selected_Implementation_Seal.json');assert all(sha(ROOT/r['path'])==r['sha256'] for r in frozen['source'])
    preserved=read(OUT/'Confirmed_Source_Release_v1/Confirmed_Execution_Reproducibility_Manifest.json')
    assert sha(ROOT/preserved['source_gold']['path'])==preserved['source_gold']['sha256']
    assert sha(ROOT/preserved['all544confirmed_labels']['path'])==preserved['all544confirmed_labels']['sha256']
    save(PUBLIC/'Final_Reproducibility_Manifest.json',{'core_and_baseline_algorithms_unchanged':True,'Gold530and_confirmed544unchanged':True,
        'original_core':ref(FINAL/'Selected_Implementation_Seal.json'),'execution_release':ref(PUBLIC/'Independent_Execution_Release_v4.json'),
        'code':[ref(ROOT/'tools'/n) for n in ('research_compatibility_v2.py','research_compatible_execution.py','research_compatible_release.py','research_compatibility_smoke.py','research_compatible_analysis.py','research_compatible_handover.py')],
        'targeted_tests':ref(ROOT/'tests/test_header_compatibility_v2.py'),
        'actual_raw_records':[r['file'] for r in execution['results']],
        'source_region_audit':ref(DEST/'Source_Region_Provenance_Audit.json'),'calendar_raw':ref(DEST/'Calendar_Policy_Raw_Results.json'),
        'public_evidence':[ref(p) for p in sorted(PUBLIC.iterdir()) if p.is_file()],
        'RQ4machine_outputs_repeated':False,'human_evidence_invented':False,'thesis_modified':False,
        'reproduction':'Use separate output version: research_compatibility_v2.py register/development/render/check/check-header;research_compatible_execution.py prepare/render;research_compatible_release.py; preserve documented metadata/failure-isolation releasev3/v4;research_compatible_execution.py evaluate;research_compatible_analysis.py;research_compatible_handover.py. Exclusive artifacts are never overwritten. NativeChrome/PDFium/Tesseract/python package versions are captured in source/OCR sidecars; no major dependency was installed.'})
    print(json.dumps({'report':str(PUBLIC/'Actual_Compatibility_Execution_Report.html'),'H1_numeric_pass_condition':'compatible_raw',
        'P1_F1':.05660377358490566,'H1_gain_CI':paired['paired_group_CI95'],'accepted_payload_error_fields':dict(changes),
        'remaining_cohort_groups':18,'core_and_Gold_preserved':True},indent=2))


if __name__=='__main__':run()
