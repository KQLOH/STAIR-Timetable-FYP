"""One prospective amendment and gated execution records; no core changes."""
from pathlib import Path
import sys,json
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT as FINAL,PRIVATE as FINALPRIVATE,read,save,ref,sha
OUT=FINAL/'Prospective_Execution_v1';PRIVATE=FINALPRIVATE/'Prospective_Execution_v1'


def prepare():
    groups=read(FINALPRIVATE/'Source_First_Review/Proposed_Dependency_Groups_v2.json')['groups']
    probe=next(g for g in groups if 'FA26-BCS-A' in g['source_classes'])
    remaining=[g for g in groups if g!=probe]
    text='''# AM-20261201-EXEC-01 — consolidated prospective execution amendment

Status: USER AUTHORISED preparation and non-formal technical work in the current request. Actual supervisor agreement for substantive prospective changes is NOT YET RECORDED. No approval date, signature, communication or new Gold review is invented. Existing D1–D7 and exact unchanged HS/KQ records remain valid in their original scope. This is one amendment, not a new research-development phase.

## M1 — disclosed historical selection

Reuse the original29 historical validation pages/307 unchanged D2 Gold records as POST_EXPOSURE_CALIBRATION. Preserve development-selected non-threshold parameters, selected Phase2/3 code, ten thresholds, coverage>=.80, positive acceptance,zero accepted hard violations and the original minimum-risk/higher-coverage/smaller-tau selection. Execute only the selected final pipeline; do not optimise rules, weights, models or prompts. Retain any infeasible result. Oldtau.50 is not assumed valid for this final version. Historical technical replay is user-authorised; until actual methodological agreement, any resulting operating point is PROVISIONAL_NOT_ACTIVE, not a formalPRE03pass or an independent-validation claim. No existing reference is replaced or reverified; the historical reference count is307.

Original§3.3/Table3.4 and Table3.9 require an honest revised selection/evaluation plan for adaptive exposure. Do not label this authentic historical data SYNTHETIC or INDEPENDENT_VALIDATION_CLAIM merely to fit an existing schema. Use a versioned experimental provenance envelope around the unchanged arithmetic. PRE02grid is not rerun unless an actual newly affected dependency requires it; no original-version pass is forged for a new version. The optional group-risk certificate is not added as an original acceptance requirement.

## M2 — development/test separation and source population

Retain the explicit format-probe's whole source-dependency group FA26-BCS-A/FA26-BCS-B as STANDARDISER_DEVELOPMENT_ONLY. Under current provisional groups this leaves38pages/24groups as candidate independent TEST_ONLY, with no new validation split. If source audit discovers additional linkage to the development group, exclude the entire linked component before release. Current group independence, source completeness and access-history eligibility are provisional, not approved facts.

The remaining sources were inspected for source-first proposals, not system predictions. Annotation/developer role overlap and prior knowledge of the source format are disclosed; personal blindness and unseen-template generalisation are NOT claimed. Standardiser development may read only the designated development copies and invented schema fixtures, never protected candidate files, annotations/Gold, candidate inference outputs or candidate-specific exceptions. Original sources remain immutable. No new source searching.

This is a proposed Fall2026web/browser-print external-validity/source-assisted extension, not a silent substitution for the approvedSpring2026class-body-title family or D1's20/29/65allocation. Changed source/group counts and precision are explicit. Applicable new source use, genuine history, D2 source-first verification and actual test seal are required before candidate predictions. Use all eligible remaining groups for testing; do not choose them by error or window results. NewRQ4cohort eligibility/selection must precede generation and retain20complete schedules without feasibility conditioning.

## M3 — common source-only standardisation factor

Implement only after actual agreement. Freeze a representation-only adapter on development data/fixtures. It may perform an exact code+explicit subgroup lookup in the source's own legend and provide a provenance-bound literal title expansion. No Gold file, fuzzy correction, invented value, teacher inference, source-absence override, confidence fabrication, candidate answer or institution date may enter it. Retain original code, every lecturer/venue/group string, every raw clock string, source cell spans and source ambiguity. Do not resolve AM/PM, assign event times/dates, repair collisions or construct typed event/candidate answers. Keep original bytes plus a reversible patch/provenance ledger. Fail closed on non-unique mappings.

Raw and standardised conditions remain paired; every baseline receives the same admissible source artifact/tokens within each condition. Keep the strongest full-nativeB2 and original baselines visible. All raw and derived source hashes and evidence locations are bound. The added source association is an upstream experimental intervention even when the decoder is unchanged. Standardised results support only the explicitly amended source-assisted task, not unchanged rawOCR superiority. No claim is made that the frozen body parser can acquire newly source-present lecturer fields; such failure must remain visible. Do not modify the core to overcome it. If strict common lossless representation cannot satisfy these boundaries, record the standardised condition unavailable rather than force compatibility.

## M4 — RQ3 attribution and independent release

Preserve the selected recovery/revalidation and both calendar safeguards. Selective and forced-intent comparisons share identical recovered evidence/candidates, mandatory source/approval/adapter gates, calendar initial state and oracle. Recovery on/off is a separately labelled component ablation, never the weakened primary policy comparator. Both empty and existing-correct states retain wrong actions and missing required events. Source-absent fields are not errors; shared mandatory rejections are not incremental abstention benefit.

Keep originalH3coverage>=.80,zero accepted hard violations,positive volume,risk below exact equal-volume expectation,>=950/1000strict matched-volume wins and strict primaryHFSLcomparison. RNGPCG64seed20260907,ascending ledgerID order,complete permutations of all common rows,refusals retained. Prespecify uncertainty slices using domain multiplicity/recovery refusal/score ties, not Gold-error selection. If all recovered methods have zero loss/tied scores, report no observed incremental opportunity; no artificial errors or guard weakening. New component interpretations do not retroactively pass originalH3.

Historical29-page comparisons may be executed as exposed technical/selection evidence, never new independent test results. Candidate raw/standardised experiments require actual agreement, verified Gold, eligibility, derived-source seal, final threshold freeze and actual branch release. Do not bypass Spring2026-specific verifier constraints to force new-source release.

## M5 — parallel RQ4/R004 and evidence

Proceed independently with unchanged20schedule Phase3 outputs, eligible actual80primary ratings,517context-bound independent claim checks, and40additional active-comparator ratings only under actual applicable scope. Reuse original output hashes and1474occurrence mappings; missing judgements stay missing. OriginalH4criteria, schedule bootstrapPCG64seed20260909 and no-windowN/A limitations remain. Existing D2team Gold approval is not a human usefulness rating or independent claim lock.

Reuse completedR004privacy/contrast/safety/TARCchecks and portable browser verifications. Actual10authorised institutional fixtures and actual spoken screen-reader observations remain external inputs; no credentials or fabricated observations. Reproducibility/package checks are not new formal performance evidence.

OriginalH1/H2/H3/H4criteria,all fourRQ/ROidentity,competitive baselines,safety controls and the academic benchmark remain. Group bootstrapseed20260905/10000replicates; changes in population or source assistance limit the corresponding claims. No thesis edits. Failure/infeasibility/negative findings are retained. No further tuning cycle.
'''
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'Consolidated_Prospective_Amendment.md').open('x',encoding='utf-8') as stream:stream.write(text)
    save(OUT/'Amendment_Agreement_Status.json',{'amendment_id':'AM-20261201-EXEC-01',
        'amendment':ref(OUT/'Consolidated_Prospective_Amendment.md'),'user_authorised_preparation_and_provisional_historical_work':True,
        'actual_supervisor_agreement':'NOT_PROVIDED','actual_agreement_date':None,'signature_required':False,
        'substantive_standardiser_implementation_allowed':False,'protected_candidate_inference_allowed':False,
        'formal_new_threshold_activation_allowed':False,'historical_scope':'PROVISIONAL_POST_EXPOSURE_TECHNICAL_REPLAY_ONLY'})
    save(OUT/'Prospective_Source_Separation.json',{'development_group':probe,'test_candidate_groups':remaining,
        'candidate_test_pages':sum(len(g['source_classes']) for g in remaining),'candidate_test_groups':len(remaining),
        'source_group_eligibility':'PROVISIONAL; additional linkage/actual verification can reduce this frame.',
        'candidate_Gold_values_used_for_development':False,'predictions_opened':False,
        'known_exposure':'Full source-first proposals exist; explicit probe examples are excluded conservatively. No personal blindness or unseen-template claim.'})
    # Separate physical development copies. No protected source is copied here.
    import shutil
    for name in probe['source_classes']:
        source=FINALPRIVATE/'new_intake_sources'/(name+'.html');target=PRIVATE/'standardiser_development'/(name+'.html')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    print('One amendment prepared; actual agreement remains unrecorded. Candidate test separation:',len(remaining),'groups.')

if __name__=='__main__':globals()[sys.argv[1]]()
