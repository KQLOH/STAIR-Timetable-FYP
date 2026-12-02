"""Publish audit qualifications without changing frozen code, data or results."""
import csv
import html
import json
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[1]
H=ROOT/'outputs/Chapter56_Experiment_Handover'
OUT=H/'Formal_Completion_20261129/Targeted_Validity_Audit'

def main():
    findings=[]
    def add(stage,kind,severity,cause,evidence,action):
        findings.append({'stage':stage,'classification':kind,'priority':severity,'root_cause_or_finding':cause,'evidence':evidence,'minimum_valid_action':action})
    add('PRE-01','verified_evidence / methodological_scope','preserve',
        '20/29/65 pages; 217/307/716 retained Gold; 1240 unique sessions; no dependency-group intersection; 6/5 approved source exclusions. D2 authorises team verification, not blind external review.',
        'PRE01_structural_reuse.json; existing D1-D7 receipts and closed_corpus_v2',
        'Reuse approvals, Gold and source uncertainties. No fresh general Gold review or external-verifier requirement. Treat the 65 test prediction sets as exposed after these runs.')
    add('PRE-02','execution_contract_defect','critical',
        'calendar_page creates Eligibility directly after map_event; it omits calendar.eligibility.assess and persistent approval/adapter validation. One unchanged development page produces 11 exact oracle-matching memory CREATEs but zero adapter-eligible events.',
        'development_calendar_path_reproducer.json; backend/research/spring2026_execution.py:155; backend/calendar/eligibility.py:7',
        'Preserve the 8316/83160 memory-path results and selected tuple. Withhold an end-to-end feasibility claim. Establish full-path parity on development before any corrected selection run; never repeat the unchanged grid.')
    add('PRE-03','verified_calculation / downstream_qualification','high',
        'Tau0.50 is the correct minimum-tie choice: 302/307 accepted,27 incorrect,zero accepted HARD=False; all ten thresholds tie. Original PRE-03 has no 5% risk cap. Its gate still uses routing findings rather than complete calendar eligibility.',
        'binding_edges.json; existing validation_thresholds.csv; Chapter3 Table3.9',
        'Do not retune tau or impose an extra cap. Retain the numerical selection; rebuild only affected bindings if a separately versioned pipeline correction changes its actual inputs/gates.')
    add('R000','provenance_and_semantic_gate_limitation','high',
        'Seven releases bind the same configuration and PRE02/PRE03 chain; all13 targeted runtime hash edges match. READY does not prove semantic equivalence of the memory and persistent paths. The initial adapter list omits later formal_comparators/formal_score runners; the final inventory is retrospective.',
        'binding_edges.json; R000_Execution_v2/code_manifest.json; freeze_manifest.json',
        'Do not call the whole programme prospectively sealed merely because files match. Bind any genuine contemporaneous runner records; disclose missing pre-execution seal coverage. A new prospective freeze applies only to future corrected execution, never backdate one.')
    add('R001','negative_finding / baseline_applicability','high',
        'B1 produced520 PLACEHOLDERs:65 metadata SPRING2026 subject anchors and455 weekday anchors; every record lacks start/end. B2 rejects all65 pages at NO_TIME_RANGE_HEADER_BAND: literal stacked endpoints such as8:30 9:00 do not satisfy its hyphenated-range regex.',
        'stored_output_diagnostics.json; baseline_header_diagnostic.json; baseline_b2_axis_v2.py:90; chapter56_rules.py:156',
        'Keep zero F1 and invalid-record accounting. Describe a frozen-baseline portability failure on this layout, not general superiority over a capable stacked-header comparator. Extending the baseline is a new registered comparator condition, not a post-hoc score repair.')
    add('R001','verified_evidence / fairness_boundary','high',
        'All3113 fused body OCR words are present in the shared atlas multiset; no missing baseline body evidence found. P1 additionally performs structural header/cell association as part of its method. B1/B2/P1 do not consume identical model-ready representations. Invalid predictions are correctly unmatched; B2 precision is N/A.',
        'stored_output_diagnostics.json; tools/spring2026_shared_atlas.py; frozen strict_matcher.py',
        'Retain TP642/FP74/FN74,F1=0.896648 and the original intervals. Limit H1 to these frozen methods/source family and qualify mandatory-gate provenance. Do not attribute all gain solely to joint constraints or claim automatic source-state verification.')
    add('R002','implementation_scope_defect / noninformative_domain','critical',
        'All721 raw groups have one PRESENT choice per populated field; every search component is a singleton. Cohort/date/week nodes are absent in all groups. There are3841 unknown C01 findings per method; T01 passes721/721 and R01 is non-applicable. P01 changes only one objective, without changing a selection. B3 mode is genuinely distinct and parity is real.',
        'stored_output_diagnostics.json; decoder.py:43; constraints.py:153; spring2026_controlled_occurrence.py:45',
        'Identical fields are expected here, not evidence that B3 was accidentally aliased or that constraints are ineffective. Separate missing pre-decoder scope from a clean-domain zero effect. Any context-before-search correction changes the model/graph and requires a new version and development-only conformance, not silent relabelling of this run.')
    add('R002','metric_implementation_defect','high',
        'group_coverage is computed as completed dependency groups64/64, whereas the registered metric counts event-mention groups. Existing outputs emit716/716 eligible groups (721/721 before exclusions), so the observed value1 happens to be unchanged.',
        'tools/spring2026_formal_score.py:135; Chapter3 physical pages78,93; stored_output_diagnostics.json',
        'Use registered event-mention units in a versioned postprocessing correction; keep bootstrap dependency groups separate. No inference rerun is needed for this denominator correction. Report C01 unknown and T02 separately instead of equating zero confirmed HARD failures with all checks passing.')
    add('R003','implementation_defect','critical',
        'bind_occurrence attaches date/timezone/cohort after canonical validation; controlled_conflicts updates the routing findings but not event.validation. All721 raw events retain NOT_ASSESSABLE and unknown HARD C01 traces, even though all721 have the supplied context. T02=False is an INFO trace from before context, not the direct blocking HARD condition.',
        'development_calendar_path_reproducer.json; stored_output_diagnostics.json; spring2026_execution.py:71; adapter.py:10; eligibility.py:7',
        'Recompute validation from the final authority-bound event set, with properly bound revisions/evidence and unchanged rules. Never blanket-set VALID, turn unknown into true, or remove adapter guards. This is distinct from making C01 participate in the original joint decoder.')
    add('R003','metric_denominator_defect','critical',
        'The policy/MC ledger has716 rows, but reported HFSL used781 oracle rows, adding65 page-level remainder guards. Original Chapter3 defines the same N_e common-ledger denominator. A stable-identity bijection proves716/716 harmful primary rows for both policies:100%, while716/781=91.68% is only the extended guard-check rate.',
        'R003_common_row_reconciliation.json; Chapter3 physical pages78,93,96-97',
        'Publish the audit-derived716/716 primary reconciliation separately; retain91.68% as the original extended calculation. Keep65 background checks supplemental. Do not pad policy/MC rows after seeing outcomes; H3 remains failed. No calendar rerun is required to correct this arithmetic/unit label.')
    add('R003','negative_integration_finding / missing_evidence','high',
        '710 ACCEPT intents,68 incorrect;1000 strict MC wins concern pre-adapter intent risk only. Both adapters mutate zero events. No approvals were established; successful CREATE/UPDATE/NOOP, mutation-repeat/idempotence and unresolved-reconciliation sequences were not exercised. The true idempotence Boolean is vacuous for empty repeat arrays.',
        'existing h3_gate.json and130 stored local sandbox traces; tools/spring2026_r003.py',
        'Retain observed refusals and N/A UMR. Do not claim a safety or idempotence pass. After a valid correction, execute the original row-class fixture matrix separately from the frozen primary sample, under D7 local scope; do not manufacture extra favourable primary cases.')
    add('R004','implementation_coverage_gap','high',
        'TARC upload used OCR with no recognised layout profile; finite search left41 unresolved candidates and0/6 source date/time interval matches. All five HTTP routes returned200, but that proves endpoint transport only. The two-page layout is unsupported by that extraction/reconstruction path.',
        'R004_Supplementary_PDF/result.json; Section_Mapped_Results/5_3_r004_failure_counts.json',
        'Report end-to-end extraction failure and fail-closed abstention separately from successful HTTP handling. Do not blame missing institutional access for this local parser failure, or treat TARC as formal COMSATS evidence.')
    add('R004','execution_environment / privacy_scope','medium',
        'Initial privacy collection missed tests on PYTHONPATH; AppContainer DPAPI storage was denied. The same native DPAPI test subsequently passed, as did the recorded host test. TARC main-app responses lack no-store on4/5 routes; the authenticated student wrapper adds no-store globally, so the two entry points are not equivalent privacy evidence.',
        'Final_Consolidated_Research/r004_privacy_test.log,r004_privacy_retry.log,r004_dpapi_native.log; tests/current_host_final/unittest.log:1461; student/api.py:99; ch56_r004_pdf_case.py:17',
        'Reuse native success; no repeat privacy suite. Keep entry-point-specific header results explicit. A future operational-header fix must be tested on the intended host only; do not disable DPAPI/ACL safeguards to accommodate the sandbox.')
    add('R004','accessibility_defect / unavailable_resources','high',
        'Seven default field boundaries fail3:1 because CSS uses low-contrast #abb8c8/#cfd8dd against near-white (ratios1.245-2.015); eight focus cues pass. Missing ten genuine retrieval fixtures/session and observed spoken screen-reader output are external evidence gaps, not demonstrated code failures.',
        'R004_Remaining/run_manifest.json; frontend/student.css:8; frontend/styles.css drawer input rules',
        'A UI-only contrast repair needs only affected contrast/focus checks, not PRE02. Preserve current failures. Obtain authorised real fixtures and actual spoken-output observation if these claims are required; do not substitute synthetic retrieval or DOM checks.')
    add('R005','negative_model_runtime_finding','high',
        'All20 local runs initiated;16 exceeded the30s deadline and4 completed with fenced JSON that also omitted required no_window. Even diagnostically removing fences does not pass the frozen schema. Tokenizer inputs2173-2990 tokens match direct chat-template tokenisation20/20; no duplicate-special-token execution bug found.',
        'R005_stored_response_diagnostics.json; R005_fence_diagnostic.json; R005_tokenizer_diagnostic.json',
        'Keep20 fallbacks and CRC0/20. Do not extend deadlines, strip fences in scoring, change prompts/model or retry selected cases for a passing result. CPU/model limits and concurrent workload are scope factors; resource contention is not proven as the sole cause.')
    add('R005','missing_human_evidence / measurement_boundary','high',
        '1121 primary proposed units are AI-preliminary source checks of locally delivered C1 facts, not final independent FC or evidence of model-generated factuality.80 actual usefulness ratings and independent checker lock remain absent. Interval normalisation strips provenance/class links in the preliminary view, so critical class-time associations require explicit reviewer attention.',
        'R005_Formal_Local_v1/generation_results.json; tools/spring2026_r005_results.py:78; original Chapter3 physical pages79-80,83-84,96',
        'Use the existing new-output review bundles; keep actual fields blank. Checker must be independent of generator configuration; the two raters must also be independent of implementation, annotation, schedule verification and claim checking. No repeated Gold review. OVR0/0 and no-window0/0 remain N/A.')
    add('R006','ablation_confound / scope_limitation','high',
        'A1 switches from stacked field construction to the generic lexical build_graph, drops confidence/geometry-bearing evidence representation, yields236 unresolved candidates and0 events. This removes more than a single geometry feature and cannot isolate its causal effect.',
        'stored_output_diagnostics.json; tools/spring2026_r006.py:73; original Chapter3 physical page77: otherwise frozen',
        'Retain the actual A1 result but label it layout-association plus lexical-fallback variant, not a clean otherwise-frozen geometry ablation. Establish conformance on development before any corrected supporting A1 run; never silently overwrite or tune it on held-out outcomes.')
    add('R006','noninformative_ablation / unavailable_supporting_evidence','medium',
        'A2 sees no competing PRESENT values and selected wX=wR=0, so independent field completeness selection naturally equals P1. Its local score changes coupling/omission details as well. No current Spring2026 paired20-clean/60-degraded run exists; the indexed extension covers15 older Spring2024 development pages with unverified bootstrap groups.',
        'stored_output_diagnostics.json; tools/spring2026_r006.py:76; Section_Mapped_Robustness/robustness.json; Chapter3 physical pages77,86',
        'Do not infer joint search is generally unnecessary. Keep legacy degradation supplementary and respect the stop-degradation instruction. A current20-clean plus3-variants-per-page run is needed only for a current-system robustness claim; R006 is supporting, not a reason to redesign mandatory core or run R007.')
    with (OUT/'findings.json').open('x',encoding='utf-8') as f:json.dump(findings,f,ensure_ascii=False,indent=2)
    with (OUT/'findings.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(findings[0]));w.writeheader();w.writerows(findings)
    text='''# Targeted validity audit — actual causes and correction boundaries

Do not finalise the previous programme summary as an unqualified confirmatory success. Original numeric files, Gold, approvals, selected tuple and tau remain unchanged. The main new findings are an execution-path mismatch, incomplete constraint scope and two metric-unit defects. This audit performed no new held-out inference, OCR, parameter search or model generation.

## PRE-01–PRE-03 and R000

The existing approved team closure is retained:20/29/65 pages,217/307/716 Gold events,1240 unique sessions and no cross-partition dependency groups. The11 exclusions and D1–D7 confirmations are reused; D2's superseded external Gold reviewer is not reinstated. Thirteen targeted runtime binding edges match and all seven release records identify the same frozen configuration and PRE02/PRE03 chain.

The8,316 configurations/83,160 points are mathematically evaluated under the recorded exact-reuse proof, with three complete memory-path replays. They are not8,316 independent full-sandbox executions. PRE03 tau0.50 and its tie ordering are numerically correct; the original validation criterion does not impose PRE02's5% risk cap. Neither a valid hash nor a READY record proves that these paths implement the full intended calendar semantics. The initial R000 adapter list omits the later R001 runner/scorer; a retrospective inventory does not establish their prospective sealing. Qualify the programme's confirmatory provenance rather than inventing an earlier freeze.

## R001 — why both baselines score zero

B1 has520 invalid placeholders, no start/end values and no complete events;65 subject anchors are the page heading SPRING2026 and455 are weekday anchors. B2 receives stacked endpoints (`8:30 9:00`), but its header detector requires a time range with a separator, so all65 pages return NO_TIME_RANGE_HEADER_BAND and no records. This is a frozen implementation's layout portability limitation, not an evaluator turning successful events into zero.

All3,113 fused body words are represented in the shared atlas. This supports shared acquisition, while P1's structural preprocessing remains part of its method; it is not a matched joint-constraint-only comparison. TP642/FP74/FN74 and F1=89.6648% remain observed results. H1's numerical inequalities pass for these comparators, but do not establish superiority over a capable stacked-header baseline or cure the programme gate qualifications. Do not strengthen a baseline against these test outcomes and relabel the old experiment.

## R002 — identical does not establish constraint ineffectiveness

B3 uses the actual unconstrained mode and genuine matched graphs/base scores. However, all721 raw groups have singleton components and at most one PRESENT value per field. There are no cohort/date/week nodes before decoding: C01 has3,841 unknown pair findings per method; T01 already passes and R01 is non-applicable. Source scenario evidence arrives only after the joint decoder. Equal outputs therefore combine a noncompetitive domain with an implementation scope gap. No assessed violation opportunity was shown for the intended C01 optimisation.

The group-coverage evaluator counts64 dependency groups rather than716 eligible event-mention groups. Both ratios happen to be1 in this run, so the numerical result survives but its denominator label/implementation needs correction. CVR0 describes zero confirmed HARD failures in the counted scope, not universal rule success: C01 is unknown and the pre-context T02 INFO checks are false. Retain the controlled FFPR0/1652 for each method as a source-local interval calculation. H2 is not demonstrated; it is not a general negative result about the value of constraints.

## R003 — highest-priority root causes

1. **Execution path:** PRE02's `calendar_page` calls `map_event`, constructs Eligibility and calls the planner directly. The full LocalSandbox invokes `calendar.eligibility.assess`. On the same already-exposed development page008, the former produces11 source-oracle-exact CREATEs and the latter permits0 events. Thus UTC conversion, stable-key/payload matching and the source oracle are not the explanation for this discrepancy.
2. **Evidence/validation propagation:** date, timezone and cohort are added after canonical event validation. Routing uses updated C01 findings; the CalendarInput events still carry NOT_ASSESSABLE and unknown HARD C01 traces. This is true for all721 raw test events, including the five excluded regions. The adapter correctly refuses the716 retained events. Its safeguards must not be removed. Stale T02=False INFO diagnostics also need honest revalidation but are not the direct HARD refusal cause.
3. **Primary metric unit:** the actual policy/MC ledger has716 rows; the oracle additionally contains65 background-remainder checks. Original Chapter3 physical pages78,93 and96–97 define HFSL=N_hf/N_e on the same common ledger. A stable-identity bijection links all716 ledger rows to their observed EVENT states. **Primary HFSL is716/716=100% for both P1 and B4.** The old716/781=91.68% remains a preserved extended-state-check statistic, not the registered primary rate. Background mutation guards stay supplemental; do not add them to policy/MC rows after observing outcomes.
4. **Completeness:**710 ACCEPT intents/68 incorrect and1,000 strict matched-volume wins concern pre-adapter intent risk. Zero successful mutations means UMR is N/A and mutation idempotence was not exercised; an empty repeat list does not pass an idempotence experiment. All initial states were empty, so pre-existing correct-event/NOOP and other original row-class/adverse sequences remain untested in this source run. H3 remains failed under either denominator.

## R004–R006

R004 has a real local parser/layout failure: TARC's OCR path recognised no layout profile, produced41 unresolved candidates and0/6 interval matches despite HTTP200. Privacy test collection and AppContainer DPAPI failures were execution-environment problems; native and recorded host DPAPI success already exists and is reused. TARC uses the generic main app (four responses lack no-store), while the authenticated student wrapper adds no-store; do not conflate their privacy boundaries. Seven default field boundaries have insufficient CSS contrast; eight focus indicators pass. Ten real institutional fixtures and actual spoken screen-reader observation remain external evidence gaps.

R005 validly initiated all20 local-model cases. Sixteen hit the30s deadline. The four completed JSON failures have Markdown fences and omit required `no_window`; stripping fences diagnostically still fails the frozen schema. Tokenisation matches the direct chat template20/20 for2,173–2,990-token inputs. No duplicate-special-token bug was found. These are frozen local CPU/model and output-contract failures, not an unavailable API. Keep20 facts-only fallbacks and CRC0/20. Do not loosen parsing, extend timeouts, change prompts or retry selected cases. The1,121 source-supported unit proposals concern local fallback facts and have no independent human lock; they do not establish model factuality. Existing new-output bundles can serve the actual independent checker and80 eligible ratings. No Gold review is repeated.

R006 A1 is not a clean otherwise-frozen feature removal: it changes candidate construction to a generic lexical parser and drops confidence-bearing representation;236 candidates become unresolved and no events survive. Label the actual variant and confound. A2 has no competing source values and pure completeness weights, so its equality is expected and noninformative about general joint-search benefit. Current Spring2026 paired robustness is absent. Existing Spring2024 degradation remains supplementary; no new degradation or optional R007 was executed.

## Scientifically valid corrective procedure — established before any fix

1. Preserve all old inputs/results and this audit. Separate technical corrections from changes to model, prompts, baseline capability or evaluation criteria. No production/experiment code was changed by this audit.
2. Correct the two **postprocessing unit defects** in a new evaluator version: primary HFSL joins the frozen716-row ledger by stable identity;65 background checks are separate. Group coverage uses event-mention groups, not bootstrap dependency groups. Recalculate only from immutable existing outputs, preserve original files and report the audit-derived reconciliation; no inference or grid rerun is necessary for these corrections.
3. For the **calendar contract defect**, first add a development/synthetic minimal reproducer with the current11-versus0 discrepancy. Bind approved temporal/context evidence, create/bind the resulting immutable revision correctly and recompute actual validation on the final event set. Keep genuinely unresolved fields unresolved, retain the two approved DEV venue cases and11 exclusions, and preserve every adapter/source/approval check. Never hardcode VALID or change an unknown HARD trace to true without recomputation. Prove both paths agree on eligibility, payloads, target/initial states and row classes before a broader rerun.
4. A fix that changes candidate/constraint context **before joint decoding** is a separate model-affecting correction, not just the calendar validation repair. It needs development-only domain/constraint/cap conformance and its own version. Do not fold such changes silently into the frozen model or tune them with these65 test outcomes. The C01 correction must actually influence the relevant search, not only relabel final diagnostics.
5. A changed implementation cannot keep the old code/config fingerprint. Recompute only impacted PRE02 feasibility/selection, PRE03 bindings and R000 release in registered order. Reuse cached values only with an exact unchanged-computation proof; the old memory-only calendar equivalence proof is insufficient for the full adapter. Do not run the8,316 grid until the development end-to-end counterexample is resolved. Unaffected source approvals, references, statistics and independent R005 outputs need no repetition.
6. The29 validation/65 test sets are now exposed. Any justified corrected execution must be labelled a **versioned, post-exposure defect-correction replication**, preserving the original frozen run and declaring all changes before inspecting corrected results. It is not a fresh untouched confirmation. If a fresh confirmatory claim is required beyond what the original defect-correction provision permits, a prospective methodological disposition is needed; do not fabricate one or demand new signatures for already approved D1–D7. Alternatively, finalise the thesis with the qualified original findings and limitations. No criteria changes are needed to report the current negative/partial findings.

For R004, a future UI-only contrast fix needs only affected contrast/focus checks; genuine retrieval and spoken-output evidence require the actual authorised environment/person. For R005, no execution bug justifies rerunning a valid failed generator condition to improve its score; actual independent output checks/ratings remain the genuine missing inputs. For R006, establish otherwise-frozen ablation conformance on development before any corrected supporting run, and respect the existing stop-degradation instruction.

## Evidence and work performed

`findings.json/csv` classify every stage. Diagnostic JSON files contain the full stored-output counts,13 targeted hash-edge checks, structural split/Gold reuse checks, one cached development-page path reproducer, primary-ledger/oracle bijection, baseline header diagnostic,20 tokenisation-only checks and four stored-response schema diagnostics. Existing host/privacy logs were read, not rerun. No OCR, provider generation, full grid, general regression suite, new source review, thesis edit or production-code change occurred. No corrected benchmark run is claimed.
'''
    (OUT/'Validity_Audit.md').write_text(text,encoding='utf-8')
    for name in ['Final_Technical_Report.html','RQ_RO_Evidence_Gap_Matrix.md','Human_Action_Checklist.md']:
        target=OUT/('Before_Audit_'+name)
        if not target.exists():shutil.copy2(H/name,target)
    report=H/'Final_Technical_Report.html';s=report.read_text(encoding='utf-8')
    notice='<section style="border:3px solid #b76a44;padding:18px;background:#fff4e9"><h2>Validity audit: qualifications before thesis finalisation</h2><p>The figures below are preserved historical results. PRE02 memory replay bypasses full eligibility; C01 scope is absent during joint decoding. Primary common-ledger HFSL reconciles to716/716=100% for both policies;91.68% below is the original extended781-row state-check rate. Group coverage used the wrong unit although its value1 is unchanged. H1 numerical gains are narrow frozen-baseline observations, H2 is confounded/noninformative and H3 exposes an integration defect. Independent R005 evidence and complete R004 operational coverage are still missing.</p><p><a href="Formal_Completion_20261129/Targeted_Validity_Audit/Validity_Audit.md">Exact causes, stage-by-stage classifications and valid correction/rerun procedure</a>. No frozen implementation/results or approvals have been overwritten, no held-out tuning or new corrected experiment was performed.</p></section>'
    s=s.replace('<h1>Actual Chapter 5–6 experimental evidence</h1>','<h1>Actual Chapter 5–6 experimental evidence</h1>'+notice)
    report.write_text(s,encoding='utf-8')
    matrix='''# Current audited RQ/RO evidence status

The targeted validity audit qualifies the earlier programme summary. Original numerical files and the pre-audit matrix are preserved. Read `Formal_Completion_20261129/Targeted_Validity_Audit/Validity_Audit.md` before finalising Chapters5–6.

- **RQ1/RO1:** TP642/FP74/FN74,F1=89.6648% and numerical H1 inequalities are retained for the frozen source-family comparison. B1 has only invalid placeholders and B2 cannot recognise the stacked range header. Broad competitive superiority is unestablished; full confirmatory gate provenance is qualified.
- **RQ2/RO2:** Identical P1/B3 results are observed, but C01 lacks pre-decoder scope and every component/domain is noncompetitive. H2 is not demonstrated; this does not establish that constraints are ineffective. CVR0 is limited to confirmed counted HARD failures. Group-coverage value1 survives, but its registered unit is716 event-mention groups, not64 bootstrap dependency groups.
- **RQ3/RO3:** Implementation/execution defects prevent an end-to-end success claim. The same development page has11 memory CREATEs and0 full-adapter eligible events. Primary common-ledger HFSL is716/716=100% for both policies; the preserved716/781 is an extended guard-check statistic. Intent-risk/MC results remain descriptive; H3 fails. No mutation idempotence pass exists.
- **RQ4/RO4:** Validly initiated local condition fails recommendation coverage (CRC0/20):16 deadlines,4 fenced/schema-invalid completions. Final FC/usefulness remain unestablished pending actual independent checks/80 eligible ratings. H4 remains partially assessable and complete RO4 achievement is withheld.

PRE-01 approvals/Gold are reused under D2. PRE03 tau0.50 is mathematically correct under its registered criterion. R000 hash agreement does not fix the discovered semantic path mismatch or missing runner-seal coverage. R004 local contrast/parser failures, missing institutional/spoken-output evidence and R006 confounded ablations/current robustness gap are detailed in the audit. No new source review or signature requirement is introduced.
'''
    (H/'RQ_RO_Evidence_Gap_Matrix.md').write_text(matrix,encoding='utf-8')
    human=H/'Human_Action_Checklist.md';old=human.read_text(encoding='utf-8')
    human.write_text('''# Current audit qualification and remaining human actions

D1–D7 and completed HS/KQ Gold approvals remain in force. No repeated Gold review or extra signature is requested.

**Technical work is now also outstanding:** resolve the development11-versus0 calendar contract counterexample; correct primary HFSL/common-row and group-coverage units in versioned postprocessing; separate pre-decoder C01-scope repair from validation propagation; preserve new fingerprints and truthful post-exposure rerun labels. The exact procedure is already established in `Formal_Completion_20261129/Targeted_Validity_Audit/Validity_Audit.md`. These are technical responsibilities, not missing human confirmations. No core/evaluator fix or corrected experiment was performed by this audit.

**Genuine human/environment dependencies:** an actual claim/window checker independent of generator configuration; two original-method-eligible raters returning80 scores on the existing new-output bundles; authorised ten real institutional fixtures/session; actual spoken screen-reader observation. These previously listed actions remain unchanged below. Any proposal to change model/prompt/deadline, strengthen the baseline, or claim a fresh untouched confirmation after exposure needs an explicit prospective methodological disposition, not a backdated approval. No such change is applied here.

---
Preserved pre-audit human-action details (read with the qualification above):

'''+old,encoding='utf-8')
    handover=H/'Formal_Completion_20261129/Document_Chat_Handover.md';s=handover.read_text(encoding='utf-8')
    (OUT/'Before_Audit_Document_Chat_Handover.md').write_text(s,encoding='utf-8')
    handover.write_text('''# Read the validity audit before finalising

[Targeted stage-by-stage validity findings and correction procedure](Targeted_Validity_Audit/Validity_Audit.md) supersede unqualified claims in the preserved summary below. Primary R003 HFSL is100% on the716 common rows;91.68% uses65 extra background checks. PRE02 memory-path feasibility is not full-adapter feasibility; R002 lacks C01 context during search; R006 A1 is confounded. Do not portray implementation failures as general algorithmic negatives or finalise a fully confirmed programme. Original counts and source approvals are preserved; no corrected inference or model tuning was performed.

---
Preserved pre-audit execution summary:

'''+s,encoding='utf-8')
    # Same existing workbook structure, with statuses that expose current audit
    # qualifications rather than rewriting preserved numerical experiments.
    statuses=json.loads((H/'Formal_Completion_20261129/stage_status.json').read_text())
    updates={
        'PRE-01':('CLOSED / APPROVALS REUSED','20/29/65 pages;217/307/716 Gold; no split-group intersections.','D2 team verification retained. No repeated Gold review. Test predictions are now exposed.'),
        'PRE-02':('AUDIT: PATH DEFECT','8316/83160 memory-path results preserved. Cached DEV page:11 memory CREATEs versus0 full-adapter eligible.','End-to-end feasibility unestablished; fix/prove development path parity before any new grid.'),
        'PRE-03':('TAU0.50 / QUALIFIED','Numerical selection correct;302/307 accepted,27 errors; no extra5% validation cap.','Retain selection; downstream eligibility/implementation correction may require new bindings.'),
        'R000':('AUDIT: RELEASE QUALIFIED','7 releases share config/selection chain;13 targeted hash edges match.','Hash integrity does not prove path conformance or prospective sealing of every later runner.'),
        'R001':('COUNTS RETAINED / NARROW H1','F1=89.66%; B1 all520 placeholders; B2 no supported range header on65/65 pages.','3113 body words shared. Baseline portability and programme gate limitations qualify H1.'),
        'R002':('H2 NOT ESTABLISHED','721 singleton groups; no pre-decoder cohort/date/week scope;3841 unknown C01 pairs per method.','C01 optimisation not exercised. Group-coverage unit must be event-mention groups; value1 unchanged.'),
        'R003':('AUDIT: CONTRACT + UNIT DEFECT','Primary HFSL716/716=100% both policies. Old716/781=91.68% is extended background-check rate.','Stale validation blocks all operations. Keep adapter guards. UMR/mutation idempotence N/A.'),
        'R004':('PARTIAL / CAUSES SEPARATED','7 contrast boundary failures; TARC0/6 temporal matches and41 unresolved; native DPAPI success reused.','Real fixtures0/10 and spoken-output observation absent. Do not equate HTTP200 with extraction success.'),
        'R005':('VALID NEGATIVE / HUMAN GAPS','16 deadlines;4 fenced completions also omit no_window.20 fallbacks;CRC0/20. Tokenizer conformance20/20.','Do not relax schema/deadline or retry for success. Final FC and80 actual ratings remain absent.'),
        'R006':('ABLATIONS QUALIFIED','A1 changes parser/representation (236 unresolved); A2 is noninformative under singleton domains and wX=wR=0.','No current-system paired robustness. Historical degradation supplementary; no extra experiments run.')}
    for row in statuses:row['status'],row['work'],row['release']=updates[row['id']]
    with (OUT/'audit_stage_status.json').open('x',encoding='utf-8') as f:json.dump(statuses,f,indent=2)
    print('Published18 targeted findings, valid correction boundaries and qualified current handover. Frozen results/code untouched.')

if __name__=='__main__':main()
