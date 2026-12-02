"""Final selected-method freeze and source-first acquisition. No new development."""
from pathlib import Path
import sys,subprocess,shutil
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import read,save,sha,ref,files
OUT=ROOT/'outputs/Chapter56_Experiment_Handover/Research_Final_Freeze_20261201'
PRIVATE=ROOT/'data/private_review/Research_Final_Freeze_20261201'
P2=OUT.parent/'Research_Phase2_20261201';P3=OUT.parent/'Research_Phase3_20261201';P4=OUT.parent/'Research_Phase4_20261201'


def freeze():
    for parent in (P2,P3,P4):
        assert all(sha(ROOT/r['path'])==r['sha256'] for r in read(parent/'final_source_manifest.json')['source'])
    originals=OUT.parent/'Post_Exposure_Correction_20261129/approved_objective_wording.json'
    protocol={
        'version':'STAIR-final-selected-methods-v1','recorded_utc':datetime.now(timezone.utc).isoformat(),
        'status':'USER_AUTHORISED_METHOD_SELECTION_AND_CODE_FREEZE; NOT_DATASET_RELEASE_OR_INVENTED_SUPERVISOR_AGREEMENT',
        'original_RQ_RO':ref(originals),'research_identity':'All4 RQs/ROs retained. FastAPI/frontend, source-linked reconstruction, constraints, selective owner-approved calendars and grounded AI recommendations.',
        'method_selection':{
            'RQ1':'Retain Phase2 native source/body acquisition and P1. Historical B1/B2 retained; capable B2_v5 plus full-native and token-matched contrasts remain visible. Image-only source has no fabricated native text.',
            'RQ2':'Retain Phase2 deferred raw-clock alternatives and joint A01 axis consistency, with independent/interval-only matched controls. Original full-decoder P1/B3 retained separately. Do not call A01 evidence a pass for unchanged original H2.',
            'RQ3':'Retain Phase3 source-supported recovery, fresh reconstruction/source-rule/calendar revalidation, and selective policy. Same recovered candidate ledger/evidence, hard guards, explicit actual owner approval and adapter for selective versus forced-intent. Source ambiguity not guessed.2x2 separates recovery and selectivity; old no-recovery observations are acquisition contrasts.',
            'RQ4':'Select Phase3 BatchedRankingProvider with preference_packet=True,batch_mode=True, same local Qwen weights,30s warm deadline,zero retries,12-window cap. C1 facts, exact deterministic recommendation comparator and full grounded validator retained. Model genuinely chooses windows; it is not replaced by deterministic optimisation. Phase4 neural interpreter NOT_SELECTED; retain its failed results.'},
        'criteria':{
            'H1':'Both P1-minus-B1 and P1-minus-capable-B2 exact-event F1 gains>=.01 and paired95% lower bounds>0; field metrics and all false positives/omissions retained; token/evidence budget comparisons labelled.',
            'H2':'Original strict CVR reduction, recall lower bound>=-.02, mention-group coverage>=.95, precision/F1 loss<=.02, gross constraint loss<=.02 and original FFPR guard. A01 diagnostic requires positive paired full-event gain and fewer invalid intervals with same source alternatives; cannot replace original conjunctive verdict without actual applicable agreement.',
            'H3':'One validation-selected threshold, positive acceptance, coverage>=.80,zero accepted hard violations, risk below equal-volume expectation,>=950/1000 strict matched-volume wins and strict primary HFSL improvement over guarded matched forced intent. Original denominator/omission rules unchanged; zero-floor parity does not satisfy strict superiority.',
            'H3_components':'Report source recovery, selective ranking and combined effects separately in empty/existing-correct states, including wrong actions and missing required events. Retain Phase2 proposed H3a/H3b as explicitly prospective component analyses, not retrospective original-H3 rescue.',
            'H4':'20 source-verified complete schedules, outcome-independent selection. FC>=.95 in18/20,zero critical unsupported claims,OVR=0,CRC>=.80,no-window correctness1 where assessed,absolute AI usefulness median>=4,paired AI-minus-C1 median>=1. Strong AI-versus-active-deterministic superiority requires the already proposed practical margin>=1, not just valid JSON. Human scores and independent claim checks must be actual.',
            'RQ4_availability_preference':'Availability-only requests are separate from explicit structured preferences. No minimum-load result is reported as preference satisfaction. No free-language interpretation claim is made by the selected Phase3 method.'},
        'configuration':{'fixed_development_weights':[0,0,10000,1000,500,500,10000],
            'threshold':'Historical .5 retained for development only; independent validation selection must be recorded before new held-out predictions.',
            'selection_grid':'Existing registered grid8316configurations/10thresholds and runner preserved. Do not rerun unchanged development work; prior original-version PRE02 is not a false release certificate for a changed source/method version.'},
        'independent_protocol':{
            'source_first':True,'no_protected_predictions_before_release':True,
            'source_population':'Original represented timetable family. New term/HTML rendition is a proposed independent candidate, not silent replacement of approved Spring2026 formal data.',
            'eligibility':'Actual source provenance, permitted use, documented/unknown access history, dependency audit and D2-authorised source-first team Gold. Do not reinstate external Gold verification. A new URL or new intake alone does not prove historical non-exposure.',
            'sampling':'Source-based candidate inclusion, never model-error/window-quality selection. Preserve whole cohort and cross-listed-session dependencies. Same-source renditions stay together. No inference during source annotation.',
            'partitions':'Freeze dependency groups and eligible source allocation before predictions; do not transplant20/29/65 counts to a different-sized corpus or claim D1 automatically authorises a new term.',
            'cohort20':'Select20 eligible complete timetables by the existing seed20260905, before generation, without feasibility conditioning. No repeat review of unchanged old cohort.',
            'gates':['PRE01:new-source eligibility/actual Gold and source-derived oracle','PRE02:applicable development configuration binding','PRE03:independent validation-selected threshold','R000:actual source/code/config/test release seal','R001-R006:only branches with applicable actual prerequisites'],
            'statistics':{'paired_bootstrap':10000,'seed':20260905,'unit':'whole source dependency group, paired across methods;20 schedules for RQ4; repeated states/transforms not extra sample size'},
            'baseline_fairness':'Same admissible evidence within matched contrasts, shared candidates for constraint/selection ablations; retain stronger full-native B2 even if it narrows the gain.',
            'human':'Reuse exact unchanged Phase3 ratings and517 context-bound claim units only within their original source/output hashes. New sources/outputs do not inherit approvals/ratings.',
            'stop':'No new algorithm or prompt tuning. If future independent data do not show superiority, retain actual verdicts; do not search for failing controls.'},
        'approvals':'D1-D7 reused in their actual confirmed scopes. Current user instruction confirms final method selection. New term/rendition and substantive component-claim changes need actual applicable agreement; no dates/signatures/permission invented.',
        'benchmark':ref(P2/'Research_Standard_Comparison.md'),'thesis_modified':False}
    save(OUT/'Final_Methodology_Freeze.json',protocol)
    # Freeze the full current runtime/test/tool source, including rejected files
    # in the snapshot but explicitly not in the selected method.
    records=[]
    for path in files():
        target=PRIVATE/'selected_source_snapshot'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target);records.append(ref(path))
    save(OUT/'Selected_Implementation_Seal.json',{'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'working_tree':'Uncommitted source hashes/snapshot authoritative; no automatic Git commit/push.',
        'recorded_utc':datetime.now(timezone.utc).isoformat(),'method':ref(OUT/'Final_Methodology_Freeze.json'),
        'source':records,'snapshot':str(PRIVATE/'selected_source_snapshot'),
        'historical_manifests':[ref(p/'final_source_manifest.json') for p in (P2,P3,P4)],
        'model':ref(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json'),
        'independent_predictions_released':False})


if __name__=='__main__':globals()[sys.argv[1]]()
