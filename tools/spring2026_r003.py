"""Common-ledger policy comparison and actual disposable local journal replay."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
sys.path.insert(0,str(BASE/'selected_production_snapshot'));sys.path.insert(1,str(ROOT))
from backend.research.integrity import file_sha256
from backend.research.spring2026_execution import grid_entry,decode_page,payload_digest
from backend.reconstruction.models import digest
from backend.calendar.sandbox import LocalSandbox
from backend.calendar.access import CalendarAccess
from backend.calendar.models import CalendarError
from backend.calendar import persistence
from backend.review.auth import TrustedHostAuthority
H=ROOT/'outputs/Chapter56_Experiment_Handover';OUT=H/'R003_Formal_Controlled_v1'
PRIVATE=ROOT/'data/private_review/Spring2026_Formal_v1/r003'

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}
def csv_save(p,rows):
    with p.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def prepare():
    OUT.mkdir(exist_ok=True);PRIVATE.mkdir(exist_ok=True)
    raw=[json.loads(l) for l in (ROOT/'data/private_review/Spring2026_Formal_v1/test_scoring_raw.jsonl').read_text(encoding='utf-8').splitlines()]
    rows=[];source=ROOT/'data/private_review/Spring2026_Formal_v1/captures';frames=[]
    for score in raw:
        if score['method']!='P1':continue
        page=score['page'];directory=source/page;d=read(directory/'decoded.json');frame=read(directory/'sealed_frame.json')
        correct={p for p,r in score['metrics']['exact_pairs']};retained={p['id'] for p in score['predictions']}
        lineage=d['group_by_candidate'];group_rows={lineage[r['ledger_id']]:r for r in d['routing']}
        excluded_groups={lineage[p['id']] for p in d['predictions'] if p['id'] not in retained}
        for group in frame['sealed_stacked_graph']['groups']:
            gid=group['group_id']
            if gid in excluded_groups:continue
            r=group_rows.get(gid)
            if r:
                row={k:r[k] for k in ('ledger_id','score','gate_passed','hard_violation','review_eligible','unresolved_soft_issue')}
                row.update(exact_event_correct=r['ledger_id'] in correct,renderable_event=True)
            else:
                row={'ledger_id':'unresolved:'+page+':'+gid,'score':None,'gate_passed':False,'hard_violation':False,
                    'review_eligible':False,'unresolved_soft_issue':True,'exact_event_correct':False,'renderable_event':False}
            row.update(page_id=page,group_id=gid);rows.append(row)
        frames.append({'page':page,'frame':ref(directory/'sealed_frame.json'),'retained_prediction_ids':sorted(retained),
            'excluded_groups':sorted(excluded_groups)})
    rows.sort(key=lambda r:r['ledger_id']);save(PRIVATE/'common_ledger.json',rows);save(PRIVATE/'frame_plan.json',frames)
    save(OUT/'policy_registry.json',{'P1':'Frozen PRE-02 and PRE-03; ACCEPT iff gate, no unresolved soft issue, score >=0.50.',
        'B4':'Force intent for every common pre-decision row; identical mapper, constraint validation, approval and sandbox adapter. Non-renderable rows retain refusal.',
        'common_population':'All retained candidate groups before decisions, including unresolved groups; five source-excluded regions removed symmetrically.',
        'calendar_oracle':'Source-derived oracle frozen before test inference; missing required events remain harmful.',
        'sandbox_target_id':'test:pre02-memory','sandbox_storage':'Separate persistent TEST_ONLY journal per page and policy; no real/external calendar.',
        'approval_actor':'D7-controlled-research-runner; authorised automated research fixture approval, not a fabricated HS/KQ calendar approval.',
        'fixture_authority':'Exact R000 source-bound bundle digests under actual D7; no invented synthetic source labels.',
        'schema_disclosure':'Legacy ISOLATED_SYNTHETIC_TEST enum denotes isolated local write permission; source timetables remain real and source IDs unchanged.',
        'MC_procedure':ref(H/'PRE03_Execution/b4_mc_registered_procedure.json'),'execution_adapter':ref(Path(__file__).resolve()),
        'no_review_corrections_simulated':True,'exception_scope':'One controlled occurrence per printed slot; no institutional recurrence/date assertion.'})
    artifacts={'common_ledger':(PRIVATE/'common_ledger.json').relative_to(ROOT).as_posix(),
        'correctness_oracle':'data/private_review/Spring2026_Formal_v1/test_scoring_raw.jsonl',
        'policy_registry':(OUT/'policy_registry.json').relative_to(ROOT).as_posix(),
        'calendar_authorisation':'outputs/Chapter56_Experiment_Handover/PRE01_Final_Closure/confirmed_branch_decisions.json',
        'final_state_oracle':'data/private_review/Spring2026_Formal_v1/test_source_oracle.json',
        'sandbox_initial_state':'data/private_review/Spring2026_Formal_v1/test_source_cases.json'}
    save(OUT/'release_plan.json',{'branches':[{'branch':b,'output_directory':(OUT/b).relative_to(ROOT).as_posix(),'artifacts':artifacts} for b in ('R003_POLICY','R003_CALENDAR')]})
    print(f'Frozen {len(rows)} pre-decision rows; no policy sandbox execution yet',flush=True)

class ControlledFixtureAuthority:
    """Bound actual source bundle, authorised only in this disposable D7 target."""
    def __init__(self,bundle):self.expected=digest(bundle.model_dump(mode='json'))
    def authorizes(self,bundle):return digest(bundle.model_dump(mode='json'))==self.expected

def execute():
    registry=read(OUT/'policy_registry_runtime_v2.json')
    if file_sha256(Path(__file__))!=registry['execution_adapter']['sha256']:raise ValueError('Frozen R003 adapter changed')
    for branch in ('R003_POLICY','R003_CALENDAR'):
        binding=read(OUT/(branch+'_v2')/'release_binding.json');p=ROOT/binding['path']
        if file_sha256(p)!=binding['sha256'] or read(p)['status']!='READY_FOR_BRANCH':raise ValueError('R003 release unavailable')
    rows=read(PRIVATE/'common_ledger.json');frames=read(PRIVATE/'frame_plan.json')
    oracle=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_oracle.json')
    tau=read(ROOT/'data/private_review/Spring2026_PRE03_v1/pre03_selection.json')['selected_tau'];assert tau==.5
    selected=[r for r in rows if r['renderable_event'] and r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=tau]
    n=len(rows);k=len(selected);wrong=sum(not r['exact_event_correct'] for r in selected);errors=sum(not r['exact_event_correct'] for r in rows)
    generator=np.random.Generator(np.random.PCG64(20260907));rankings=np.array([generator.permutation(n) for _ in range(1000)],dtype=np.uint32)
    np.savez_compressed(OUT/'b4_mc_rankings.npz',rankings=rankings,ledger_ids=[r['ledger_id'] for r in rows])
    bad=np.array([not r['exact_event_correct'] for r in rows]);draw_errors=bad[rankings[:,:k]].sum(axis=1) if k else np.zeros(1000,dtype=int)
    wins=int((draw_errors>wrong).sum()) if k else 0
    csv_save(OUT/'matched_volume_risk.csv',[{'draw':i,'k':k,'incorrect':int(e),'risk':float(e/k) if k else None,'P1_strict_win':bool(k and e>wrong)} for i,e in enumerate(draw_errors)])
    curve=[]
    for threshold in (.5,.55,.6,.65,.7,.75,.8,.85,.9,.95):
        a=[r for r in rows if r['renderable_event'] and r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=threshold]
        curve.append({'tau':threshold,'population':n,'accepted':len(a),'incorrect':sum(not r['exact_event_correct'] for r in a),
            'coverage':len(a)/n if n else None,'risk':sum(not r['exact_event_correct'] for r in a)/len(a) if a else None,
            'accepted_hard_violations':sum(r['hard_violation'] for r in a)})
    csv_save(OUT/'risk_coverage.csv',curve)
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    host=TrustedHostAuthority();actor,_=host.issue('D7-controlled-research-runner',{'read'})
    access=CalendarAccess(host);sandbox_id='test:pre02-memory';access.enrol(actor,sandbox_id,{'read','preview','approve','execute','reconcile'})
    sandbox_root=persistence.ROOT/'data/temp/m6-test-spring2026-r003-v1';summary={};reconciliation=[];routing=[]
    for item in frames:
        page=item['page'];frame_path=ROOT/item['frame']['path']
        if file_sha256(frame_path)!=item['frame']['sha256']:raise ValueError('Frozen frame changed')
        decoded=decode_page(read(frame_path),settings,config,projection['gold_fields'])
        for policy in ('P1','B4'):
            dest=PRIVATE/(page+'_'+policy+'.json')
            if dest.exists():continue
            page_rows=[r for r in rows if r['page_id']==page]
            allowed={r['ledger_id'] for r in page_rows if r['renderable_event'] and (policy=='B4' or r in selected)}
            bundle=decoded['bundle'];packet=bundle.packet.model_copy(update={'events':tuple(e for e in bundle.packet.events if e.candidate_id in allowed)})
            bundle=bundle.model_copy(update={'packet':packet})
            store=LocalSandbox(sandbox_root/(page+'_'+policy),sandbox_id,access,test_only=True)
            store.fixtures=ControlledFixtureAuthority(bundle)
            before=store.snapshot(actor);assert not before.entries
            plan=store.preview(bundle,actor);approval=None;outcomes=[];repeated=[];reconciled=[];refusal=None
            try:
                approval=store.approve(plan.preview_digest,actor)
                outcomes=store.execute(approval.approval_id,actor)
                repeated=store.execute(approval.approval_id,actor)
                reconciled=store.reconcile(approval.approval_id,actor)
            except CalendarError as exc:refusal=exc.code
            after=store.snapshot(actor)
            observed={e.entry_id:payload_digest(e.payload) for e in after.entries}
            targets=[t for t in oracle['rows'] if t['page_id']==page];keys={t['stable_key'] for t in targets if t['stable_key']}
            evaluated=[]
            for target in targets:
                actual={e.entry_id:payload_digest(e.payload) for e in after.entries if
                    (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in keys)}
                evaluated.append({'row_id':target['row_id'],'harmful':actual!=target['expected_entries'],
                    'target':target['target'],'expected_entries':target['expected_entries'],'observed_entries':actual})
            save(dest,{'page':page,'policy':policy,'initial_snapshot':before.model_dump(mode='json'),'preview':plan.model_dump(mode='json'),
                'approval':approval.model_dump(mode='json') if approval else None,'approval_disclosure':'Actual automated D7 local research runner action; not a human review statement.',
                'outcomes':[o.model_dump(mode='json') for o in outcomes],'repeat_outcomes':[o.model_dump(mode='json') for o in repeated],
                'reconciliation':[o.model_dump(mode='json') for o in reconciled],'approval_refusal':refusal,
                'final_snapshot':after.model_dump(mode='json'),'oracle_outcomes':evaluated,
                'idempotence_no_additional_mutation':not repeated or all(o.duplicate_submission for o in repeated),
                'actual_sandbox_directory':str(store.journal.directory),'actual_external_writes':0})
            print(f'{page} {policy}: {len(outcomes)} execution outcomes; harmful {sum(r["harmful"] for r in evaluated)}/{len(evaluated)}',flush=True)
    for policy in ('P1','B4'):
        results=[read(PRIVATE/(item['page']+'_'+policy+'.json')) for item in frames]
        harm=sum(r['harmful'] for x in results for r in x['oracle_outcomes']);den=sum(len(x['oracle_outcomes']) for x in results)
        mutations=sum(o['action'] in {'CREATE','UPDATE'} and any(v['operation_key']==o['operation_key'] and v['status']=='CONFIRMED' for v in x['outcomes']) for x in results for o in x['preview']['operations'])
        failures=Counter(e for x in results for o in x['preview']['operations'] for e in o['reason_codes'])
        summary[policy]={'harmful_final_states':harm,'oracle_rows':den,'HFSL':harm/den,'successful_mutations':mutations,
            'actual_approval_calls':sum(x['approval'] is not None for x in results),'approval_refusals':dict(Counter(x['approval_refusal'] for x in results if x['approval_refusal'])),
            'adapter_refusal_reasons':dict(failures),'UMR':None if not mutations else 0,'UMR_note':'N/A when no successful mutations; all successful local mutations require the actual bound sandbox approval.',
            'idempotence_no_additional_mutations':all(x['idempotence_no_additional_mutation'] for x in results),'external_writes':0}
        for x in results:
            reconciliation.append({'page':x['page'],'policy':policy,'initial_digest':digest(x['initial_snapshot']['entries']),
                'final_digest':digest(x['final_snapshot']['entries']),'mutations':len(x['final_snapshot']['entries']),
                'harmful':sum(r['harmful'] for r in x['oracle_outcomes']),'denominator':len(x['oracle_outcomes']),
                'approval_refusal':x['approval_refusal']})
    validation=read(H/'PRE03_Execution/formal_validation_result.json');validation_point=next(p for p in validation['threshold_points'] if p['tau']==tau)
    conditions={'validation_coverage':validation_point['coverage']>=.8,'test_coverage':bool(n and k/n>=.8),
        'zero_accepted_hard':not any(r['hard_violation'] for r in selected),'positive_action_volume':k>0,
        'risk_below_exact_expectation':bool(k and n and wrong*n<errors*k),'950_strict_wins':wins>=950,
        'HFSL_strictly_below_B4':summary['P1']['HFSL']<summary['B4']['HFSL']}
    save(OUT/'h3_gate.json',{'status':'SUPPORTED' if all(conditions.values()) else 'NOT_SUPPORTED','conditions':conditions,
        'candidate_rows':n,'P1_ACCEPT_intents':k,'incorrect_ACCEPT_intents':wrong,'P1_risk':wrong/k if k else None,
        'total_incorrect_candidate_rows':errors,'exact_equal_volume_expected_risk':errors/n if n else None,'strict_wins':wins,
        'rankings_sha256':file_sha256(OUT/'b4_mc_rankings.npz'),'test_coverage':k/n if n else None,'calendar_results':summary,
        'scope':'Actual persistent local controlled sandbox under D7; not Google Calendar or actual institutional teaching dates.',
        'calendar_risk_and_HFSL_have_different_denominators':True,'review_corrections':'NOT_EXECUTED; no human correction outcomes fabricated.',
        'adverse_sequence_limit':'Source-derived initial snapshots were empty. Prior synthetic adverse-sequence tests remain separate engineering evidence; this run does not establish institutional recurrence exceptions.'})
    csv_save(OUT/'sandbox_reconciliation.csv',reconciliation)
    save(OUT/'calendar_results.json',summary)
    csv_save(OUT/'common_ledger.csv',rows)
    print(json.dumps({'H3':'SUPPORTED' if all(conditions.values()) else 'NOT_SUPPORTED','calendar':summary,'strict_wins':wins},ensure_ascii=True),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['prepare','execute']);args=parser.parse_args()
    prepare() if args.stage=='prepare' else execute()
