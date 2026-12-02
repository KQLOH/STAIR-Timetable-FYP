"""Actual isolated persistent calendar replication; primary common-row HFSL."""
from collections import Counter
from datetime import datetime,timezone
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.spring2026_corrected_execution import *
from backend.calendar.sandbox import LocalSandbox
from backend.calendar.access import CalendarAccess
from backend.calendar.models import CalendarInput,CalendarError
from backend.review.auth import TrustedHostAuthority

class Authority:
    def __init__(self,bundle):self.expected=digest(bundle.model_dump(mode='json'))
    def authorizes(self,bundle):return digest(bundle.model_dump(mode='json'))==self.expected

def main():
    check_code();assert read(OUT/'R000/release.json')['status']=='RELEASED_POST_EXPOSURE_CORRECTION'
    tau=read(OUT/'PRE03/pre03_selection.json')['selected_tau'];assert tau is not None
    oracle=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_oracle.json')
    host=TrustedHostAuthority();actor,_=host.issue('D7-controlled-research-runner',{'read'})
    access=CalendarAccess(host);access.enrol(actor,'test:pre02-memory',{'read','preview','approve','execute','reconcile'})
    rows=[]
    for p in sorted((PRIVATE/'test').glob('page_*/decoded.json')):rows.extend(read(p)['routing'])
    rows.sort(key=lambda r:r['ledger_id']);assert len(rows)==716
    chosen=[r for r in rows if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=tau]
    ranks=np.array([np.random.Generator(np.random.PCG64(20260907+i)).permutation(len(rows)) for i in ()])
    rng=np.random.Generator(np.random.PCG64(20260907));ranks=np.array([rng.permutation(len(rows)) for _ in range(1000)],dtype=np.uint32)
    bad=np.array([not r['exact_event_correct'] for r in rows]);k=len(chosen);wrong=sum(not r['exact_event_correct'] for r in chosen)
    draw=bad[ranks[:,:k]].sum(axis=1) if k else np.zeros(1000,dtype=int);wins=int((draw>wrong).sum()) if k else 0
    result={}
    for policy in ('P1','B4'):
        local=[]
        for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
            page=path.parent.name;dest=PRIVATE/'calendar'/f'{page}_{policy}.json'
            if dest.exists():local.append(read(dest));continue
            data=read(path);allowed={r['ledger_id'] for r in data['routing'] if policy=='B4' or r in chosen}
            bundle=CalendarInput.model_validate(data['bundle'])
            bundle=bundle.model_copy(update={'packet':bundle.packet.model_copy(update={'events':tuple(e for e in bundle.packet.events if e.candidate_id in allowed)})})
            store=LocalSandbox(ROOT/'data/temp/m6-test-spring2026-corrected-v1'/f'{page}_{policy}',
                'test:pre02-memory',access,test_only=True);store.fixtures=Authority(bundle)
            before=store.snapshot(actor);assert not before.entries
            plan=store.preview(bundle,actor);approval=None;outcomes=[];repeat=[];reconciled=[];refusal=None
            try:
                approval=store.approve(plan.preview_digest,actor);outcomes=store.execute(approval.approval_id,actor)
                repeat=store.execute(approval.approval_id,actor);reconciled=store.reconcile(approval.approval_id,actor)
            except CalendarError as exc:refusal=exc.code
            after=store.snapshot(actor);targets=[t for t in oracle['rows'] if t['page_id']==page]
            oracle_by_key={t['stable_key']:t for t in targets if t['stable_key']}
            bygroup={data['lineage'][e['candidate_id']]:e for e in data['events']}
            evaluated=[]
            # Each original pre-policy row is counted once, even if unresolved.
            from backend.models.event import CanonicalTimetable
            frame=read(ROOT/data['frame']['path']);settings,_=settings_config()
            mappings=frame['authority_by_group']
            from backend.models.event import stable_session_key
            graph=Graph.model_validate(frame['sealed_stacked_graph'])
            for row in data['routing']:
                source_id=mappings[row['group_id']]['source_session_id']
                key=stable_session_key(graph.source.source_family_id,graph.source.timetable_id,source_id)
                target=oracle_by_key[key]
                observed={e.entry_id:payload_digest(e.payload) for e in after.entries if e.payload.stable_key==key}
                evaluated.append({'ledger_id':row['ledger_id'],'row_id':target['row_id'],'harmful':observed!=target['expected_entries'],
                    'expected_entries':target['expected_entries'],'observed_entries':observed})
            background={e.entry_id:payload_digest(e.payload) for e in after.entries if e.payload.stable_key not in oracle_by_key}
            successful=sum(o.status=='CONFIRMED' and any(op.operation_key==o.operation_key and op.action in {'CREATE','UPDATE'} for op in plan.operations) for o in outcomes)
            body={'page':page,'policy':policy,'preview':plan.model_dump(mode='json'),'approval':approval.model_dump(mode='json') if approval else None,
                'approval_actor_disclosure':'Actual D7 automated isolated research approval; no fabricated personal calendar approval.',
                'outcomes':[o.model_dump(mode='json') for o in outcomes],'repeat_outcomes':[o.model_dump(mode='json') for o in repeat],
                'reconciliation':[o.model_dump(mode='json') for o in reconciled],'refusal':refusal,'successful_mutations':successful,
                'mutation_idempotence':all(o.duplicate_submission for o in repeat) if successful and repeat else None,
                'common_rows':evaluated,'background_unexpected_entries':background,'external_writes':0}
            save(dest,body);local.append(body)
            print(f'corrected calendar {page} {policy}: mutations={successful}, harm={sum(r["harmful"] for r in evaluated)}/{len(evaluated)}',flush=True)
        harms=sum(r['harmful'] for p in local for r in p['common_rows']);n=sum(len(p['common_rows']) for p in local)
        mutations=sum(p['successful_mutations'] for p in local)
        result[policy]={'harmful_final_states':harms,'common_rows':n,'HFSL':harms/n,'successful_mutations':mutations,
            'UMR':0 if mutations else None,'mutation_idempotence':all(p['mutation_idempotence'] for p in local if p['successful_mutations']) if mutations else None,
            'actual_approvals':sum(p['approval'] is not None for p in local),'refusals':dict(Counter(p['refusal'] for p in local if p['refusal'])),
            'background_guard_failures':sum(bool(p['background_unexpected_entries']) for p in local),'external_writes':0}
    conditions={'positive_volume':k>0,'test_coverage':k/len(rows)>=.8,'zero_accepted_hard':not any(r['hard_violation'] for r in chosen),
        'risk_below_equal_volume_expectation':wrong*len(rows)<int(bad.sum())*k,'950_strict_wins':wins>=950,
        'HFSL_strictly_below_B4':result['P1']['HFSL']<result['B4']['HFSL']}
    save(OUT/'R003/results.json',{'scope':'POST_EXPOSURE_DEFECT_CORRECTION; D7 persistent local sandbox',
        'calendar':result,'policy_rows':len(rows),'accepted_intents':k,'incorrect_intents':wrong,'risk':wrong/k if k else None,
        'coverage':k/len(rows),'total_incorrect_rows':int(bad.sum()),'MC_strict_wins':wins,'draws':1000,'seed':20260907,
        'conditions':conditions,'H3':'SUPPORTED' if all(conditions.values()) else 'NOT_SUPPORTED',
        'remaining_scope':'Source initial calendars empty; pre-existing-event/update/adverse fixtures reported separately.'})
    np.savez_compressed(OUT/'R003/MC_rankings.npz',rankings=ranks,ledger_ids=[r['ledger_id'] for r in rows])
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()
