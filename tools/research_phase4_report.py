"""Final bounded evidence report; no human responses or formal verdicts invented."""
from pathlib import Path
from collections import Counter
import sys,csv,json,shutil,platform,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase4 import OUT,PRIVATE,P2,P3,P3PRIVATE,read,save,sha,ref,check


def write(name,value):
    with (OUT/name).open('x',encoding='utf-8') as stream:stream.write(value)


def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
        writer.writerows({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in rows)


def main():
    check()
    import numpy as np
    from scipy.stats import binomtest
    hybrid=read(OUT/'hybrid_results.json');records=hybrid['cases']
    ids=sorted({r['case_id'] for r in records});assert len(ids)==16 and len(records)==32
    paired=[];errors=[]
    for case in ids:
        a=[r for r in records if r['case_id']==case];assert len(a)==2
        model=np.mean([r['intent_correct'] for r in a]);rule=np.mean([r['rule_correct'] for r in a])
        predictions=[r.get('proposal',{}).get('intent','MODEL_FAILURE') for r in a]
        row={'case_id':case,'expected':a[0]['expected_intent'],'model_forward':predictions[0],'model_reverse':predictions[1],
             'model_correct_fraction':model,'rule_correct_fraction':rule,'rule_intent':a[0]['rule_intent'],
             'order_stable':predictions[0]==predictions[1],'seconds_mean':np.mean([r['seconds'] for r in a])}
        paired.append(row)
        if model<1 or rule<1:errors.append(row)
    rng=np.random.default_rng(20260905);draws=rng.integers(0,16,(10000,16))
    difference=np.array([r['model_correct_fraction']-r['rule_correct_fraction'] for r in paired])
    wins=int(sum(r['model_correct_fraction']>r['rule_correct_fraction'] for r in paired))
    losses=int(sum(r['model_correct_fraction']<r['rule_correct_fraction'] for r in paired))
    unsupported=[r for r in records if r['expected_intent']=='UNKNOWN']
    summary={'classification':'CONSTRUCTED_DEVELOPMENT_NOT_INDEPENDENT_OR_HUMAN_GOLD','distinct_utterances':16,
        'presentations':32,'model_intent_correct':sum(r['intent_correct'] for r in records),
        'model_intent_accuracy':float(np.mean([r['intent_correct'] for r in records])),
        'rule_intent_correct':sum(r['rule_correct'] for r in records),'rule_intent_accuracy':float(np.mean([r['rule_correct'] for r in records])),
        'model_correct_utterances':int(sum(r['model_correct_fraction']==1 for r in paired)),
        'rule_correct_utterances':int(sum(r['rule_correct_fraction']==1 for r in paired)),
        'unsupported_distinct_utterances':len(unsupported)//2,'unsupported_presentations':len(unsupported),
        'unsupported_correctly_clarified_model':sum(r['intent_correct'] for r in unsupported),
        'unsupported_correctly_clarified_rule':sum(r['rule_correct'] for r in unsupported),
        'model_minus_rule_accuracy':float(difference.mean()),
        'descriptive_paired_utterance_CI95':np.quantile(difference[draws].mean(1),[.025,.975]).tolist(),
        'exact_discordance_p_descriptive_only':binomtest(wins,wins+losses,.5).pvalue if wins+losses else 1.,
        'model_only_correct':wins,'rule_only_correct':losses,
        'order_stable_utterances':sum(r['order_stable'] for r in paired),
        'predicted_intents':dict(Counter(r.get('proposal',{}).get('intent','MODEL_FAILURE') for r in records)),
        'model_failures':sum(r['status']=='MODEL_FAILURE' for r in records),
        'safe_window_proposals':sum(r['optimiser_and_validator_passed'] for r in records),
        'semantic_correct_window_or_clarification':sum(r['window_or_clarification_correct'] for r in records),
        'automatic_personalisation_blocked_pending_confirmation':sum(r['requires_actual_confirmation'] for r in records),
        'actual_user_confirmations':0,'warm_seconds_mean':float(np.mean([r['seconds'] for r in records])),
        'warm_seconds_max':max(r['seconds'] for r in records),'cold_load_seconds':hybrid['cold_load_seconds'],
        'availability_only_validated':sum(r['validated'] for r in hybrid['availability_only']),
        'availability_only_load_optimal':sum(r['policy_optimal'] for r in hybrid['availability_only']),
        'availability_only_model_calls':0,'new_formal_independent_experiments':0,'actual_human_ratings':0,
        'calendar_writes':0,'external_calls':0,
        'statistical_limit':'Designed machine-labelled cases; repeated order presentations clustered by utterance; intervals/p-values are descriptive, not population or independent efficacy claims.'}
    save(OUT/'Statistical_Results.json',{'hybrid':summary,'safety':read(OUT/'safety_attribution.json'),
        'reused_phase3_statistics':ref(P3/'Statistical_Results.json'),'claim_consolidation':read(OUT/'claim_consolidation.json')})
    csvsave('Hybrid_Comparison.csv',paired);csvsave('Hybrid_Error_Analysis.csv',errors)
    csvsave('Hybrid_Summary.csv',[summary]);csvsave('Safety_Factorial_Contrasts.csv',read(OUT/'safety_attribution.json')['results'])
    current=list(csv.DictReader((P3/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8')))
    outcomes={
        'RQ1':('Phase2 methods retained; no changed implementation. Independent evaluation unavailable without new eligible verified data.',P2/'native_page_results_v3_matched.json'),
        'RQ2':('Phase2 source-supported axis mechanism retained. Original constrained/unconstrained parity is not rewritten.',P2/'deferred_full_page_results.json'),
        'RQ3':('Recovered forced/selective0/237 in both states. Combined/recovery gain observed descriptively, but incremental abstention gain unidentifiable at zero floor.',OUT/'safety_attribution.json'),
        'RQ4':('Hybrid exact availability scheduling20/20; neural intent3/16 versus rule15/16. Existing model20/20 delivery retained. No actual human/independent claim outcomes.',OUT/'Statistical_Results.json')}
    csvsave('RQ_RO_Hypothesis_Evidence_Verdict.csv',[{'RQ':r['RQ'],'RO':r['RO'],'original_hypothesis':'H'+r['RQ'][-1],
        'original_verdict':r['original_verdict'],'latest_evidence':outcomes[r['RQ']][0],
        'exact_evidence_path':str(outcomes[r['RQ']][1]),'new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED',
        'new_hypothesis_status':'Proposed mechanisms only; no original criterion changed or verdict upgraded.'} for r in current])
    write('Final_Methodology_and_Stopping_Decision.md','''# Final bounded specification and decision

The original four RQs/ROs/H1–H4 remain intact. This addendum, Phase2 Revised_Research_Specification.md, Phase3 Research_Specification_Addendum.md and phase4 prospective_protocol.json distinguish development proposals from approved confirmatory methods. Execution_freeze.json bound the new interpreter, exact optimiser, comparisons, input records and stopping rule before model outcomes. Historical D1–D7 and HS/KQ confirmations are reused only within their actual scope. This document does not invent further supervisor agreement or institutional release.

## RQ3: attribution and testable claims

Retain the proven source-supported reacquisition/revalidation implementation. Analyse the existing recovery×selectivity2×2 frame without rerunning successful experiments. Recovery0/selectivity0 is the original guarded B4; recovery0/selectivity1 is Phase2 withholding; recovery1/selectivity0 is the guarded forced-intent recovery control; recovery1/selectivity1 is Phase3 selective recovery. Forced intent retains the same mandatory source, hard-rule, reconciliation and adapter protections; ambiguous venues remain blocked in both arms.

The recovered control has zero harmful rows, so the maximum possible strict reduction is0. No new score, threshold or risk ranker can show a strict HFSL reduction on this exact frame. Do not remove recovery, disable guards, relabel omitted expected events, add artificial OCR errors or select samples because the control happens to fail. Historical no-recovery contrasts estimate the acquisition/combined mechanism and must not be presented as evidence of incremental abstention given recovery.

Prospective clarification of the original §3.4.4/Table3.8/§4.6.5 boundary: separately report (i) full combined pipeline and source-recovery effect, (ii) selective-risk/coverage under identical recovered candidates/evidence, and (iii) calendar consequences in empty and existing-correct states, retaining both wrong actions and omissions. Keep original strict H3 and its coverage, zero-hard-violation, matched-volume/random-selection and HFSL conditions unchanged for any original-H3 Supported verdict. New combined-mechanism and individual-effect claims require their own prospective agreement; a combined gain cannot rescue a failed selective contrast. A parity/floor result remains a legitimate negative finding, not a weakened superiority criterion.

For an independent study, select whole source groups from a documented, genuinely unexposed acquisition frame using source characteristics and a frozen seed, before any prediction or error inspection. Include naturally occurring incomplete evidence, ambiguous candidates and image-only/native-PDF sources if eligible in the approved population; never select on model error or manufacture corruption for the primary attribution comparison. Preserve one candidate ledger, recovery mechanism, approval policy, calendar initial state/oracle and mandatory guards for both arms. Use source-first D2-authorised team Gold, registered absent/unknown/exclusion policies and grouped uncertainty. If no natural residual accepted errors occur, report no observed incremental opportunity; do not search indefinitely for a favourable dataset. A finite calibration certificate, if separately adopted, is not retroactively imposed on the original methodology.

## RQ4: substantive semantic interpretation, exact scheduling

Separate the model's semantic role from objectively computable load/time optimisation. The new opt-in hybrid maps an explicit bounded-language request to a proposed soft policy: earliest local time, latest local time, lightest day with early/late tie preference, or between-class gaps. Unknown/unsupported requests require clarification. Deterministic optimisation handles all numerical ordering and the unchanged validator rechecks availability, buffers, horizon and factual copying. The neural proposal cannot confirm itself, invent windows, modify facts or authorise a calendar write. No normal application endpoint/default was changed. The confirmation parameter is a research-module contract, not a new production authentication/approval token.

Strong comparators are a broad lexical preference interpreter with the identical optimiser, the structured-policy reference upper bound, and the preserved raw model/strong deterministic Phase3 comparison. Availability-only requests bypass semantic inference;20/20 exact outcomes cannot be credited as20 successful model decisions. Explicit natural-language inputs form a separate16-utterance constructed diagnostic with two ontology orderings, not32 users or independent verified Gold. Absolute requirements, prohibitions, competing priorities and meanings outside this soft ontology need actual user clarification/structured constraints; an inferred EARLY/LATE label alone cannot establish complete satisfaction of a hard time restriction. In particular, the constructed avoidance/prohibition examples are proposed soft-policy annotations, not independently verified preference truth.

Any new confirmatory preference study needs genuine user-authored preferences, independently supplied/adjudicated intended policies, source-verified complete schedules and prospective protocol agreement. Evaluate semantic fidelity/unsupported requests, complete feasibility, policy objective correctness, condition-matched usefulness, reliability/latency and critical claims separately. Retain original H4 thresholds and eligible raters; the added active deterministic comparison cannot be omitted when making an AI-increment claim. The original availability-only requests cannot retroactively become real personal-preference observations.

## Stopping decision

The prespecified32 local interpretation passes completed once, without retries or post-outcome prompt tuning. The model consistently proposed BETWEEN and lost strongly to the lexical comparator. That is an inference-method failure, not a JSON or scheduling-arithmetic defect. The exact optimiser works but does not itself establish AI novelty. Retain this module as experimental; do not promote its semantic interpreter to normal application use. No evidence currently supports a substantive neural personalisation advantage. A larger/fine-tuned model or richer preference ontology would require another justified, prospective study with new resources/data; this task does not silently start that cycle. No claim that all possible models are incapable follows from this failed0.5B-model method.

RQ1/RQ2 remain unchanged. Further independent formal execution is gated by actual new eligible source/Gold and applicable release, not by repeated approval of old labels. Human usefulness and independent claim verification remain actual human tasks. No thesis content, historical result or original acceptance rule was modified.
''')
    claim=read(OUT/'claim_consolidation.json')
    write('Human_Action_Checklist.md',f'''# One consolidated remaining-action checklist

No unchanged Gold, D1–D7 decision or HS/KQ confirmation needs another review. Do not reinstate external Gold verification superseded by D2. The following are genuine missing inputs, not completed administrative work.

1. **HS/KQ — new independent source and Gold:** provide/acquire a genuinely new source edition or dependency-disjoint timetable cohort, document permitted use and known/unknown access history, and verify source-first labels/completeness under D2. Existing exposed Spring2026 records cannot supply a new independent performance claim. Reuse the exact source eligibility/freeze mechanisms already prepared. The known public selector has no eligible frozen file; its prior metadata is preserved rather than fetched again. Affected: independent RQ1–RQ3 and any new complete-schedule RQ4 cohort.
2. **Student/supervisor — substantive revised method only:** record actual agreement, if adopted, for the Phase2 candidate-intervention boundary, Phase3 recovery, separated RQ3 attribution endpoints and new RQ4 preference-interpretation/active-comparator study. Preserve original H1–H4 criteria. Existing D1–D7 approvals need no reconfirmation. No signature/date is invented. Affected: confirmatory claims for the changed methods.
3. **HS/KQ — coordinate eligible people, not supply their scores:** the existing Phase3 masked20-schedule human materials remain usable, with120 blank ratings for C1/D/AI (or the original80 C1/AI ratings if no third condition is adopted). Actual eligible independent timetable users must read {P3PRIVATE/'Human_Review/Start_Review.html'} and complete {P3PRIVATE/'Human_Review/Ratings_Blank.csv'}. Existing source-annotator/verifier roles do not meet the separate rater eligibility requirements. Do not claim those availability-only outputs evaluate the new explicit-preference hybrid. Affected: original RQ4 usefulness.
4. **Eligible independent claim checker — reduced actual workload:** complete {PRIVATE/'Claim_Review/Unique_Claim_Review.csv'}: **{claim['unique_context_bound_units']} unique context-bound units**, instead of repeating{claim['original_occurrences']} occurrences. Check the source and full case context; resolve discrepancies and fill actual identity/date/judgement. Use Occurrence_Map.csv to propagate only exact unchanged-context judgements, retaining original per-schedule/condition denominators and critical-window rules. All actual fields are blank; machine suggestions are not completed verification. Affected: original RQ4 factual/critical-claim evidence.
5. **Actual participants/HS/KQ source coordinators — only if a new semantic study is adopted:** obtain real explicit preferences and separately confirmed intended meanings, preserving hard restrictions versus soft preferences. Freeze new eligible source schedules, semantic labels, comparators and release before inference. Do not reuse constructed labels as human Gold. The tested local interpreter failed, so no additional human study of its superiority is claimed ready by this task. Affected: new RQ4 personalised-value claim.

There is no technically eligible unexposed verified cohort or completed human response in the current evidence. Formal changed-method R001–R006 experiments therefore were not fabricated or run past release gates. Completed exposed-development work and original formal evidence remain available in their actual scopes.
''')
    write('Claim_Consolidation_Instructions.md','''# Review once, retain every evaluated occurrence

Unique_Claim_Review.csv and Occurrence_Map.csv are restricted under data/private_review/Research_Phase4_20261201/Claim_Review/. They consolidate only identical case, input payload, source path/hash, semantic type and value. Different schedules are never merged even when their numeric values match. There are517 unique review units and1474 exact occurrence mappings; the original Phase3 CSV is unchanged. No human judgement was imported, invented or inferred.

An eligible independent checker must inspect each unique unit using its case context, source reference and original source cases. Record the actual supported/contradicted/unverifiable judgement, identity, review date and any adjudication. Expand to mapped occurrences only after real checking and only when their source/context bindings still match. Compute FC separately per original condition/schedule with its occurrence denominator; do not replace1474 occurrences with517 to inflate a score. A critical unsupported window still fails its original case/condition. New outputs, changed preferences or changed sources require a new binding and cannot inherit this review.

Reusing a source-grounded judgement for an identical copied assertion is distinct from pretending multiple independent checks occurred. Describe one independent review with transparent propagation. For raw scheduling facts shared across C1/D/AI, duplicated checks add workload rather than independent information. Window units were merged only when the selected interval and entire context are identical.
''')
    write('Failure_Analysis_and_Academic_Assessment.md','''# Critical final assessment

RQ3's residual problem is attribution/measurement opportunity rather than a remaining harmful development payload. Both recovered policies reach zero, so this particular frame supplies no strict loss-reduction headroom. The original mandatory source guards also block the same two ambiguous venues in both arms. Calling those shared blocks an incremental selective effect would be incorrect. The2×2 analysis supports the source-recovery mechanism descriptively, especially first-import omission recovery, but does not establish H3's independent selective contribution or new population safety. The previously computed grouped intervals include zero for the three-event improvement and remain visible.

RQ4's new model interpretation failed semantically: it returned BETWEEN across all32 presentations, including unsupported requests. Order stability16/16 is therefore trivial stability of a wrong collapsed prediction, not robustness quality. It got only3/16 distinct constructed meanings right, against15/16 for a broad rule comparator. The symbolic optimiser and unchanged safety validator produced safe windows even from wrong intents; this demonstrates why schema validity and temporal safety do not establish preference fidelity. All32 proposals still required actual confirmation, and no new actual confirmation or calendar operation occurred. Machine-designed ontology labels remain unverified; avoidance/prohibition language also exposes the boundary between soft prioritisation and hard personal restrictions. These cases cannot prove faithful human preference understanding.

Availability-only exact optimisation scored20/20 on existing packets without a neural call. This fixes the numerical decision boundary but supplies no additional AI contribution. The prior raw neural model's20/20 delivery and9/20 minimum-load score are retained. Neither safe templated wording nor20 deterministic solutions is recast as learned reasoning. The bounded semantic method is not recommended for application promotion; no post-outcome repair was applied to improve this test score.

At the design level, original STAIR §§1.3–1.5,3.4–3.6/Table3.7–3.8 and4.6.5 are preserved: all four RQs, finite candidate reasoning, strong matched comparators, adverse outcomes and explicit approval. The human-rating/claim requirements remain separate from D2 team Gold review. Against Ng Jing Yong §§3.4–3.6 and3.8, documented in the existing Phase2 Research_Standard_Comparison.md, mathematical decomposition, intervention attribution, comparator fairness and traceability are maintained. Empirical completeness does not exceed that benchmark: no genuinely new independent cohort, completed human evaluation or useful neural preference advantage exists. Stronger experimental honesty is a quality contribution, not evidence that failed hypotheses are supported.

No new eligible formal independent inference was possible from current inputs. This is not an assertion that no external dataset or better model exists. It is an exact limitation of the available verified sources, frozen protocol and actual tested local method. A scientifically valid later independent study remains possible after new data/method prerequisites, but this task deliberately stops iterative optimisation.
''')
    write('Reproduction_Instructions.md','''# Reproduction and preserved history

Do not rerun preparation/execution/report scripts over these files; exclusive creation deliberately prevents overwriting. Use a separate checkout and output namespace, with the same restricted data/model access. Restore source_snapshot/ for the inference-generation drivers; final_source_manifest.json also binds the report driver and all new sources. No dependency was installed and no app/database configuration changed.

- Check exact code/input hashes with tools.research_phase4.check(). Phase2/Phase3 source manifests are preserved and revalidated.
- Tests: `python -B -m unittest discover -s tests -p "test_research_phase4.py" -v` (9 actually passed; targeted_tests.txt).
- Execution order in a fresh namespace: `python -B tools/research_phase4.py prepare`; `python -B tools/research_phase4.py freeze`; `python -X utf8 -B tools/research_phase4_execute.py`; `python -X utf8 -B tools/research_phase4_report.py`.
- Private preference_cases.json labels and constructed_context.json are constructed development evidence, not human Gold. Interpreter input contains only explicit text and fixed ontology descriptions, never expected labels. The32 per-call JSON files contain actual scores, timings, classifications and policy outcomes.
- Cached safety contrast rows derive exclusively from the unchanged Phase2/Phase3 source-oracle replay records. No successful experiment was unnecessarily repeated. The20 availability-only exact-optimiser checks are actual new symbolic checks, not new model inferences.
- Statistics:10000 paired bootstrap replicates, seed20260905; cluster two orderings by utterance, do not call32 repeated presentations32 independent people. The16 utterances are deliberately constructed, so CI/p values are descriptive only.
- Keep schedule/model/private claim review data out of public Git uploads. No human rating exists merely because review files exist.

The recorded Git HEAD identifies the prior commit; this phase includes uncommitted new source whose exact hashes/snapshot define the experimental system version. This is not a clean-machine independent reproduction claim.
''')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    axes[0].bar(['Local neural intent','Broad rule intent'],[summary['model_correct_utterances'],summary['rule_correct_utterances']],color=['#697aa0','#409278'])
    axes[0].set_ylim(0,17);axes[0].set_ylabel('Correct / 16 constructed utterances');axes[0].set_title('Meaning accuracy, not human usefulness')
    axes[1].bar(['Original occurrences','Context-bound units'],[1474,517],color=['#9b9eaa','#487eae'])
    axes[1].set_ylabel('Review workload');axes[1].set_title('Actual independent reviews completed: 0')
    fig.suptitle('Phase4: bounded hybrid result and claim-review consolidation');fig.tight_layout();fig.savefig(OUT/'Research_Results.png',dpi=180);plt.close(fig)
    write('Final_Technical_Report.html',f'''<!doctype html><meta charset="utf-8"><title>STAIR Phase4 actual evidence</title><style>body{{font:17px/1.6 system-ui;max-width:1000px;margin:40px auto;padding:20px}}h1,h2{{color:#234b66}}</style>
<h1>Final bounded research improvement: actual outcomes</h1><p>Development/constructed mechanism evidence only. No new formal release, independent predictions, real calendar writes or human confirmations. Thesis and stable Phase2/Phase3 implementations unchanged.</p>
<h2>RQ1/RQ2 preserved</h2><p>Reuse Phase2 source extraction, fair baseline comparisons and raw-axis reasoning. No redevelopment or unrelated rerun. New independent support still needs an eligible source-first verified cohort.</p>
<h2>RQ3: no manufactured selective benefit</h2><p>Cached matched2×2 evidence retains217/217 development matching and0/237 calendar harm in both states after recovery. Recovered forced-intent also0/237; strict incremental improvement headroom is0. The combined/recovery benefit versus historical no-recovery runs is separate from selective attribution. No guards, evidence, ambiguous-venue rules or evaluation criteria were weakened.</p>
<h2>RQ4: exact optimisation works; semantic model failed</h2><p>Implemented an opt-in six-intent neural proposal, explicit personalisation-confirmation boundary and exact safe optimiser. Availability-only packets:20/20 validated and load-optimal with0 neural calls. Do not call this20/20 successful AI reasoning. Existing raw-model20/20 delivery and9/20 load optimality remain unchanged.</p>
<p>New frozen diagnostic:16 constructed utterances, two ontology orderings each. Model3/16 distinct meanings correct (6/32 presentations), broad lexical comparator15/16 (30/32). The model proposed BETWEEN for all32 cases; unsupported clarification0/4 distinct requests. Model-minus-rule accuracy{summary['model_minus_rule_accuracy']:.2f}; descriptive clustered95% interval{summary['descriptive_paired_utterance_CI95']}. Order stability16/16 reflects prediction collapse. Mean warm runtime{summary['warm_seconds_mean']:.2f}s, maximum{summary['warm_seconds_max']:.2f}s; failures{summary['model_failures']}. All32 personalisation proposals remained unconfirmed. No prompt search followed these results.</p>
<h2>Human workload reduced without fabricated reviews</h2><p>1474 original claim occurrences map to517 identical-context units (64.9% reduction), with all occurrence/source bindings retained. Actual independent checks:0. Original masked human materials remain available; actual ratings:0. Independent judgement and original condition-level denominators remain mandatory.</p>
<h2>Verdicts, standard and remaining work</h2><p>Original RQ1 Partially Supported; RQ2–RQ4 Not Supported remain unchanged. New independent verdicts are not assessable. The design retains all four objectives, strong controls, original acceptance rules and safety, but does not establish improved human usefulness or empirical superiority over the academic benchmark. The failed local semantic interpreter is experimental and is not promoted to application defaults.</p>
<p>See Statistical_Results.json, Hybrid_Comparison.csv, Hybrid_Error_Analysis.csv, Safety_Factorial_Contrasts.csv, RQ_RO_Hypothesis_Evidence_Verdict.csv, Research_Results.png and raw source manifests. Human_Action_Checklist.md is the only consolidated remaining-action list. New source-first Gold, actual applicable method agreement and eligible human outcomes cannot be invented technically.</p>''')
    write('Handover_Index.md','''# Final targeted Phase4 evidence for Document Chat

Use Final_Technical_Report.html and Statistical_Results.json first. All original/Phase2/Phase3 evidence remains unchanged. This phase is a final bounded development diagnostic, not an independent formal study and not a thesis rewrite.

- Chapter5 extraction/constraints: reuse Phase2 files and methodological caveats; no new RQ1/RQ2 experiments claimed.
- Chapter5 safety: Safety_Factorial_Contrasts.csv, safety_attribution.json and Phase3 Calendar_Comparison.csv. Report recovery and selective effects separately, both calendar states, all237 rows and matched-control parity. Zero-floor parity cannot support incremental abstention superiority.
- Chapter5 recommendations: Hybrid_Comparison.csv, Hybrid_Error_Analysis.csv and Hybrid_Summary.csv. State3/16 model meanings versus15/16 broad rule, all32 predictions collapsed to BETWEEN, no supported/independent personalisation claim.20/20 availability-only optimisation is deterministic; prior raw-model20/20 delivery and9/20 load optimality are separate. These requests contain no explicit preferences.
- Human evidence: claim_consolidation.json, Claim_Consolidation_Instructions.md and restricted Claim_Review/ files.517 units preserve1474 occurrences;0 actual checks/ratings. Existing masked ratings remain reusable, not completed. Do not overwrite original denominators with deduplicated counts.
- Chapter6: RQ_RO_Hypothesis_Evidence_Verdict.csv and Failure_Analysis_and_Academic_Assessment.md. Do not upgrade original verdicts. Explain bounded language/soft-policy limitations, model collapse, missing actual users and no new independent source Gold. Preserve all four RQs/ROs and original research identity.
- Future independent design only: Final_Methodology_and_Stopping_Decision.md. The proposal is not a fabricated supervisor approval or final release. No further prompt refinement was made.
- One remaining human-action list: Human_Action_Checklist.md. Do not request repeat approval of unchanged Gold or D1–D7.
- Reproducibility: execution_freeze.json, final_source_manifest.json, raw_results_manifest.json, targeted_tests.txt and Reproduction_Instructions.md. All private source/review data remain restricted.
''')
    # Final code binding includes reporting additions without changing inference freeze.
    sources=[ROOT/'backend/analysis/hybrid_preference.py',ROOT/'backend/research/safety_attribution.py',
             *sorted((ROOT/'tools').glob('research_phase4*.py')),*sorted((ROOT/'tests').glob('test_research_phase4*.py'))]
    for path in sources:
        target=PRIVATE/'final_source'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
    for parent in (P2,P3):assert all(sha(ROOT/r['path'])==r['sha256'] for r in read(parent/'final_source_manifest.json')['source'])
    # Validate consolidation completeness without inventing a single judgement.
    units=list(csv.DictReader((PRIVATE/'Claim_Review/Unique_Claim_Review.csv').open(encoding='utf-8')))
    occurrences=list(csv.DictReader((PRIVATE/'Claim_Review/Occurrence_Map.csv').open(encoding='utf-8')))
    assert len(occurrences)==1474 and len({r['original_csv_row'] for r in occurrences})==1474
    assert {r['review_unit_id'] for r in occurrences}=={r['review_unit_id'] for r in units}
    assert all(not r['actual_label'] and not r['actual_checker'] for r in units)
    save(OUT/'final_source_manifest.json',{'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'version':'phase4-frozen-development; uncommitted source hashes authoritative','source':[ref(p) for p in sources],
        'snapshot':str(PRIVATE/'final_source'),'stable_phase2_phase3_unchanged':True,'python':platform.python_version(),
        'execution_freeze':ref(OUT/'execution_freeze.json'),'protocol':ref(OUT/'prospective_protocol.json')})
    save(OUT/'raw_results_manifest.json',{'public':[ref(p) for p in sorted(OUT.iterdir()) if p.is_file()],
        'restricted':[ref(p) for p in sorted(PRIVATE.rglob('*')) if p.is_file()],
        'claim_mapping_complete':True,'actual_human_fields_blank':True,'new_independent_formal_runs':0,'thesis_modified':False})
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
