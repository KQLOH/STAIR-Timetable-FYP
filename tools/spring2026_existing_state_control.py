"""Complete the registered KEEP_CORRECT calendar state class, supplementary.

All716 frozen rows, fixed predictions/policies/configuration/criteria. Initialise
only from source-reference cases, never predictions. Original import run remains
the primary H3 result. This is a post-exposure execution correction, not a new
untouched confirmation or a replacement hypothesis test.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.spring2026_corrected_calendar import *
from backend.calendar.models import CalendarPayload,Entry
from uuid import uuid5,NAMESPACE_URL

def main():
    check_code();assert read(OUT/'R000/release.json')['status']=='RELEASED_POST_EXPOSURE_CORRECTION'
    source_path=ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json'
    oracle_path=ROOT/'data/private_review/Spring2026_Formal_v1/test_source_oracle.json'
    source=read(source_path);oracle=read(oracle_path);initial={};targets={}
    for page in source['pages']:
        pid=page['page_id'];frame=read(TEST/pid/'sealed_frame.json');metadata=frame['packet']['source'];entries=[]
        for case in page['cases']:
            assert case['target']=='EVENT'
            payload=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'source-reference-initial:'+case['row_id'],
                'revision_id':uuid5(NAMESPACE_URL,'controlled-keep-correct:'+case['row_id']),
                'revision_digest':digest(['controlled-keep-correct',case['row_id']]),
                'source_document_id':metadata['source_document_id'],'source_content_sha256':metadata['content_sha256'],'mapping_evidence':()})
            entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':case['stable_key']})
            entries.append(Entry(entry_id=entry_id,payload=payload))
        initial[pid]=entries
        targets[pid]={r['stable_key']:r for r in oracle['rows'] if r['page_id']==pid and r['stable_key']}
        assert {e.entry_id:payload_digest(e.payload) for e in entries}=={k:v for r in targets[pid].values() for k,v in r['expected_entries'].items()}
    assert sum(map(len,initial.values()))==716
    registry=OUT/'R003/existing_correct_state_registry.json'
    if not registry.exists():save(registry,{'condition':'KEEP_CORRECT_SEMANTICS','scope':'SUPPLEMENTARY_POST_EXPOSURE_REGISTERED_STATE_CLASS_CONTROL',
        'source_cases':ref(source_path),'unchanged_targets':ref(oracle_path),'rows':716,'pages':65,
        'selection':'Entire frozen test common population; no outcome-dependent sampling.',
        'initial_snapshots':{p:[e.model_dump(mode='json') for e in es] for p,es in initial.items()},
        'independence':'Initial calendar values come solely from frozen source-reference cases. Fixture provenance IDs are explicitly artificial, not institutional history.',
        'predictions':'Existing corrected cached predictions; no new extraction, tuning or source Gold change.',
        'primary_H3_result_unchanged':True,'execution_adapter':ref(Path(__file__).resolve())})
    release=OUT/'R000/existing_correct_state_release.json'
    if not release.exists():save(release,{'scope':'Supplementary completion of original calendar KEEP_CORRECT row class under existing D7',
        'registry':ref(registry),'implementation':ref(OUT/'corrected_code_freeze.json'),'configuration':ref(OUT/'PRE02/selected_configuration.json'),
        'threshold':ref(OUT/'PRE03/pre03_selection.json'),'adapter':ref(Path(__file__).resolve()),
        'primary_frozen_initial_states_not_replaced':True,'new_supervisor_or_personal_approval_claimed':False})
    host=TrustedHostAuthority();actor,_=host.issue('D7-existing-correct-state-control',{'read'})
    access=CalendarAccess(host);access.enrol(actor,'test:pre02-memory',{'read','preview','approve','execute','reconcile'})
    tau=read(OUT/'PRE03/pre03_selection.json')['selected_tau'];summary={};all_rows=[]
    for policy in ('P1','B4'):
        results=[]
        for path in sorted((PRIVATE/'test').glob('page_*/decoded.json')):
            page=path.parent.name;dest=PRIVATE/'existing_state'/f'{page}_{policy}.json'
            if dest.exists():results.append(read(dest));continue
            d=read(path);allowed={r['ledger_id'] for r in d['routing'] if policy=='B4' or
                r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=tau}
            bundle=CalendarInput.model_validate(d['bundle']);bundle=bundle.model_copy(update={'packet':bundle.packet.model_copy(update={
                'events':tuple(e for e in bundle.packet.events if e.candidate_id in allowed)})})
            store=LocalSandbox(ROOT/'data/temp/m6-test-corrected-existing-state-v1'/f'{page}_{policy}',
                'test:pre02-memory',access,test_only=True)
            assert not store.snapshot(actor).entries
            with store.journal.locked():
                state,_=store.journal.load();state['entries']={e.entry_id:e.model_dump(mode='json') for e in initial[page]}
                store.journal.append(state,'SOURCE_REFERENCE_CONTROLLED_KEEP_CORRECT_INITIAL_STATE',actor.actor_id)
            store.fixtures=Authority(bundle);plan=store.preview(bundle,actor);approval=store.approve(plan.preview_digest,actor)
            outcomes=store.execute(approval.approval_id,actor);repeat=store.execute(approval.approval_id,actor)
            reconciled=store.reconcile(approval.approval_id,actor);after=store.snapshot(actor)
            frame=read(TEST/page/'sealed_frame.json');graph=Graph.model_validate(frame['sealed_stacked_graph']);evaluated=[]
            for row in d['routing']:
                sid=frame['authority_by_group'][row['group_id']]['source_session_id']
                from backend.models.event import stable_session_key
                key=stable_session_key(graph.source.source_family_id,graph.source.timetable_id,sid);target=targets[page][key]
                actual={e.entry_id:payload_digest(e.payload) for e in after.entries if e.payload.stable_key==key}
                evaluated.append({'ledger_id':row['ledger_id'],'row_id':target['row_id'],'harmful':actual!=target['expected_entries'],
                    'expected_entries':target['expected_entries'],'observed_entries':actual})
            body={'page':page,'policy':policy,'condition':'KEEP_CORRECT_SEMANTICS','initial_snapshot_digest':digest([e.model_dump(mode='json') for e in initial[page]]),
                'preview':plan.model_dump(mode='json'),'approval':approval.model_dump(mode='json'),
                'outcomes':[o.model_dump(mode='json') for o in outcomes],'repeat_outcomes':[o.model_dump(mode='json') for o in repeat],
                'reconciliation':[o.model_dump(mode='json') for o in reconciled],'common_rows':evaluated,
                'duplicate_submission_guard_passed':all(o.duplicate_submission for o in repeat),'external_writes':0}
            save(dest,body);results.append(body)
            print(f'KEEP_CORRECT {page} {policy}: harmful={sum(r["harmful"] for r in evaluated)}/{len(evaluated)}',flush=True)
        n=sum(len(d['common_rows']) for d in results);harm=sum(r['harmful'] for d in results for r in d['common_rows'])
        summary[policy]={'harmful':harm,'common_rows':n,'HFSL':harm/n,'duplicates_suppressed':all(d['duplicate_submission_guard_passed'] for d in results),
            'metadata_update_disclosure':'Source-correct old provenance triggers UPDATE; withheld identities remain correct under MISSING_OBSERVATION/no-delete safeguard.'}
        all_rows.extend({'page':d['page'],'policy':policy,**r} for d in results for r in d['common_rows'])
    pages={r['page_id']:r for r in read(CLOSED/'pre01_corpus_bundle.json')['pages']}
    groups=sorted({pages[p]['dependency_group'] for p in initial})
    draws=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),size=(10000,len(groups)));boot={}
    for policy in ('P1','B4'):
        v=np.array([[sum(r['harmful'] for r in all_rows if r['policy']==policy and pages[r['page']]['dependency_group']==g),
            sum(1 for r in all_rows if r['policy']==policy and pages[r['page']]['dependency_group']==g)] for g in groups])
        s=v[draws].sum(axis=1);boot[policy]=s[:,0]/s[:,1]
    save(OUT/'R003/existing_correct_state_results.json',{'scope':'SUPPLEMENTARY_POST_EXPOSURE_REGISTERED_KEEP_CORRECT_CONTROL',
        'results':summary,'P1_minus_B4_HFSL':summary['P1']['HFSL']-summary['B4']['HFSL'],
        'paired_95_group_bootstrap_CI':np.quantile(boot['P1']-boot['B4'],[.025,.975]).tolist(),'resamples':10000,'groups':len(groups),'seed':20260905,
        'original_primary_H3':'NOT_SUPPORTED; original empty initial states and all original decision rules unchanged.',
        'interpretation':'Calendar-state dependence: withholding an incorrect update can preserve an existing correct event, whereas withholding a required new event is still harmful. This condition does not rescue/redefine the primary H3 test.',
        'new_predictions_or_model_changes':0,'external_writes':0})
    print(summary,flush=True)
if __name__=='__main__':main()
