"""Minimal source-derived development fixtures for initial-state row classes.

Fixtures never feed reference field values to reconstruction. Initial calendar
state is authored from the existing source oracle before decoder execution.
Not additional held-out rows or a replacement H3 population.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.spring2026_corrected_calendar import *
from backend.calendar.models import CalendarPayload,Entry
from uuid import uuid5,NAMESPACE_URL

def main():
    check_code();frame=read(BASE/'page_008.json')
    oracle=read(ROOT/'data/private_review/Spring2026_development_reference/primary_review_v1/controlled_finalization/controlled_calendar_oracle.json')
    source=read(ROOT/oracle['source_cases']['path']);page=next(p for p in source['pages'] if p['page_id']=='page_008')
    expected={k:v for r in oracle['rows'] if r['page_id']=='page_008' for k,v in r['expected_entries'].items()}
    initial={};source_metadata=frame['packet']['source']
    for scenario in ('already_correct','outdated_venue','rejected_approval'):
        entries=[]
        if scenario!='rejected_approval':
            for case in page['cases']:
                if case['target']!='EVENT':continue
                values=dict(case['expected_payload']);key=values['stable_key']
                if scenario=='outdated_venue':values['location']='CONTROLLED-OLD-VENUE'
                payload=CalendarPayload.model_validate({**values,'candidate_id':'initial:'+case['row_id'],
                    'revision_id':uuid5(NAMESPACE_URL,'source-reference-initial:'+scenario+case['row_id']),
                    'revision_digest':digest(['source-reference-initial',scenario,case['row_id']]),
                    'source_document_id':source_metadata['source_document_id'],
                    'source_content_sha256':source_metadata['content_sha256'],'mapping_evidence':()})
                entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':key})
                entries.append(Entry(entry_id=entry_id,payload=payload))
        initial[scenario]=entries
    save(OUT/'R003/development_initial_state_registry.json',{'scope':'Source-derived development page008; no held-out inference',
        'oracle':ref(ROOT/oracle['source_cases']['path']),'expected_final_semantics':{'already_correct':expected,'outdated_venue':expected,'rejected_approval':{}},
        'initial_snapshots':{k:[e.model_dump(mode='json') for e in v] for k,v in initial.items()},
        'metadata_disclosure':'Initial revision/provenance identifiers are explicit fixture metadata, not institutional or prediction evidence.',
        'venue_disclosure':'CONTROLLED-OLD-VENUE is a deliberately stale sandbox value, never an institutional fact.',
        'no_reference_fields_supplied_to_decoder':True,'execution_adapter':ref(Path(__file__).resolve())})
    settings,config=settings_config();decoded=decode_page(frame,settings,config,read(DEV/'reference_projection.json')['gold_fields'])
    host=TrustedHostAuthority();actor,_=host.issue('D7-source-derived-development-fixture',{'read'})
    access=CalendarAccess(host);access.enrol(actor,'test:pre02-memory',{'read','preview','approve','execute','reconcile'})
    results=[]
    for scenario,entries in initial.items():
        store=LocalSandbox(ROOT/'data/temp/m6-test-corrected-reference-fixtures-v1'/scenario,'test:pre02-memory',access,test_only=True)
        assert not store.snapshot(actor).entries
        if entries:
            with store.journal.locked():
                state,_=store.journal.load();state['entries']={e.entry_id:e.model_dump(mode='json') for e in entries}
                store.journal.append(state,'CONTROLLED_SOURCE_REFERENCE_INITIAL_SNAPSHOT',actor.actor_id)
        bundle=decoded['bundle'];store.fixtures=Authority(bundle);preview=store.preview(bundle,actor)
        approval=store.approve(preview.preview_digest,actor,decision='REJECT' if scenario=='rejected_approval' else 'APPROVE')
        error=None;outcomes=[]
        try:outcomes=store.execute(approval.approval_id,actor)
        except CalendarError as exc:error=exc.code
        after=store.snapshot(actor);actual={e.entry_id:payload_digest(e.payload) for e in after.entries}
        target={} if scenario=='rejected_approval' else expected
        assert actual==target
        replay=store.preview(bundle,actor) if scenario!='rejected_approval' else None
        results.append({'scenario':scenario,'initial_entries':len(entries),'operations':dict(Counter(op.action for op in preview.operations)),
            'outcomes':dict(Counter(o.status for o in outcomes)),'execute_refusal':error,
            'matches_independent_source_target':actual==target,'fresh_repeat_preview':dict(Counter(o.action for o in replay.operations)) if replay else None,
            'metadata_only_updates_on_already_correct_state':sum(o.action=='UPDATE' for o in preview.operations) if scenario=='already_correct' else None})
    save(OUT/'R003/development_initial_state_results.json',{'scope':'Supplementary development source-derived state controls; not the primary716-row H3 result',
        'results':results,'limitation':'Exact-revision NOOP is exercised after replay. A source-correct older revision triggers metadata updates; report its confirmation burden, do not call it zero-action behaviour.',
        'external_writes':0})
    print(results,flush=True)
if __name__=='__main__':main()
