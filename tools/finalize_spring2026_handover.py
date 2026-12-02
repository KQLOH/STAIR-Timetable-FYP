"""Export registered trace units and guide matrices from actual corrected runs."""
import csv,json,shutil,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_corrected_execution import OUT,H,PRIVATE,read,save,ref,file_sha256
from tools.summarize_spring2026_corrections import csvfile
from backend.reconstruction.models import digest
from backend.calendar.models import Snapshot

def jsonl(path,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x',encoding='utf-8') as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
def main():
    rows=sorted([r for p in (PRIVATE/'test').glob('page_*/decoded.json') for r in read(p)['routing']],key=lambda r:r['ledger_id'])
    calendar=read(OUT/'R003/results.json');stats=read(OUT/'final_registered_metrics.json');summary=read(OUT/'final_execution_summary.json')
    csvfile(OUT/'R003/common_ledger.csv',[{k:r[k] for k in ('ledger_id','page_id','group_id','revision_digest','score','gate_passed','hard_violation','unresolved_soft_issue','review_eligible','exact_event_correct')} for r in rows])
    ranks=np.load(OUT/'R003/MC_rankings.npz');assert list(ranks['ledger_ids'])==[r['ledger_id'] for r in rows]
    bad=np.array([not r['exact_event_correct'] for r in rows]);k=calendar['accepted_intents'];errors=bad[ranks['rankings'][:,:k]].sum(axis=1)
    csvfile(OUT/'R003/matched_volume_risk.csv',[{'draw':i,'k':k,'incorrect':int(e),'risk':float(e/k),'P1_strict_win':bool(e>calendar['incorrect_intents'])} for i,e in enumerate(errors)])
    save(OUT/'R003/MC_reporting.json',{'rankings':ref(OUT/'R003/MC_rankings.npz'),'strict_wins':int((errors>calendar['incorrect_intents']).sum()),
        'incorrect_intents_min':int(errors.min()),'incorrect_intents_max':int(errors.max()),'incorrect_intents_mean':float(errors.mean()),
        'exact_equal_volume_expected_risk':int(bad.sum())/len(rows),'P1_risk':calendar['risk'],'rankings_reused_not_redrawn':True})
    source_rows=[];initial=[];reconciliation=[];traces=[];mutation_links=[]
    for path in sorted((PRIVATE/'calendar').glob('page_*.json')):
        data=read(path);policy=data['policy'];page=data['page'];preview=data['preview'];outcomes=data['outcomes']
        zero=Snapshot(sandbox_id='test:pre02-memory',scope='TEST_ONLY',calendar_version=0,entries=())
        assert preview['snapshot_digest']==zero.checksum()
        initial.append({'page':page,'policy':policy,'entries_digest':digest([]),'snapshot_digest':preview['snapshot_digest'],'source_initial_empty_verified':True})
        actionable={o['operation_key'] for o in preview['operations'] if o['action'] in {'CREATE','UPDATE'}}
        confirmed={o['operation_key'] for o in outcomes if o['status']=='CONFIRMED'}&actionable
        approved=set(data['approval']['operation_keys']) if data['approval'] else set()
        assert confirmed<=approved
        mutation_links.append({'page':page,'policy':policy,'confirmed_mutations':len(confirmed),'unapproved_mutations':len(confirmed-approved)})
        assert len(confirmed)==data['successful_mutations']
        source_rows.extend({'page':page,'policy':policy,**r} for r in data['common_rows'])
        reconciliation.append({'page':page,'policy':policy,'common_rows':len(data['common_rows']),
            'harmful':sum(r['harmful'] for r in data['common_rows']),'confirmed_mutations':len(confirmed),
            'approval_id':data['approval']['approval_id'] if data['approval'] else None,'repeat_duplicate_suppression':data['mutation_idempotence'],
            'actual_raw':path.relative_to(ROOT).as_posix()})
        traces.append({'page':page,'policy':policy,'actual_approval':data['approval'] is not None,
            'operations':[{k:op[k] for k in ('operation_key','action','candidate_id','reason_codes')} for op in preview['operations']],
            'raw':ref(path)})
    assert all(len([r for r in source_rows if r['policy']==p])==716 for p in ('P1','B4'))
    assert {r['ledger_id'] for r in source_rows if r['policy']=='P1'}=={r['ledger_id'] for r in rows}
    jsonl(OUT/'R003/oracle_and_observed_common_rows.jsonl',source_rows)
    jsonl(OUT/'R003/policy_and_adapter_traces.jsonl',traces)
    save(OUT/'R003/initial_state_digests.json',initial)
    csvfile(OUT/'R003/sandbox_reconciliation.csv',reconciliation)
    save(OUT/'R003/mutation_approval_linkage.json',{'verified_confirmed_mutations':sum(r['confirmed_mutations'] for r in mutation_links),
        'unapproved_mutations':sum(r['unapproved_mutations'] for r in mutation_links),'pages_and_policies':mutation_links,
        'approval_disclosure':'Actual bound automated D7 research approvals, not fabricated personal human approvals.'})
    parity=[];matches=[];coverage=[]
    for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
        p=read(path);b=read(path.with_name('B3.json'));assert b['parity']
        parity.append({'page':path.parent.name,'graph_and_base_score_parity':b['parity']})
        for method,d in [('P1',p),('B3',b)]:
            matches.extend({'page':path.parent.name,'method':method,'prediction_id':pred,'reference_id':refid} for pred,refid in d['metrics']['exact_pairs'])
            coverage.append({'page':path.parent.name,'method':method,'emitted_event_groups':len(d['predictions']),
                'eligible_event_mention_groups':len(p['routing']),'coverage':len(d['predictions'])/len(p['routing'])})
    jsonl(OUT/'R002/parity.jsonl',parity);jsonl(OUT/'R002/event_matches.jsonl',matches)
    jsonl(OUT/'R002/lost_reference_trace.jsonl',[]);csvfile(OUT/'R002/coverage.csv',coverage)
    wording=read(OUT/'approved_objective_wording.json');rq=[];ro=[]
    rqverdict=['Supported','Not Supported','Not Supported','Not Supported']
    roverdict=['Partially Achieved','Achieved','Achieved','Partially Achieved']
    answers=[
        'P1 exact F1 89.6648%, versus zero for these frozen B1/B2 implementations. Numerical H1 margins/intervals pass.',
        'No observed P1/B3 difference: CVR0, F1 identical, group coverage716/716, FFPR0/1652. H2 strict reduction fails.',
        'Intent risk68/710 versus74/716 expectation;1000 strict MC wins. Final HFSL74/716 for both policies, so H3 strict improvement fails.',
        '20 initiated local cases yield20 facts-only fallbacks and CRC0/20. Independent FC/usefulness remain unassessed.']
    boundaries=[
        'D1 replaces original Spring2024 wording with Spring2026. Unsupported stacked-header comparators and exposed corrective evaluation limit broader strong-baseline claims.',
        'Matched retained domains are largely single-valued; no positive effect/general irrelevance conclusion. Synthetic conflict control confirms C01 activation.',
        'D3/D7 controlled dates/local sandbox; automated approvals are not participant burden. UMR0 does not imply correct payloads. Source-state controls and seven adverse tests are secondary.',
        'D2/D3/D6 apply. Two eligible independent raters and a non-originating claim/window checker are still required; no-window0/0 and OVR0/0 are N/A.']
    for i in range(4):
        rq.append({'RQ':wording['RQ']['RQ'+str(i+1)],'Primary evidence':f'R00{[1,2,3,5][i]} corrected/reused actual results',
            'Secondary/validity evidence':boundaries[i],'Decision rule':stats['verdicts'][i]['hypothesis']+' original registered joint conditions',
            'Verdict':rqverdict[i],'Limited answer':answers[i],'Limitation':boundaries[i]})
        ro.append({'Objective':wording['RO']['RO'+str(i+1)],'Predefined criterion':'Original RO wording and Chapter3 protocol, with recorded D1-D7 amendments; evaluation completion is distinct from hypothesis improvement.',
            'Chapter 5 evidence':answers[i],'Validity or uncertainty evidence':boundaries[i],'Verdict':roverdict[i],
            'Reasoning and boundary':[
                'Development/comparison and uncertainty reports exist, but the intended capable-baseline comparison and fresh confirmatory strength are limited.',
                'The matched intervention is executed and its observed zero contribution/loss, violations, duplicates, recall and coverage are reported. An evaluation objective can be achieved with a negative H2 result.',
                'The approved local controlled evaluation reports coverage, risk, routing, automated request/confirmation counts and actual calendar end states. It does not establish improved safety or human workload reduction.',
                'The frozen20-schedule generation/fallback comparison is executed; final factuality and paired usefulness cannot be completed without the specified actual checks/ratings.'][i]})
    csvfile(OUT/'Guide_RQ_Evidence_Matrix.csv',rq);csvfile(OUT/'Guide_RO_Achievement_Matrix.csv',ro)
    recommendations=[]
    for finding,action,response,evidence,dependency,criterion in [
        ('Frozen B2 cannot parse stacked headers','Prospectively evaluate an appropriately registered capable comparator','Clarify comparator portability rather than silently improve this test baseline','Fresh eligible data and frozen comparator protocol','Future study; not a prerequisite for reporting current zeros','Complete comparator events and matched acquisition/evaluator checks'),
        ('P1 and B3 have identical single-valued choices','Use a future prospectively frozen source population with genuine alternatives','Estimate constraint contribution where intervention has opportunity','Source-supported competing candidates, same matched controls','New prospective study; no tuning on these test answers','Matched CVR/recall/coverage and lost-valid guards reported'),
        ('P1/B4 final HFSL both10.3352%','Investigate ranking evidence on future development data','Reduce incorrect/missing final states without relaxing guards','Source confidence/routing conformance and a new locked evaluation','Future development and prospective evaluation','Predefined H3 conditions including strict HFSL difference'),
        ('Source-correct older revisions trigger metadata-only updates','Separate remote event semantics from provenance updates in a future version','Reduce unnecessary confirmation/mutation burden','Development revision/lineage/NOOP tests and new version binding','Future change; no correction silently applied to current results','Correct state retained with justified action accounting'),
        ('Local generator delivers no valid recommendations','Evaluate a separately approved provider/runtime condition','Improve delivery without hiding original model failures','New frozen runtime/model and all20-schedule accounting','Future study; current20 failures remain final','Report CRC, schema, facts and all failed attempts'),
        ('Final R005 human evidence absent','Complete existing checker/rater bundles','Lock FC/usefulness under original eligibility','20 actual checks and80 original ratings','Eligible non-originating checker/two eligible raters','No blank final rating/claim dispositions'),
        ('Real retrieval0/10 and no spoken accessibility observation','Execute the authorised existing fixtures and spoken-output audit','Complete cross-cutting operational evidence','Actual redacted retrieval traces and observed speech','Permitted institutional session and actual operator','Ten expected/actual outcomes; documented spoken labels/status')]:
        recommendations.append(dict(zip(('Finding or limitation','Recommendation or future work','Intended response','Additional evidence required','Feasibility or dependency','Success criterion'),(finding,action,response,evidence,dependency,criterion))))
    csvfile(OUT/'Guide_Recommendations_to_Limitations.csv',recommendations)
    sections=[
        ('5.1','Introduction','State original RQs, approved amendments and original-versus-corrective evidence boundary.'),
        ('5.2','Experimental Setup Recap','Use five-column planned/Chapter4-selected/executed matrix; actual freeze and parameters/tau.'),
        ('5.3','Results','Introduce actual tables with denominators, units, missing/failed conditions and run IDs.'),
        ('5.3.1','Main Comparison','extraction_comparison.csv;R001_R002/results.json;R003/results.json;R005 original generation_results.json'),
        ('5.3.2','Quantitative Analysis','final_registered_metrics.json;paired intervals;MC_reporting.json;no invented human statistics'),
        ('5.4','Component or Ablation Analysis','R006/ablations.json;paired A1/A2 intervals;same-builder and common-crop boundary'),
        ('5.5','Robustness or Sensitivity Analysis','R006/robustness_results_v2.json;robustness_metrics_v2.csv;registered threshold sensitivity'),
        ('5.6','Error and Failure Analysis','error_analysis.json;per_rule_violations.csv;R003 raw trace index;R005 source responses'),
        ('5.7','Discussion','Explain true null/negative findings separately from repaired implementation/execution defects.'),
        ('5.8','Answers to Research Questions and Chapter Summary','Guide_RQ_Evidence_Matrix.csv;exact approved wording and limited answers'),
        ('6.1','Introduction','Summarise the evaluated artefact and evidence scopes.'),
        ('6.2','Achievement of Research Objectives','Guide_RO_Achievement_Matrix.csv;do not equate negative H2/H3 with an unexecuted evaluation.'),
        ('6.3','Research Contributions','Implemented source-state/validation/adapter controls and measured outcomes, with limits.'),
        ('6.4','Limitations','Weak comparator portability;cached versus fresh OCR;controlled local dates;post-exposure corrections;human/external gaps.'),
        ('6.5','Recommendations and Future Work','Guide_Recommendations_to_Limitations.csv;six exact guide columns'),
        ('6.6','Final Conclusion','No blanket claim all RQs supported/all objectives fully achieved.')]
    csvfile(OUT/'Section_Evidence_Map.csv',[{'section':a,'heading':b,'evidence_and_writing_instruction':c} for a,b,c in sections])
    findings=read(H/'Formal_Completion_20261129/Targeted_Validity_Audit/findings.json');resolutions=[]
    stage_status={r['id']:r for r in read(OUT/'correction_stage_status.json')}
    for i,f in enumerate(findings,1):
        s=stage_status[f['stage']]
        resolutions.append({'finding':i,'stage':f['stage'],'audit_classification':f['classification'],
            'resolution':s['status'],'actual_evidence':s['work'],'remaining_boundary':s['release']})
    csvfile(OUT/'Audit_18_Findings_Resolution.csv',resolutions)
    snapshot=PRIVATE/'implementation_snapshot';snapshot.mkdir(exist_ok=True)
    freeze=read(OUT/'corrected_code_freeze.json');files=[]
    for r in freeze['files']:
        source=ROOT/r['path'];assert file_sha256(source)==r['sha256']
        dest=snapshot/r['path'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest);files.append(r)
    additions=['tools/spring2026_support_replication_v2.py','tools/score_spring2026_robustness_v2.py','tools/score_spring2026_robustness_v3.py',
        'tools/spring2026_robustness_corrective.py','tools/score_spring2026_robustness_correction.py',
        'tools/spring2026_calendar_reference_fixtures.py','tools/spring2026_character_evidence_probe.py',
        'tools/summarize_spring2026_corrections.py','tools/finalize_spring2026_handover.py',
        'frontend/index.html','frontend/student-review-controls.css','tests/test_calendar_context_correction.py']
    for name in additions:
        p=ROOT/name;dest=snapshot/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);files.append(ref(p))
    save(OUT/'reproducibility_source_snapshot.json',{'directory':snapshot.relative_to(ROOT).as_posix(),'files':files,
        'interpretation':'Original corrected code freeze plus separately bound execution/UI/encoding adapters and final analysis sources. Later addenda are not backdated into the initial freeze.',
        'data_and_secrets_copied':False})
    # Append guide matrices and remaining burden caveat to the existing evidence.
    instructions=OUT/'Document_Chat_Writing_Instructions.md'
    with instructions.open('a',encoding='utf-8') as f:f.write('\n\nThe completed guide-format matrices are `Guide_RQ_Evidence_Matrix.csv`, `Guide_RO_Achievement_Matrix.csv` and `Guide_Recommendations_to_Limitations.csv`; all16 headings are mapped in `Section_Evidence_Map.csv`. RO achievement is explicitly separated from H1–H4 support. `R003/routing_and_confirmation_burden.json` contains actual request/routing counts: approvals are automated D7 research actions, not participant workload. Source-derived initial-state controls retain the negative finding that11 already-correct old revisions trigger metadata updates; fresh identical-revision previews are11 NO_OPs. No changes to that planner behaviour were silently applied. `Audit_18_Findings_Resolution.csv` accounts for every original finding.\n')
    report=H/'Final_Technical_Report.html'
    with report.open('a',encoding='utf-8') as f:f.write('<h2>Final objective and validity mapping</h2><p><a href="Post_Exposure_Correction_20261129/Guide_RO_Achievement_Matrix.csv">RO achievement matrix</a> · <a href="Post_Exposure_Correction_20261129/Guide_RQ_Evidence_Matrix.csv">RQ evidence matrix</a> · <a href="Post_Exposure_Correction_20261129/Audit_18_Findings_Resolution.csv">All18 finding dispositions</a> · <a href="Post_Exposure_Correction_20261129/error_analysis.json">Traceable error analysis</a></p><p>Fresh clean OCR F1=98.62%, JPEG40=94.01%, blur/half-size=0. These are development robustness results, distinct from cached PRE02 F1=100%. Source-correct older calendar revisions cause metadata-only updates; exact-revision repeats are NO_OP. Automated D7 approvals do not establish participant workload.</p><img alt="Development robustness" src="Post_Exposure_Correction_20261129/R006/5_5_robustness_v2.png">')
    print(json.dumps({'all18_findings_mapped':len(resolutions),'guide_sections':len(sections),'approval_linked_mutations':sum(r['confirmed_mutations'] for r in mutation_links),
        'actual_common_rows_per_policy':716,'snapshot_files':len(files),'RO_verdicts':roverdict}),flush=True)
if __name__=='__main__':main()
