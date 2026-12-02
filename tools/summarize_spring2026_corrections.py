"""Section-mapped statistics and handover, never inference or parameter tuning."""
from collections import Counter
import csv,html,json,shutil,subprocess,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_corrected_execution import OUT,H,PRIVATE,CLOSED,DEV,BASE,read,save as create_save,ref,matcher
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def save(path,value):
    if path.exists():
        if read(path)!=value:raise ValueError('Previously completed analysis changed: '+str(path))
        return
    create_save(path,value)

def csvfile(path,rows):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def plot(path,title,labels,values,ylabel):
    fig,ax=plt.subplots(figsize=(8.2,4.6));bars=ax.bar(labels,values,color=['#315c83','#b26c42','#547965','#7a6590'][:len(labels)])
    ax.set(title=title,ylabel=ylabel,ylim=(0,1.08));ax.spines[['top','right']].set_visible(False)
    for bar,value in zip(bars,values):ax.text(bar.get_x()+bar.get_width()/2,value+.025,f'{value:.2%}',ha='center')
    fig.tight_layout();fig.savefig(path,dpi=200);plt.close(fig)
def main():
    strict=matcher()
    p2=read(OUT/'PRE02/summary.json');p3=read(OUT/'PRE03/pre03_selection.json')
    extraction=read(OUT/'R001_R002/results.json');calendar=read(OUT/'R003/results.json');ablation=read(OUT/'R006/ablations.json')
    ffpr=read(OUT/'R002/FFPR.json');r5=read(H/'R005_Formal_Local_v1/generation_results.json')
    robustness=read(OUT/'R006/robustness_results_v2.json')
    pages={r['page_id']:r for r in read(CLOSED/'pre01_corpus_bundle.json')['pages']}
    groups=sorted({r['dependency_group'] for r in pages.values() if r['partition']=='test'})
    draws=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),size=(10000,len(groups)))
    sample={};correct_pairs={};emitted={};by_group={};boot_f1={};boot_recall={}
    for method in ('P1','B3'):
        records=[read(p if method=='P1' else p.with_name('B3.json')) for p in sorted((PRIVATE/'test').glob('page_*/decoded.json'))]
        correct_pairs[method]={r for d in records for p,r in d['metrics']['exact_pairs']}
        emitted[method]=sum(len(d['predictions']) for d in records)
        counts=np.array([[sum(r[k] for r in extraction['page_counts'] if r['method']==method and r['group']==g) for k in ('tp','fp','fn')] for g in groups])
        s=counts[draws].sum(axis=1);boot_f1[method]=2*s[:,0]/(2*s[:,0]+s[:,1]+s[:,2]);boot_recall[method]=s[:,0]/(s[:,0]+s[:,2])
    eligible_groups=716
    group_coverage=emitted['P1']/eligible_groups
    raw_cv=extraction['CVR'];cv={m:raw_cv[m]['violations']/raw_cv[m]['events'] if raw_cv[m]['events'] else None for m in raw_cv}
    # The corrected graph adds only scenario domains. All originally scored
    # source field domains are unchanged, so the existing viability proof holds.
    projection=read(DEV/'reference_projection.json');scored_fields=set(projection['gold_fields'].values())-{'course_identity'}|{'course_code','course_name'}
    from tools.spring2026_corrected_execution import settings_config,graph_for_frame
    settings,config=settings_config();domain_proof=True
    for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
        d=read(path);frame=read(ROOT/d['frame']['path']);before=frame['sealed_stacked_graph'];after=graph_for_frame(frame,settings)
        for old,new in zip(before['groups'],after.groups):
            domain_proof &= all(old['domains'][f]==[n.model_dump(mode='json') for n in new.domains[f]] for f in scored_fields)
    assert domain_proof
    viable=set(read(H/'Formal_Test_Results_v1/viable_reference_trace.json')['viable_reference_ids'])
    lost=correct_pairs['B3']-correct_pairs['P1'];p=extraction['metrics']['P1']['exact_event'];b=extraction['metrics']['B3']['exact_event']
    recall_lower=float(np.quantile(boot_recall['P1']-boot_recall['B3'],.05))
    h2_conditions={'strict_CVR_improvement':cv['P1'] is not None and cv['B3'] is not None and cv['P1']<cv['B3'],
        'recall_one_sided_lower_bound_at_least_minus_02':recall_lower>=-.02,'group_coverage_at_least_95':group_coverage>=.95,
        'precision_loss_at_most_02':b['precision']-p['precision']<=.02,'F1_loss_at_most_02':b['f1']-p['f1']<=.02,
        'gross_constraint_loss_at_most_02':len(lost)/len(viable)<=.02,
        'FFPR_guard':ffpr['metrics']['P1']['FFPR']<=ffpr['metrics']['B3']['FFPR']}
    ablation_intervals={}
    for method in ('A1','A2'):
        counts=np.array([[sum(r[k] for r in ablation['page_counts'] if r['method']==method and pages[r['page']]['dependency_group']==g) for k in ('tp','fp','fn')] for g in groups])
        s=counts[draws].sum(axis=1);v=2*s[:,0]/(2*s[:,0]+s[:,1]+s[:,2])
        ablation_intervals[method]={'F1':ablation['metrics'][method]['exact_event']['f1'],
            'P1_minus_variant_95_CI':np.quantile(boot_f1['P1']-v,[.025,.975]).tolist()}
    calendar_draws={};calendar_ci={}
    for policy in ('P1','B4'):
        records=[read(path) for path in sorted((PRIVATE/'calendar').glob('page_*_'+policy+'.json'))]
        counts=np.array([[sum(sum(r['harmful'] for r in d['common_rows']) for d in records if pages[d['page']]['dependency_group']==g),
            sum(len(d['common_rows']) for d in records if pages[d['page']]['dependency_group']==g)] for g in groups])
        s=counts[draws].sum(axis=1);calendar_draws[policy]=s[:,0]/s[:,1]
        calendar_ci[policy]=np.quantile(calendar_draws[policy],[.025,.975]).tolist()
    calendar_ci['P1_minus_B4']=np.quantile(calendar_draws['P1']-calendar_draws['B4'],[.025,.975]).tolist()
    vpoint=next(r for r in p3['candidate_vector'] if r['tau']==p3['selected_tau'])
    h3_conditions={**calendar['conditions'],'validation_coverage':vpoint['coverage']>=.8}
    h1=all(extraction['paired_intervals'][m]['difference']>=.01 and extraction['paired_intervals'][m]['paired_95_CI'][0]>0 for m in ('B1','B2'))
    verdicts=[{'RQ':'RQ1','RO':'RO1','hypothesis':'H1','verdict':'NUMERICALLY_SUPPORTED_FOR_FROZEN_WEAK_BASELINES' if h1 else 'NOT_SUPPORTED',
        'interpretation':'Source-family extraction evidence; baseline stacked-header incapability limits breadth. Corrected run is post-exposure.'},
        {'RQ':'RQ2','RO':'RO2','hypothesis':'H2','verdict':'SUPPORTED' if all(h2_conditions.values()) else 'NOT_SUPPORTED',
        'interpretation':'C01 activation demonstrated on development; source single-valued domains may still yield no measurable benefit.'},
        {'RQ':'RQ3','RO':'RO3','hypothesis':'H3','verdict':'SUPPORTED' if all(h3_conditions.values()) else 'NOT_SUPPORTED',
        'interpretation':'Persistent local approval, execution and reconciliation exercised. All registered conditions required; no Google/institutional date claim.'},
        {'RQ':'RQ4','RO':'RO4','hypothesis':'H4','verdict':'NOT_SUPPORTED_CRC_FAILED_OTHER_COMPONENTS_UNASSESSED',
        'interpretation':'CRC0/20 is a genuine failed criterion. Final independent claim/window checks and 80 eligible ratings remain unavailable.'}]
    stats={'scope':'POST_EXPOSURE_DEFECT_CORRECTION','H2_conditions':h2_conditions,'H3_conditions':h3_conditions,
        'event_mention_group_coverage':{'emitted':emitted['P1'],'eligible':eligible_groups,'rate':group_coverage},
        'CVR':cv,'recall_one_sided_lower_bound':recall_lower,'viability_domain_equality_proved':domain_proof,
        'viable_references_reused':len(viable),'gross_constraint_losses':len(lost),'ablation_CI':ablation_intervals,
        'HFSL_95_group_bootstrap_CI':calendar_ci,'resamples':10000,'groups':len(groups),'seed':20260905,
        'CI_note':'Paired whole source-dependency groups; percentile/type-7. Conditional on fixed source family, Gold, acquisition and version; not fresh confirmatory inference.',
        'verdicts':verdicts}
    save(OUT/'final_registered_metrics.json',stats)
    # Additional registered reporting units, without changing any decision.
    ledger=[r for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')) for r in read(path)['routing']]
    def accepted(r):return r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=p3['selected_tau']
    review=[r for r in ledger if not accepted(r) and r['gate_passed'] and not r['hard_violation'] and r['review_eligible'] and r['score'] is not None and r['score']>=.40]
    routing_burden={'common_rows':len(ledger),'ACCEPT':sum(accepted(r) for r in ledger),'REVIEW':len(review),
        'ABSTAIN':len(ledger)-sum(accepted(r) for r in ledger)-len(review),'review_routing_rate':len(review)/len(ledger),
        'approval_transactions':{k:{'requested':v['actual_approvals'],'completed':v['actual_approvals'],'covered_actionable_events':v['successful_mutations']} for k,v in calendar['calendar'].items()},
        'REVIEW_cases_opened_corrected_revalidated_approved':{'opened':0,'corrected':0,'revalidated':0,'approved':0},
        'recorded_human_interactions':0,'recorded_human_interactions_per_common_row':0,
        'disclosure':'D7 automated research actions, not participant behaviour. Zero recorded human activity does not demonstrate zero human workload or a usability gain. No timed workload claim.',
        'source_correct_initial_state_control':read(OUT/'R003/development_initial_state_results.json')}
    routing_burden['abstention_rate']=routing_burden['ABSTAIN']/len(ledger)
    save(OUT/'R003/routing_and_confirmation_burden.json',routing_burden)
    per_rule=[];errors=[];error_counts=Counter();gold=read(CLOSED/'test_gold_manifest.json')
    source_refs={(r['page_id'],r['source_session_id']):r for r in gold['events']}
    for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
        d=read(path);page=path.parent.name;frame=read(ROOT/d['frame']['path'])
        preds={r['id']:r for r in d['predictions']};events={e['candidate_id']:e for e in d['events']}
        for method,record in [('P1',d),('B3',read(path.with_name('B3.json')))]:
            raw=record['P1_raw' if method=='P1' else 'raw'];canonical=raw['canonical_output'];lineage=raw['execution_metadata']['candidate_groups']
            for rule in sorted({f['rule_id'] for f in canonical['findings']}):
                fs=[f for f in canonical['findings'] if f['rule_id']==rule];failed={g for f in fs if f['passed'] is False for g in f['group_ids']}
                per_rule.append({'page':page,'method':method,'rule':rule,'raw_findings':len(fs),'raw_passed':sum(f['passed'] is True for f in fs),
                    'raw_failed':sum(f['passed'] is False for f in fs),'raw_unknown':sum(f['passed'] is None for f in fs),
                    'retained_events_affected':sum(lineage[r['id']] in failed for r in record['predictions'])})
        for row in d['routing']:
            event=events.get(row['ledger_id']);authority=frame['authority_by_group'][row['group_id']]
            source=source_refs[(page,authority['source_session_id'])];reference=next(r for r in d['references'] if r['id']==source['reference_event_id'])
            prediction=preds.get(row['ledger_id']);diff={}
            for field,v in reference['fields'].items():
                observed=prediction['fields'].get(field) if prediction else None
                equal=strict.equal(observed,v['value']) if v['state']=='PRESENT' else not strict.present(observed)
                if not equal:diff[field]={'expected_state':v['state'],'reference':v['value'],'observed':observed}
            if diff:
                error_counts.update(diff.keys())
                errors.append({'page':page,'source_reference_id':source['reference_event_id'],'candidate_id':row['ledger_id'],
                    'fields':diff,'accepted_intent':accepted(row),'basis':'Authorised source-session geometry/identity crosswalk; diagnostic only, not a change to maximum-cardinality exact matching.',
                    'calendar_trace':f'data/private_review/Spring2026_Corrected_v1/calendar/{page}_P1.json'})
    csvfile(OUT/'per_rule_violations.csv',per_rule)
    save(OUT/'error_analysis.json',{'field_error_counts_nonexclusive':dict(error_counts),'source_associated_errors':errors,
        'root_cause_after_correction':'Source OCR character/field errors remain under completeness-dominated ranking. No stale C01 validation remains. Six withheld incorrect intents still correspond to missing required events in the primary final-state oracle.',
        'calendar_decomposition':{'P1':{'incorrect_written':calendar['incorrect_intents'],'missing_expected_events':716-calendar['accepted_intents']},
            'B4':{'incorrect_written':calendar['total_incorrect_rows'],'missing_expected_events':0}},
        'new_clean_acquisition':'Matched fresh clean P1 is214/217, unlike cached PRE02 Gold-exact217/217; preserve this acquisition sensitivity, do not replace the PRE02 record or tune to these errors.',
        'robustness_execution_failures':'The v1 clean/JPEG zero summary arose from wrapper KeyError(status), is preserved as invalid execution evidence and is superseded by robustness_results_v2.json. Blur/half grid rejections remain actual algorithm failures.',
        'post_exposure_tuning_performed':False})
    rows=[]
    old=read(H/'Formal_Test_Results_v1/exact_event_metrics.json')
    for method in ('B1','B2','P1','B3'):
        for version,metrics in [('original',old[method]),('post_exposure_corrected',extraction['metrics'][method]['exact_event'])]:
            rows.append({'stage':'R001/R002','version':version,'method':method,**{k:metrics[k] for k in ('tp','fp','fn','precision','recall','f1')}})
    csvfile(OUT/'extraction_comparison.csv',rows);csvfile(OUT/'RQ_RO_Hypothesis_Assessments.csv',verdicts)
    csvfile(OUT/'per_field_results.csv',[{'method':m,'field':f,**v} for m,d in extraction['metrics'].items() for f,v in d['field_metrics'].items()])
    csvfile(OUT/'page_counts.csv',extraction['page_counts'])
    plot(OUT/'5_3_extraction_comparison.png','Corrected extraction: frozen comparators',list(extraction['metrics']),[d['exact_event']['f1'] for d in extraction['metrics'].values()],'Exact-event F1')
    plot(OUT/'5_3_calendar_final_state.png','Common-ledger HFSL: original and corrected', ['Original P1','Original B4','Corrected P1','Corrected B4'],[1,1,calendar['calendar']['P1']['HFSL'],calendar['calendar']['B4']['HFSL']],'Harmful final-state rate')
    plot(OUT/'5_4_clean_component_ablations.png','Conditional component ablations',['P1','A1','A2'],[p['f1'],ablation_intervals['A1']['F1'],ablation_intervals['A2']['F1']],'Exact-event F1')
    risk=[]
    for tau in (.5,.55,.6,.65,.7,.75,.8,.85,.9,.95):
        rows=[r for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')) for r in read(path)['routing']]
        selected=[r for r in rows if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=tau]
        risk.append({'tau':tau,'accepted':len(selected),'incorrect':sum(not r['exact_event_correct'] for r in selected),'coverage':len(selected)/len(rows),
            'risk':sum(not r['exact_event_correct'] for r in selected)/len(selected) if selected else None})
    csvfile(OUT/'5_5_registered_threshold_sensitivity.csv',risk)
    fig,ax=plt.subplots(figsize=(7.5,4.5));ax.plot([r['tau'] for r in risk],[r['coverage'] for r in risk],marker='o',label='Coverage');ax.plot([r['tau'] for r in risk],[r['risk'] for r in risk],marker='s',label='Intent risk');ax.set(xlabel='Registered threshold',ylabel='Rate',ylim=(0,1.05));ax.legend();fig.tight_layout();fig.savefig(OUT/'5_5_threshold_sensitivity.png',dpi=200);plt.close(fig)
    contrast=read(OUT/'r004_contrast_v3.json');contrast_pass=sum(r['outcome']=='PASS' for r in contrast['checks'])
    summary={'PRE02':{k:p2[k] for k in ('status','configurations','threshold_points','feasible_configurations')},'selected_parameters':p2['selected']['parameter_tuple'],
        'PRE03':{'tau':p3['selected_tau'],'point':vpoint},'R001':{k:v['exact_event'] for k,v in extraction['metrics'].items()},
        'R002':{'CVR':cv,'coverage':stats['event_mention_group_coverage'],'FFPR':ffpr['metrics'],'H2':verdicts[1]['verdict']},
        'R003':calendar,'R004':{'contrast_passed':contrast_pass,'contrast_checks':len(contrast['checks']),'targeted_safety_tests':'7 passed natively; original sandbox hard-link failures preserved',
            'no_store_checks':'5/5 actual route error paths','TARC_extraction':'Original0/6 matched, unsupported OCR layout; unchanged recognition reused as negative evidence.',
            'real_institutional_fixtures':0,'required_fixtures':10,'spoken_screen_reader_observation':False},
        'R005':r5,'R006':{'ablations':ablation_intervals,'robustness':robustness['metrics'],'scope':robustness['scope']},
        'source_versions':'Original frozen formal runs preserved; all corrected runs post-exposure, not a new untouched confirmatory sample.'}
    save(OUT/'final_execution_summary.json',summary)
    instructions=f'''# Document Chat — final corrected evidence and writing instructions

Use the existing Chapter5–6 PDF as the writing baseline. Do not describe this correction as a new untouched formal evaluation. Keep the original frozen results as the primary historical run and present the versioned defect-correction evaluation beside them. Preserve the approved20/29/65 split, D1–D7, D2 HS/KQ team verification,11 source exclusions and two development venue exceptions. No new verification or approval is requested.

## Section5.3.1 — extraction / RQ1 / RO1
Use `extraction_comparison.csv`, `R001_R002/results.json`, paired confidence intervals and `5_3_extraction_comparison.png`. Corrected P1 TP{p['tp']},FP{p['fp']},FN{p['fn']},F1={p['f1']:.6f}. Reuse B1/B2 outputs because their implementation/acquisition did not change. Explain B1's520 incomplete placeholders and B2's stacked-header rejection. State the narrow H1 verdict; avoid general strong-baseline superiority or attribution of the entire gain to constraints. Report missing negative controls as unavailable under D4, not zero false positives.

## Section5.3.2 — constraints and calendar / RQ2–RQ3 / RO2–RO3
Use `final_registered_metrics.json`, `R002/FFPR.json`, `R003/results.json` and `5_3_calendar_final_state.png`. Explain the actual context-before-decoding correction and synthetic causal guard. Same-valued source domains may still produce equal P1/B3: report this result without claiming general constraint ineffectiveness. Coverage uses emitted event-mention groups, not bootstrap dependency groups. Include every H2 guard, gross loss and one-sided recall bound.

Compare original primary HFSL100% (716/716) with corrected P1{calendar['calendar']['P1']['HFSL']:.6%} and B4{calendar['calendar']['B4']['HFSL']:.6%}; old91.68% is a supplemental781-row guard statistic. Explain stale validation versus adapter safeguards. Report actual mutations, approvals, UMR, duplicate suppression, reconciliation and all H3 conditions. Separate710-style intent risk from final calendar harm; use actual corrected counts, not copied old counts. The D7 sandbox is local, and effective dates are approved controlled assumptions, not institutional facts. Empty source initial calendars and synthetic adverse tests have different evidence scopes.

## RQ4 subsection — grounded recommendation / RO4
Reuse unchanged `R005_Formal_Local_v1/generation_results.json` and the audit diagnostics.20 initiated cases,16 deadlines,4 JSON/schema failures,20 fallbacks,CRC0/20. Stripping Markdown fences still fails `no_window`; tokenisation conforms20/20. No generation retry, prompt, schema, deadline or model change was made. OVR0/0 and no-window0/0 are N/A. Do not insert FC, medians, kappa or human approvals: independent claim/window checking and80 eligible ratings are absent. These facts alone prevent H4 support; unmeasured subcriteria remain unmeasured.

## Section5.4 — supporting ablations
Use `R006/ablations.json`, `final_registered_metrics.json` and `5_4_clean_component_ablations.png`. The corrected A1 retains the same body candidates, OCR confidence and constructor, removing cross-region header association; common crop acquisition geometry remains and limits the causal claim. A2 normalises local field scores consistently while removing coupling. State zero/null effects honestly and include paired64-group intervals. The original alternate-parser A1 is preserved as a confounded historical variant.

## Section5.5 — robustness and sensitivity
Use `R006/robustness_results_v2.json`, its v2 CSV/figure and `5_5_registered_threshold_sensitivity.csv/png`. Distinguish20 exposed Spring2026 development pages (fixed blur1.5, JPEG40 and half-size transformations, matched clean replay for the shared atlas) from65 test pages and earlier Spring2024 supplementary results. Fresh clean P1 is214/217 (98.62% F1), JPEG204/217 (94.01%); blur and half-size each reject all20 grids and score0. The paired JPEG-minus-clean interval is[-0.088889,-0.009479]. Cached PRE02 remains217/217; the three fresh-acquisition differences must be reported. Unsupported degraded grids are algorithm failures; UTF8 orchestration failures were corrected and resumed, with original logs retained. The failed v1 robustness summary contains a wrapper KeyError for clean/JPEG, not a scientific zero; v2 uses the same cached recognition and fixes status access. Do not tune from these outcomes or treat the new clean replay as the PRE02 acquisition record.

## Sections5.6 and6.1–6.5 — interpretation, objectives and limitations
Use `RQ_RO_Hypothesis_Assessments.csv` for all four verdicts. Explain why implementation evidence, a failed hypothesis and missing human/external evidence are distinct. R004 contrast is now{contrast_pass}/15; seven native adverse-sequence tests pass and generic API responses are no-store. Preserve TARC0/6 and41 unresolved as unsupported-layout evidence. Real retrieval0/10 and spoken screen-reader observation remain unavailable. Do not claim complete privacy/accessibility conformance from local probes. Discuss source-family dependence, weak comparator portability, reference-assisted identity/absence, cached acquisition, controlled calendar dates, exposed-data corrections, small recommendation cohort and missing eligible ratings. End each RQ discussion with the measured outcome, uncertainty, limits and its implication for the corresponding RO. Keep original Chapters1–4 terminology and the supervisor guide's evidence-based discussion; do not add a research question or retrofit criteria.

Numerical authority: JSON/CSV and preserved raw outputs. Figures are visual summaries. The actual system version, scope, commands, failures and outstanding human actions are in this directory and the updated shared technical report. No thesis file was edited.

## Enhanced Student Guide V12.1: exact matrix requirements

Keep all16 existing chapter headings. In5.2/Table5.2 use exactly: `Element | Planned in Chapter3 | Selected in Chapter4 | Actually executed | Status and consequence`. Describe the original185-page/Spring2024 plan, actual Chapter4 design and D1–D7 amendments distinctly; do not retrospectively rewrite Chapter4 as if it selected the later corrected configuration. In5.3.1 include all main comparisons;5.3.2 explains their denominators, intervals, trade-offs and failures.

In5.8/Table5.9 use exactly: `RQ | Primary evidence | Secondary/validity evidence | Decision rule | Verdict | Limited answer | Limitation`. Quote exact approved RQ wording from Chapter1, then disclose D1/D2/D6 substitutions separately. Allowed guide verdicts are Supported/Partially Supported/Not Supported/Inconclusive. A numerical H1 comparator pass can coexist with a partially supported broader RQ answer; H2/H3 non-support is not evidence that the implementation/evaluation objective was never attempted.

In6.2/Table6.1 use exactly: `Objective | Predefined criterion | Chapter5 evidence | Validity or uncertainty evidence | Verdict | Reasoning and boundary`. Quote RO1–RO4 exactly. Separate objective achievement (develop and evaluate) from a hypothesis requiring improvement. RO2 has an executed matched comparison, including its null effect and source-domain boundary; do not label that a positive constraint-effect result. RO3 has real controlled sandbox outcomes and count-based automated approval/routing evidence, not a timed human workload study. RO4 remains incomplete without claim lock/ratings even though coverage failure is known. Use Achieved/Partially Achieved/Not Achieved/Not Assessable with the stated boundary.

In6.5 use exactly: `Finding or limitation | Recommendation or future work | Intended response | Additional evidence required | Feasibility or dependency | Success criterion`. Tie each recommendation to a measured failure: baseline portability; OCR acquisition sensitivity; completeness-only ranking; preservation of correct state versus metadata-only updates; local model delivery; missing human/external evidence. Future work is not an additional experiment required before reporting these negative results.6.6 must not claim all RQs supported or all objectives fully achieved.
'''
    (OUT/'Document_Chat_Writing_Instructions.md').write_text(instructions,encoding='utf-8')
    (OUT/'Reproduction_Instructions.txt').write_text('Use the captured code freeze and original approved references. Never overwrite completed directories.\nCommands actually run:\npython tools/spring2026_corrected_execution.py freeze\npython tools/spring2026_corrected_execution.py pre02\npython tools/spring2026_corrected_execution.py validation\npython tools/spring2026_corrected_execution.py release\npython tools/spring2026_corrected_execution.py test\npython tools/spring2026_corrected_calendar.py (native Windows journal hard-link permission required)\npython tools/spring2026_support_replication_v2.py\npython tools/spring2026_calendar_reference_fixtures.py (native local journal permission)\npython tools/spring2026_robustness_corrective.py\npython tools/spring2026_robustness_corrective.py --clean-only\npython tools/score_spring2026_robustness_correction.py atlas\npython tools/score_spring2026_robustness_v3.py score\npython tools/summarize_spring2026_corrections.py\nEncoding-resume and registered-selection verification commands/logs are retained. Initial robustness wrappers had status/export defects: their original scripts and outputs are retained as invalid execution evidence. Actual corrected adapters are separately hash-bound under R000. Detailed stdout/stderr is preserved alongside results. Original frozen pipeline remains in selected_production_snapshot. Use new versioned destination names for any intentional reproduction; create-only writes prevent accidental replacement.\n',encoding='utf-8')
    # Preserve the current pointers/reports before replacing their current view.
    for name in ('Final_Technical_Report.html','RQ_RO_Evidence_Gap_Matrix.md','Human_Action_Checklist.md'):
        backup=OUT/('Before_Correction_'+name)
        if not backup.exists():shutil.copy2(H/name,backup)
    matrix='# Current RQ/RO outcomes after defect correction\n\nOriginal runs and the validity audit remain preserved. Corrected results are post-exposure replications.\n\n'
    matrix+='\n'.join(f'- **{r["RQ"]}/{r["RO"]}/{r["hypothesis"]}: {r["verdict"]}.** {r["interpretation"]}' for r in verdicts)
    matrix+='\n\nSee Post_Exposure_Correction_20261129/Document_Chat_Writing_Instructions.md and final_registered_metrics.json for exact conditions, counts and intervals.\n'
    (H/'RQ_RO_Evidence_Gap_Matrix.md').write_text(matrix,encoding='utf-8')
    (H/'Human_Action_Checklist.md').write_text('''# Genuine remaining human / external requirements

D1–D7 and completed HS/KQ Gold/team reviews are reused. No repeated source review or new supervisor signature is requested.

1. **R005 claim/window checker:** an eligible non-originating checker completes the existing20-output independent-checker bundle and resolves the1121 proposed units. Material: `R005_Formal_Local_v1/Independent_Checker/`; proposals remain AI-assisted and unconfirmed.
2. **R005 usefulness:** two original-method-eligible experienced raters return40 ratings each (80 total) using existing `Rater_A/` and `Rater_B/` bundles. They must not have participated in implementation, annotation, source verification or claim/window checking. Do not substitute HS/KQ Gold approval for these ratings.
3. **R004 real institutional retrieval:** an authorised operator supplies/runs the ten actual fixtures in a permitted live institutional session. Current0/10; credentials stay in the authorised local flow.
4. **R004 spoken accessibility:** an actual operator/user performs and records screen-reader spoken-output observation. Browser DOM, keyboard and contrast probes do not replace this.

Negative controls remain unavailable under the already approved D4 disposition. TARC layout failure and negative R005/model or H2/H3 results are reportable findings, not reasons to seek another approval. Source dates remain the approved controlled scenario. No missing result is inferred or fabricated.
''',encoding='utf-8')
    table='<table><tr><th>Method</th><th>TP</th><th>FP</th><th>FN</th><th>F1</th></tr>'+''.join(f'<tr><td>{m}</td><td>{v["exact_event"]["tp"]}</td><td>{v["exact_event"]["fp"]}</td><td>{v["exact_event"]["fn"]}</td><td>{v["exact_event"]["f1"]:.6f}</td></tr>' for m,v in extraction['metrics'].items())+'</table>'
    report='<!doctype html><meta charset="utf-8"><title>STAIR corrected experimental evidence</title><style>body{font:16px/1.6 system-ui;max-width:1080px;margin:36px auto;padding:20px;color:#142d43}table{border-collapse:collapse}td,th{padding:8px 16px;border:1px solid #bbc8d0}img{max-width:100%}pre{white-space:pre-wrap}</style><h1>Chapter5–6: actual defect-correction results</h1><p><strong>Post-exposure corrective replication.</strong> Original formal results, code snapshots, approvals, Gold and the18-finding validity audit are retained. No test-driven optimisation or criterion change was performed.</p>'
    report+=f'<p>PRE02: {p2["configurations"]} configurations, {p2["threshold_points"]} threshold points, {p2["feasible_configurations"]} feasible. PRE03 tau={p3["selected_tau"]}. A new R000 release binds the corrected execution.</p>'+table
    report+='<h2>Calendar and hypothesis outcomes</h2><pre>'+html.escape(json.dumps({'calendar':calendar['calendar'],'hypotheses':verdicts},indent=2))+'</pre>'
    report+=f'<h2>Integration and accessibility</h2><p>Contrast {contrast_pass}/15;7 targeted native calendar adverse tests pass;5/5 actual API error paths no-store. TARC0/6 temporal matches remains a negative supported-layout result. Institutional retrieval0/10 and actual spoken-output observation are unavailable.</p><h2>Recommendation</h2><p>Unchanged local model:16 timeouts,4 JSON/schema failures,20 facts-only fallbacks,CRC0/20. Final independent claim checks and80 eligible ratings are missing. No successful output or human approval is fabricated.</p>'
    report+='<h2>Detailed evidence and writing instructions</h2><p><a href="Post_Exposure_Correction_20261129/Document_Chat_Writing_Instructions.md">Section-mapped academic writing instructions</a> · <a href="Post_Exposure_Correction_20261129/final_execution_summary.json">Actual numerical summary</a> · <a href="Post_Exposure_Correction_20261129/final_registered_metrics.json">Registered guards and paired intervals</a> · <a href="Post_Exposure_Correction_20261129/R006/robustness_results_v2.json">Current development robustness</a></p>'
    for figure in ('5_3_extraction_comparison.png','5_3_calendar_final_state.png','5_4_clean_component_ablations.png','5_5_threshold_sensitivity.png'):
        report+=f'<img alt="{figure}" src="Post_Exposure_Correction_20261129/{figure}">'
    (H/'Final_Technical_Report.html').write_text(report,encoding='utf-8')
    pointer=H/'Formal_Completion_20261129/Document_Chat_Handover.md';backup=OUT/'Before_Correction_Document_Chat_Handover.md'
    if not backup.exists():shutil.copy2(pointer,backup)
    pointer.write_text('# Current corrected evidence for Document Chat\n\nRead [section-mapped writing instructions](../Post_Exposure_Correction_20261129/Document_Chat_Writing_Instructions.md) and [actual results](../Post_Exposure_Correction_20261129/final_execution_summary.json). Original results and audit are preserved; corrected results are post-exposure replications.\n',encoding='utf-8')
    statuses=[]
    for id,status,work,release in [
        ('PRE-01','APPROVALS/GOLD REUSED','217/307/716 verified references;11 exclusions;D1-D7 unchanged.','No repeated Gold review; test exposure disclosed.'),
        ('PRE-02','CORRECTED GRID COMPLETE',f'{p2["configurations"]}/{p2["threshold_points"]}; feasible {p2["feasible_configurations"]}; full eligibility path.','Post-exposure; exact reuse proof and development persistent parity retained.'),
        ('PRE-03','CORRECTED THRESHOLD SELECTED',f'tau={p3["selected_tau"]}; accepted {vpoint["accepted"]}; incorrect {vpoint["incorrect"]}.','Registered coverage/positive/zero-hard conditions unchanged.'),
        ('R000','CORRECTED RELEASE EXECUTED','Corrected code, configuration, threshold, source Gold and oracle bound.','New version; original release remains historical.'),
        ('R001','CORRECTED COUNTS + CIs',f'P1 F1={p["f1"]:.4f}; B1/B2 unchanged outputs reused.',verdicts[0]['verdict']),
        ('R002','CONTEXT/COVERAGE CORRECTED',f'CVR {cv}; event groups {emitted["P1"]}/716;20-schedule FFPR.',verdicts[1]['verdict']),
        ('R003','PERSISTENT REPLAY COMPLETE',f'Primary HFSL P1={calendar["calendar"]["P1"]["HFSL"]:.4f}; B4={calendar["calendar"]["B4"]["HFSL"]:.4f}.',verdicts[2]['verdict']),
        ('R004','LOCAL DEFECTS FIXED / EXTERNAL GAPS',f'Contrast {contrast_pass}/15;7 safety tests;5 no-store routes.','TARC negative;real fixtures0/10;spoken observation missing.'),
        ('R005','VALID NEGATIVE REUSED','16 timeouts;4 JSON/schema failures;20 fallbacks;CRC0/20.','Independent claim checking and80 eligible ratings missing.'),
        ('R006','CLEAN CONDITIONAL ABLATIONS + ROBUSTNESS','Same constructor/body confidence;fixed20-page development degradation.','Common acquisition geometry retained;development robustness is supplementary.')]:
        statuses.append({'id':id,'status':status,'work':work,'release':release})
    save(OUT/'correction_stage_status.json',statuses)
    save(OUT/'system_version.json',{'base_git_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'dirty_worktree_disclosed':True,'code_freeze':ref(OUT/'corrected_code_freeze.json'),'R000':ref(OUT/'R000/release.json'),
        'scope':'POST_EXPOSURE_DEFECT_CORRECTION','thesis_files_edited':False,'analysis_script':ref(Path(__file__).resolve())})
    print(json.dumps({'PRE02':summary['PRE02'],'PRE03':summary['PRE03'],'verdicts':verdicts}),flush=True)
if __name__=='__main__':main()
