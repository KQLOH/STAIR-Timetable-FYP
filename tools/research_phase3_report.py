"""Summarise actual phase3 records; never replace historical formal verdicts."""
from pathlib import Path
import csv,html,json,sys,platform,shutil,subprocess
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase3 import OUT,PRIVATE,P2,read,save,ref,sha,check


def write(name,text):
    with (OUT/name).open('x',encoding='utf-8') as stream:stream.write(text)


def csvsave(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
        writer.writerows({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in rows)


def main():
    check()
    import numpy as np
    from scipy.stats import beta,binomtest
    from importlib.metadata import version
    rows=read(OUT/'recovery_results_v2.json')['pages'];pages=[r['page'] for r in rows]
    rng=np.random.default_rng(20260905);draws=rng.integers(0,20,(10000,20))
    phase2=read(P2/'crosscheck_results.json')['calendar']
    calendar=[];contrasts=[]
    for state in ('empty','existing_correct'):
        baseline=[read(ROOT/f'data/private_review/Advanced_Research_20261130/calendar/{p}_{state}_B4_full.json') for p in pages]
        withhold=[next(r for r in phase2 if r['page']==p and r['state']==state) for p in pages]
        variants={'original_B4':baseline,'phase2_withhold':withhold}
        for policy in ('selective','forced_intent'):
            variants['recovered_'+policy]=[next(c for c in r['calendar'] if c['state']==state and c['policy']==policy) for r in rows]
        arrays={}
        for method,records in variants.items():
            assert all({r['row_id'] for r in a['rows']}=={r['row_id'] for r in b['rows']} for a,b in zip(baseline,records))
            arr=np.array([[sum(r['harmful'] for r in a['rows']),len(a['rows'])] for a in records]);arrays[method]=arr
            summed=arr.sum(0);sampled=arr[draws].sum(1);interval=np.quantile(sampled[:,0]/sampled[:,1],[.025,.975])
            operations=Counter()
            for record in records:operations.update(record.get('operations',{}))
            calendar.append({'state':state,'method':method,'harmful':int(summed[0]),'oracle_rows':int(summed[1]),
                             'HFSL':float(summed[0]/summed[1]),'descriptive_cluster_CI95':interval.tolist(),
                             'operations':dict(operations),'scope':'20 exposed paired source groups; conditional, not population certification'})
        for control in ('original_B4','phase2_withhold','recovered_forced_intent'):
            a=arrays['recovered_selective'];b=arrays[control];aa=a[draws].sum(1);bb=b[draws].sum(1)
            diff=aa[:,0]/aa[:,1]-bb[:,0]/bb[:,1]
            contrasts.append({'state':state,'contrast':'recovered_selective minus '+control,
                'HFSL_difference':float(a.sum(0)[0]/a.sum(0)[1]-b.sum(0)[0]/b.sum(0)[1]),
                'paired_group_CI95':np.quantile(diff,[.025,.975]).tolist(),
                'interpretation':'No isolated selective-policy benefit when matched forced-intent also reaches zero.'})
    model=read(OUT/'recommendation_cohort_results.json');schedules=model['schedules']
    optimal=np.array([int(r['policy_optimal']) for r in schedules]);times=np.array([r['warm_seconds'] for r in schedules])
    diff=optimal-1
    model_summary={'schedules':20,'validated':sum(r['validated'] for r in schedules),'model_policy_optimal':int(optimal.sum()),
        'deterministic_policy_optimal':20,'same_single_choice_as_deterministic':sum(r['same_as_deterministic'] for r in schedules),
        'model_minus_deterministic_optimality':float(diff.mean()),
        'paired_schedule_bootstrap_CI95':np.quantile(diff[draws].mean(1),[.025,.975]).tolist(),
        'exact_paired_discordance_p_two_sided':binomtest(0,int((1-optimal).sum()),.5).pvalue,
        'warm_seconds_mean':float(times.mean()),'warm_seconds_median':float(np.median(times)),
        'warm_seconds_max':float(times.max()),'cold_load_seconds':model['cold_load_seconds'],
        'external_calls':sum(r['external_calls'] for r in schedules),'no_window_cases':0,
        'actual_human_ratings':0,'required_human_ratings':120,'actual_independent_claim_reviews':0,
        'machine_proposed_claim_units':model['prepared_claim_units'],
        'scope':'Existing exposed 20-schedule cohort; model-optimality versus strong exact comparator, not human usefulness or independent H4 support.'}
    totals={k:sum(r[k] for r in rows) for k in ('attempted','recovered','eligible','tp','fp','fn')}
    refusals=Counter()
    for p in pages:
        record=read(PRIVATE/'recovery_v2'/f'{p}.json')
        refusals.update(reason for h in record['recovery']['history'] for reason in h['refusal_reasons'])
    summary={'classification':'EXPOSED_DEVELOPMENT_AND_POST_EXPOSURE_INTEGRATION','new_independent_inference':False,
        'recovery':totals,'recovery_refusals':dict(refusals),'calendar':calendar,'calendar_contrasts':contrasts,
        'model':model_summary,'bootstrap':{'replicates':10000,'seed':20260905,'unit':'paired source group or schedule; states not pooled'},
        'zero_event_risk_note':'A zero-error bootstrap interval is degenerate and is not a finite-sample or independent generalisation guarantee.',
        'original_verdicts':'RQ1 Partially Supported; RQ2/RQ3/RQ4 Not Supported, unchanged.',
        'formal_execution':'NOT_EXECUTED: no genuinely unexposed source-first verified cohort and prospective method release available.'}
    save(OUT/'Statistical_Results.json',summary);csvsave('Calendar_Comparison.csv',calendar);csvsave('Paired_Comparisons.csv',contrasts)
    csvsave('Model_Comparison.csv',[model_summary]);csvsave('Model_Per_Schedule.csv',schedules)
    previous=list(csv.DictReader((P2/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8')))
    values={
        'RQ1':('Preserved Phase2 methods; no affected implementation or new R001 rerun.',str(P2/'native_page_results_v3_matched.json')),
        'RQ2':('Preserved raw-axis intervention and original P1/B3 tie; no R002 rerun.',str(P2/'deferred_full_page_results.json')),
        'RQ3':('3 source-supported recoveries; 217TP/0FP/0FN; 215 eligible writes; 0/237 HFSL in each state, but matched forced-intent also0.',str(OUT/'recovery_results_v2.json')),
        'RQ4':('20/20 valid actual model delivery; model optimal9/20 versus deterministic20/20; actual usefulness ratings0/120.',str(OUT/'recommendation_cohort_results.json'))}
    csvsave('RQ_RO_Hypothesis_Evidence_Verdict.csv',[{'RQ':r['RQ'],'RO':r['RO'],'original_verdict':r['original_verdict'],
        'phase3_evidence':values[r['RQ']][0],'exact_evidence_path':values[r['RQ']][1],
        'new_independent_verdict':'NOT_ASSESSABLE_NOT_RELEASED','original_hypothesis':'Unchanged; no retrospective upgrade'} for r in previous])
    write('Research_Specification_Addendum.md','''# Phase 3 bounded research specification

The operative prospective specification is phase3_protocol.json, bound before execution by execution_freeze.json. execution_freeze_v2.json corrects only the PDF coordinate conversion and versions the recovery outputs; the original run and initial source snapshot remain available. This is a development execution freeze, not a formal data release or supervisor approval.

Retain all four original RQs/ROs/H1–H4 and Phase2 methods, criteria and proposed methodological boundaries. RQ1/RQ2 were not redeveloped or rerun. Extend RQ3's withholding-only detector with source-native reacquisition before fresh reconstruction, validation and calendar eligibility. Require literal agreement between two correlated PDF parsers in measured source boxes; retain the old OCR and refusal history. Changes to temporal values, source identity, loss of present fields and unresolved native domains refuse recovery. A new canonical revision obtains no prior ACCEPT or user write approval. Human-confirmed and registered application defaults remain unchanged.

The recovery-versus-no-recovery contrast estimates acquisition benefit. The matched recovered forced-intent control retains mandatory gates; equal outcomes cannot support a selective-decision advantage. First-import omission accounting and existing-correct protection use the same unchanged 237-row oracle, including the two approved source-ambiguous no-action records and background regions. Full-event matching retains all217 labels and the previously approved two UNKNOWN-venue masks. No label, spelling, location or expected calendar payload is used to generate a prediction.

RQ4 runs the unchanged improved Phase2 model through the real GroundedAnalyser on the existing20 verified requests, with unchanged30-second warm timeout, zero retries, consent path and validator. Compare C1 facts-only, the exact preference/minimum-load optimiser and the model. Score all equally optimal windows as correct, rather than requiring an arbitrary tie choice. Do not equate safe schema-valid delivery with preference optimality or human usefulness. This objective has an exact deterministic ceiling; a learned model needs actual usefulness or another prespecified meaningful outcome to establish additional value. Do not add synthetic preferences, weaken the comparator or call copied deterministic reasoning an AI contribution.

The proposed120-rating three-condition extension is not silently substituted for the original80-rating two-condition H4 analysis. Obtain applicable prospective methodological agreement before treating the new comparator study as confirmatory. Existing D1–D7 approvals remain in their actual scope. HS/KQ team Gold review is authorised under D2 and is not replaced with an external-Gold requirement. Original usefulness-rater and independent claim-checking eligibility remain separate requirements.

For a new independent study: freeze the Phase2 specification plus this addendum, the exact source/model versions, all comparator inputs, selection unit and uncertainty analysis before outcomes; establish dependency-disjoint genuinely unexposed sources with source-first HS/KQ verified Gold; satisfy applicable release gates. Do not use the exposed Spring2026 corpus as new independent evidence. No new independent inference was performed in this phase.
''')
    write('Human_Action_Checklist.md',f'''# Only remaining genuine human actions

No existing HS/KQ Gold record or D1–D7 decision needs repeated review. Source ambiguities remain subject to the existing approved rules.

1. HS/KQ: obtain an actual new source edition/cohort with documented permitted research use and access history. Establish dependency independence from exposed timetables, then verify source-first labels, absent/uncertain fields, effective-date assumptions and whole-schedule completeness. Record actual confirmations on those new records only. The public COMSATS selector responded200 but supplied no direct PDF or eligible frozen cohort; see source_metadata_native.json. No verified new Gold currently exists.
2. Student/supervisor: record the actual agreement for the Phase2 revised intervention boundaries, Phase3 source reacquisition and the proposed additional deterministic-comparator human condition, if used for new confirmatory claims. Do not reconfirm D1–D7 or invent signatures/dates. Prespecify the independent protocol before new outcomes. Keep the original H1–H4 verdicts separate.
3. HS/KQ as coordinators: recruit two genuinely eligible timetable users who satisfy the existing rater criteria. HS/KQ's role as source annotators/verifiers does not qualify them as independent usefulness raters. Actual people must complete their own scores and eligibility fields in {PRIVATE/'Human_Review/Ratings_Blank.csv'} (120 blank ratings for the proposed three-condition study). Give them Reviewer_Instructions.md and the60 masked HTML outputs, never the researcher-only condition key. If the three-condition extension is not adopted, preserve the original C1-versus-AI analysis and obtain its80 actual ratings; do not manufacture either dataset.
4. Assign an eligible independent claim checker under the existing methodology. Review the1474 proposed condition-level claim/window units against the linked source evidence in {PRIVATE/'Claim_Review_Proposals.csv'}; actual_label, actual_checker, date and adjudication remain empty. These are machine suggestions, not completed independent checks. Do not ask a generator/configurator to provide purported independent certification.

Formal experiments for changed methods remain unavailable until the new source-first verified release and applicable method agreement. Existing approvals cannot establish new-data non-exposure or create actual human scores. All currently executable bounded development/model integration work has been performed.
''')
    write('Failure_Analysis.md','''# Actual findings and limits

RQ3 initial execution attempted5 discrepant groups and recovered0: an acquisition defect converted rotated-page raster boxes as if the PDF were unrotated, producing empty PDFium text. The literal-support checks refused all5; no criteria were relaxed. Source_coordinates.pdf_bounds now delegates to PDFium's actual DeviceToPage transform. A synthetic all-four-rotations roundtrip test passes. Initial recovery_results.json, old freeze and initial drivers are preserved. The corrected run recovered3, refused the2 genuinely ambiguous venues, and fully reconstructed/revalidated the recovered groups. Calendar HFSL became0 in both states; this does not prove superior selective ranking because recovered forced-intent also reached0. No raster-only OCR robustness claim follows from a native-PDF method. Agreement between two readers of one PDF text layer is correlated, not proof that the text layer matches a visual truth.

RQ4 has a real reliability improvement relative to the historical20 facts-only fallbacks: all20 actual GroundedAnalyser requests now deliver a validated recommendation locally. But policy optimality is only9/20 versus20/20 for the exact comparator. This is a model reasoning/ranking limitation, not a timeout or JSON defect. The four successful synthetic preference profiles in Phase2 did not generalise fully to the existing full-schedule cohort. The strong deterministic control is retained. Do not spend further prompt-search cycles on these exposed outcomes or claim substantive AI superiority. Human usefulness remains genuinely unmeasured;120 blank fields and1474 machine-proposed claim units are not human results. The20 cases contain no no-window condition, so this run says nothing about no-window accuracy; reuse the separately labelled previously executed controls.

An initial pytest collection command could not resolve the repository's test-to-test import. The repository-compatible unittest discovery invocation then executed all6 new tests successfully;4 unchanged grounded-feasibility tests also passed. This was a test invocation failure, not a claimed passing pytest run. A Starlette/httpx deprecation warning remains; no dependency was changed. Public source retrieval failed under the restricted network and succeeded as an authorised read-only native request; identical metadata still supplied no eligible new source file.
''')
    write('Benchmark_Assessment.md','''# Academic standard: design strength versus completed evidence

Reuse the exact original/Ng document comparisons and source sections in ../Research_Phase2_20261201/Research_Standard_Comparison.md. No thesis text was changed. STAIR §§1.3–1.5 retain all four objectives; §§3.4.4,3.5–3.6/Table3.8 and4.6.5 require matched decisions and full calendar outcomes. Phase3 improves this boundary by source-linked recovery and fresh rule/adapter validation, retaining omissions and strong matched controls. RQ4 preserves the original grounded model and §3.6.4 human eligibility, adds a genuinely strong deterministic comparison and refuses to infer usefulness from valid JSON.

Against Ng §§3.4–3.6 and3.8 (mathematical mechanisms, comparator fairness, acceptance/calibration and traceability), methodological depth is maintained or strengthened. The exact paired state comparisons, recovered forced-intent control, frozen requests, literal witnesses and preserved failed acquisition provide defensible technical detail. It would be unjustified to claim that completed empirical quality exceeds Ng: no new independent cohort, completed human usefulness assessment or learned-model superiority is established. More modules, perfect exposed-development accuracy and a safe renderer are not substitutes for those outcomes. The bounded stopping decision preserves scientific quality rather than lowering acceptance thresholds.
''')
    write('Reproduction_Instructions.md','''# Reproduction without overwriting evidence

Do not rerun the drivers in place: save() deliberately refuses existing result files. Use a separate checkout/output namespace copied from the final source snapshot, preserving the private input bindings and model recorded in execution_freeze_v2.json. Never invoke an original held-out release merely to reproduce this development study.

1. Verify hashes using tools.research_phase3.check(); verify the Phase2 stable source manifest remains unchanged.
2. Run `python -B -m unittest discover -s tests -p "test_research_phase3*.py" -v` and `python -B -m unittest discover -s tests -p "test_grounded_feasibility.py" -v` from the repository root.
3. Inspect tools/research_phase3_recovery.py: it uses all20 exposed development frames, native evidence, source geometry and a new canonical revalidation, then evaluates all217 references and the unchanged237-row oracle in two states/two matched policies. No user approval or real write is generated.
4. Inspect tools/research_phase3_recommendations.py: it checks the20 frozen requests, current verified source-manifest hash and exact model weights, warms the model, executes the complete service once per schedule and saves actual delivery/trace plus blank human materials. Never interpret those human files as completed ratings.
5. Run tools/research_phase3_report.py in a new namespace after those files exist; grouped bootstrap uses10000 replicates, seed20260905. Compare absolute manifests and source snapshot. Public source discovery is optional metadata acquisition and supplies no research result.

These are same-environment reproduction instructions, not a claim that a second independent environment reproduced the work. Private source data and model files are required; no secrets or account tokens belong in the handover.
''')
    # Scientific figure: independent panels, no pooling of calendar states.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    labels=['Original B4','Withhold only','Recovery']
    axes[0].bar(np.arange(3)-.18,[3,3,0],.36,label='Empty calendar')
    axes[0].bar(np.arange(3)+.18,[3,0,0],.36,label='Existing correct')
    axes[0].set_xticks(np.arange(3),labels);axes[0].set_ylabel('Harmful rows / 237 per state');axes[0].legend()
    axes[0].set_title('20 exposed development groups')
    axes[1].bar(['Local model','Exact comparator'],[int(optimal.sum()),20],color=['#4b77a8','#45996a'])
    axes[1].set_ylim(0,22);axes[1].set_ylabel('Policy-optimal selections / 20');axes[1].set_title('Existing verified cohort; post-exposure')
    fig.suptitle('Phase3: actual recovery and grounded-recommendation results')
    fig.tight_layout();fig.savefig(OUT/'Research_Results.png',dpi=180);plt.close(fig)
    content=f'''<h1>STAIR Research Phase3 — actual bounded outcomes</h1>
<p>Development/post-exposure evidence only. No new independent formal evaluation; original H1–H4 verdicts unchanged. Thesis and application defaults unchanged.</p>
<h2>RQ1 and RQ2 preserved</h2><p>Reuse Phase2 exact results, source manifest, methodological comparisons and baseline fairness findings. No affected code or unnecessary experiments were rerun.</p>
<h2>RQ3: recovery before abstention</h2><p>Five source disagreements; three literal source-supported recoveries, two ambiguous venues refused. Full217-session matching:217TP,0FP,0FN under the existing two venue masks. Calendar eligibility retains215 events and the two source-ambiguous no-action dispositions. Both empty/existing-correct states:0 harmful rows/237; matched recovered forced-intent also0. This isolates acquisition benefit, not selective-policy superiority.</p>
<p>The initial rotated-page coordinate defect and its unsuccessful run are preserved. All new graphs obtain fresh canonical revisions and mandatory rule/source/calendar checks. No real calendars were written, prior user approval transferred or acceptance criteria weakened.</p>
<h2>RQ4: reliability improved; added value not established</h2><p>Actual20/20 model deliveries validated;20 recommendations, zero external calls. Only9/20 policy-optimal versus20/20 deterministic. Mean warm time{times.mean():.2f}s, max{times.max():.2f}s; cold load{model['cold_load_seconds']:.2f}s. Model-minus-comparator optimality{-0.55:.2f}; paired descriptive95% interval{model_summary['paired_schedule_bootstrap_CI95']}; exact discordance p={model_summary['exact_paired_discordance_p_two_sided']:.6f}. Exposure prevents a new confirmatory claim. No claim of human usefulness follows.</p>
<p>Prepared60 identity-masked outputs,120 genuinely blank rating rows and1474 machine-proposed claim/window assessments with blank actual review fields. Human participation remains incomplete; facts-only recognisability and source-review/rater role conflicts are disclosed.</p>
<h2>Evidence and next actions</h2><p>Use Statistical_Results.json, Calendar_Comparison.csv, Paired_Comparisons.csv, Model_Per_Schedule.csv, RQ_RO_Hypothesis_Evidence_Verdict.csv, Research_Results.png and the restricted raw outputs. Human_Action_Checklist.md contains the one consolidated action list. Two new tests sets executed:6 recovery/coordinate tests plus4 grounded safety tests passed. Stable Phase2 source hashes remain unchanged.</p>
<p>No genuinely new eligible source-first verified Gold is available. The official public selector returned200 with no direct source PDF; permission, dependency independence and non-exposure cannot be invented. Formal changed-method R001–R006 execution remains unavailable until applicable methodological agreement and new verified data release; unrelated unchanged formal evidence remains valid in its original scope.</p>
<h2>Writing boundaries</h2><p>Chapter5 extraction/constraints: reuse Phase2 with labels. Safety section: report both states, all237 rows, control parity and exposed development status. Recommendation section: separate20/20 delivery,9/20 objective satisfaction,20/20 strong comparator and0 completed human ratings. Chapter6: preserve original verdicts; discuss improved recovery/reliability as exploratory contributions and AI usefulness as unresolved. Do not present this phase as new held-out support for any hypothesis.</p>'''
    write('Final_Technical_Report.html','<!doctype html><meta charset="utf-8"><title>STAIR Phase3 evidence</title><style>body{font:17px/1.6 system-ui;max-width:1000px;margin:40px auto;padding:20px}h1,h2{color:#234b66}</style>'+content)
    write('Handover_Index.md','''# Phase3 Document Chat handover

Start with Final_Technical_Report.html and Statistical_Results.json. All original formal results and Phase2 files remain authoritative in their original scopes; this directory adds only exposed-development recovery and post-exposure real model integration.

- Chapter5 RQ1/RQ2 results: reuse ../Research_Phase2_20261201/; no redevelopment or replacement formal claims.
- Chapter5 safety: recovery_results_v2.json, Calendar_Comparison.csv and Paired_Comparisons.csv. Report zero/237 in each state, all approved ambiguity/no-action dispositions, and equal recovered forced-intent results. The descriptive interval includes zero against original B4; no new safety/ranking hypothesis support.
- Chapter5 recommendation: recommendation_cohort_results.json, Model_Comparison.csv and Model_Per_Schedule.csv. State20/20 validated delivery but9/20 objective optimality against20/20 strong deterministic comparator. Ratings and independent checking are unavailable, not zero-quality ratings. No-window is not exercised by this20-schedule cohort.
- Chapter6 RQ/RO/H verdicts: RQ_RO_Hypothesis_Evidence_Verdict.csv. Original RQ1 Partially Supported; RQ2–RQ4 Not Supported. Phase3 does not upgrade them.
- Limitations/academic benchmark: Failure_Analysis.md and Benchmark_Assessment.md.
- Actual human work only: Human_Action_Checklist.md and restricted Human_Review/Reviewer_Instructions.md. Do not publish original schedule content or the researcher-only condition key.
- Reproduction: execution_freeze*.json, final_source_manifest.json, raw manifests, test logs and Reproduction_Instructions.md. Corrected coordinate execution is version2; retain the failed version1.

These are evidence/writing instructions only. No Chapter1–6 document was modified.
''')
    # Verify and bind stable and new sources without changing the stable snapshot.
    old=read(P2/'final_source_manifest.json')
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in old['source'])
    selected=sorted({*list((ROOT/'tools').glob('research_phase3*.py')),
                    ROOT/'backend/research/source_recovery.py',ROOT/'backend/research/source_coordinates.py',
                    *list((ROOT/'tests').glob('test_research_phase3*.py'))})
    snapshot=PRIVATE/'final_source'
    for path in selected:
        dest=snapshot/path.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():raise FileExistsError(dest)
        shutil.copy2(path,dest)
    save(OUT/'final_source_manifest.json',{'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'stable_phase2':ref(P2/'final_source_manifest.json'),'stable_sources_unchanged':True,
        'source':[ref(p) for p in selected],'snapshot':str(snapshot),'python':platform.python_version(),
        'dependencies':{n:version(n) for n in ('pypdfium2','pdfplumber','numpy','scipy','torch','transformers','pydantic')}})
    save(OUT/'raw_results_manifest.json',{'files':[ref(p) for p in sorted(PRIVATE.rglob('*')) if p.is_file()],
        'public_files':[ref(p) for p in sorted(OUT.iterdir()) if p.is_file()],
        'private_note':'Restricted source timetables, raw outputs and review materials; not for public upload.'})
    print(json.dumps({'recovery':totals,'calendar_rows_per_state':237,'model':model_summary,'stable_phase2_preserved':True},indent=2))

if __name__=='__main__':main()
