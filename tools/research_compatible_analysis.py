"""Actual paired extraction/axis/calendar results; no model or parameter tuning."""
from pathlib import Path
from collections import Counter,defaultdict
from uuid import uuid5,NAMESPACE_URL
import json,csv,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,DEST,OUT,PRIVATE,CONFIRMED,FINAL,CONDITIONS,read,save,ref,sha


def run():
    import numpy as np,pdfplumber
    from backend.calendar.models import CalendarInput,Entry,CalendarPayload
    from backend.models.event import CanonicalEvent
    from backend.research.spring2026_execution import calendar_page,payload_digest
    from backend.reconstruction.models import digest
    from tools.research_source_team_review import inspect_source
    execution=read(PUBLIC/'Actual_Independent_Extraction_Results.json');records=[read(ROOT/r['file']['path']) for r in execution['results']]
    assert len(records)==114
    groupmap={name:g['dependency_group'] for g in read(OUT/'Prospective_Source_Separation.json')['test_candidate_groups'] for name in g['source_classes']}
    groups=sorted(set(groupmap.values()));gi={g:i for i,g in enumerate(groups)};assert len(groups)==24
    draws=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),(10000,len(groups)))
    rows=[];arrays={};comparisons=[];missing=[];geometry_audit=[]
    # Source-region provenance audit, not a prediction-based remapping. Check
    # original literal code/venue against native pixels' own text coordinates.
    from backend.research.native_source import native_tokens
    from PIL import Image
    for record in records:
        if not record.get('source_regions'):continue
        source=ROOT/record['inputs']['source']['path'];observed_source=inspect_source(source)['observed']
        raster=DEST/'execution_v2'/(record['source_class']+'_'+record['condition']+'.png')
        if not raster.exists():raster=DEST/'execution'/raster.name
        with Image.open(raster) as im:width,height=im.size
        with pdfplumber.open(ROOT/record['inputs']['pdf']['path']) as pdf:
            tokens=native_tokens(pdf.pages[0],{'page_id':record['source_class'],'width':width,'height':height,'tokens':[]})['tokens']
        for area in record['source_regions']:
            words=[w for w in tokens if area['bbox'][0]-1<=(w['bbox'][0]+w['bbox'][2])/2<=area['bbox'][2]+1 and area['bbox'][1]-1<=(w['bbox'][1]+w['bbox'][3])/2<=area['bbox'][3]+1]
            raw=''.join(w['text'] for w in sorted(words,key=lambda w:(w['bbox'][1],w['bbox'][0])))
            code=observed_source[area['selector']]['fields']['course_code']
            okay=''.join(code.split()) in raw
            geometry_audit.append({'source_class':record['source_class'],'condition':record['condition'],'record_id':area['record_id'],
                'literal_code_inside_source_rectangle':okay,'excluded':area['excluded']})
    save(DEST/'Source_Region_Provenance_Audit.json',{'records':geometry_audit,'source_only':True,'prediction_values_used':False})
    if any(not r['literal_code_inside_source_rectangle'] for r in geometry_audit):raise ValueError('SOURCE_REGION_IDENTITY_AUDIT_FAILED; do not publish scored claims until the source geometry discrepancy is resolved.')
    for condition in CONDITIONS:
        current=[r for r in records if r['condition']==condition];unsupported=[r for r in current if r.get('unavailable_condition')]
        missing.append({'condition':condition,'unsupported_source_pages':[r['source_class'] for r in unsupported],
            'unexecuted_reference_records':sum(len(r['references']) for r in unsupported),
            'input_or_acquisition_rejections':dict(Counter(r['acquisition_error'] for r in current if r['acquisition_error'])),
            'all530references_retained':True,'full_condition_complete':not unsupported})
        for method in ('B1','B2_v5','P1','B3','A01_independent','A01_interval_only','A01_joint'):
            arr=np.zeros((len(groups),3),dtype=int);pages=0;refcount=0
            for r in current:
                if r.get('unavailable_condition'):continue
                metric=r['metrics'][method]['exact_event'];arr[gi[groupmap[r['source_class']]]]+=[metric[k] for k in ('tp','fp','fn')];pages+=1;refcount+=len(r['references'])
            arrays[(condition,method)]=arr;tot=arr.sum(0);den=2*tot[0]+tot[1]+tot[2]
            boot=arr[draws].sum(1);bd=2*boot[:,0]+boot[:,1]+boot[:,2]
            vals=np.divide(2*boot[:,0],bd,out=np.full(len(bd),np.nan),where=bd>0)
            rows.append({'condition':condition,'method':method,'tp':int(tot[0]),'fp':int(tot[1]),'fn':int(tot[2]),
                'precision':float(tot[0]/(tot[0]+tot[1])) if tot[0]+tot[1] else None,
                'recall':float(tot[0]/(tot[0]+tot[2])) if tot[0]+tot[2] else None,
                'micro_F1':float(2*tot[0]/den) if den else None,'conditional_group_CI95':np.nanquantile(vals,[.025,.975]).tolist(),
                'executed_pages':pages,'executed_reference_records':refcount,'full530condition_complete':not unsupported,
                'scope':'Full prespecified new-source arm' if not unsupported else 'Supplementary available-input subset; cannot claim full530condition hypothesis pass'})
        def f1(a):
            d=2*a[...,0]+a[...,1]+a[...,2];return np.divide(2*a[...,0],d,out=np.full(d.shape,np.nan),where=d>0)
        for left,right in (('P1','B1'),('P1','B2_v5'),('P1','B3'),('A01_joint','A01_independent'),('A01_joint','A01_interval_only')):
            a,b=arrays[(condition,left)],arrays[(condition,right)];delta=f1(a[draws].sum(1))-f1(b[draws].sum(1))
            difference=float(f1(a.sum(0))-f1(b.sum(0)));interval=np.nanquantile(delta,[.025,.975]).tolist()
            comparisons.append({'condition':condition,'contrast':left+' minus '+right,'micro_F1_difference':difference,
                'paired_group_CI95':interval,'numerical_H1_gain_ge001_and_lower_gt0':bool(difference>=.01 and interval[0]>0) if right in ('B1','B2_v5') else None,
                'full530condition_complete':not unsupported})
    oracle=read(DEST/'Source_Calendar_Oracle.json');authored=read(DEST/'Source_Calendar_Cases.json');sourcecases={p['page_id']:p['cases'] for p in authored['pages']}
    calendar=[];risk=[];calendar_private=[]
    for condition in CONDITIONS:
        current=[r for r in records if r['condition']==condition];ledger=[];calarrays={};ops=defaultdict(Counter)
        for state in ('empty','existing_correct'):
            for policy in ('selective','forced_intent'):calarrays[(state,policy)]=np.zeros((len(groups),2),dtype=int)
        for record in current:
            name=record['source_class'];targets=[r for r in oracle['rows'] if r['page_id']==name];known={r['stable_key'] for r in targets if r['stable_key']}
            events=tuple(CanonicalEvent.model_validate(e) for e in record['P1_events']);omit=set(record.get('voided_predictions',{}).get('P1',[]))
            kept=tuple(e for e in events if e.candidate_id not in omit);routes=[r for r in record['routing'] if r['ledger_id'] not in omit]
            assert [e.candidate_id for e in kept]==[r['ledger_id'] for r in routes]
            bundle=CalendarInput.model_validate(record['P1_bundle']) if record['P1_bundle'] else None
            if bundle:bundle=bundle.model_copy(update={'packet':bundle.packet.model_copy(update={'events':kept})})
            decoded={'events':kept,'routing':routes,'bundle':bundle}
            good={p for p,r in record.get('metrics',{}).get('P1',{}).get('exact_pairs',[])};seen=set()
            for event,route in zip(kept,routes,strict=True):
                sid=event.identity.stable_source_session_id
                if sid:seen.add(sid)
                ledger.append({**route,'source_class':name,'source_session_id':sid,'exact_event_correct':event.candidate_id in good})
            for case in sourcecases[name]:
                sid=case['reference_event_id']
                if sid not in seen:ledger.append({'ledger_id':'unrepresented:'+sid,'source_class':name,'source_session_id':sid,
                    'score':None,'gate_passed':False,'unresolved_soft_issue':True,'hard_violation':False,'exact_event_correct':False})
            initial=[]
            # Only capture provenance is bound here; expected semantic payloads
            # and expected entry IDs were authored/sealed before inference.
            metadata=bundle.packet.source if bundle else None
            for case in sourcecases[name]:
                p=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'source:'+case['row_id'],
                    'revision_id':uuid5(NAMESPACE_URL,'compatible-source-initial:'+case['row_id']),'revision_digest':digest(['source',case['row_id']]),
                    'source_document_id':metadata.source_document_id if metadata else 'unexecuted-source:'+name,
                    'source_content_sha256':metadata.content_sha256 if metadata else '0'*64,'mapping_evidence':()})
                initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':case['stable_key']}),payload=p))
            def observed(entries,target):
                return {e.entry_id:payload_digest(e.payload) for e in entries if
                    (e.payload.stable_key==target['stable_key'] if target['stable_key'] else e.payload.stable_key not in known)}
            assert all(observed(initial,t)==t['expected_entries'] for t in targets)
            for state,entries in (('empty',()),('existing_correct',tuple(initial))):
                for policy,tau in (('selective',.5),('forced_intent',0.)):
                    final,operations=calendar_page(decoded,entries,tau)
                    outcomes=[{'row_id':t['row_id'],'harmful':observed(final.values(),t)!=t['expected_entries']} for t in targets]
                    calarrays[(state,policy)][gi[groupmap[name]]]+=[sum(r['harmful'] for r in outcomes),len(outcomes)]
                    ops[(state,policy)].update(operations);calendar_private.append({'condition':condition,'source_class':name,'state':state,'policy':policy,
                        'rows':outcomes,'operations':operations,'shared_input_unavailable':record.get('unavailable_condition',False)})
        ledger.sort(key=lambda r:r['ledger_id']);assert len({r['ledger_id'] for r in ledger})==len(ledger)
        eligible=[r for r in ledger if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None];accepted=[r for r in eligible if r['score']>=.5]
        n=len(ledger);k=len(accepted);bad=np.array([not r['exact_event_correct'] for r in ledger]);wrong=sum(not r['exact_event_correct'] for r in accepted)
        rng=np.random.Generator(np.random.PCG64(20260907));wins=sum(int(bad[rng.permutation(n)[:k]].sum())>wrong for _ in range(1000))
        risk.append({'condition':condition,'common_ledger_rows':n,'source_reference_records':530,'accepted':k,'incorrect_accepted':wrong,
            'coverage':k/n,'source_reference_coverage':k/530,'selective_risk':wrong/k if k else None,'accepted_hard_violations':sum(r['hard_violation'] for r in accepted),
            'equal_volume_expected_risk':float(bad.mean()),'MC_strict_wins':wins,'MC_draws':1000,'MC_seed':20260907,
            'eligible_scores':dict(Counter(str(r['score']) for r in eligible)),'coverage080_gate':k/n>=.8,
            'ledger_definition':'All emitted nonexcludedP1regions plus unrepresented source events, including missing/unbound candidates; identical complete ledger for both policies.',
            'shared_input_unavailable_pages':sum(r.get('unavailable_condition',False) for r in current)})
        for (state,policy),arr in calarrays.items():
            total=arr.sum(0);boot=arr[draws].sum(1);interval=np.quantile(boot[:,0]/boot[:,1],[.025,.975]).tolist()
            calendar.append({'condition':condition,'state':state,'policy':policy,'harmful':int(total[0]),'oracle_rows':int(total[1]),
                'HFSL':float(total[0]/total[1]),'conditional_group_CI95':interval,'operations':dict(ops[(state,policy)]),
                'unavailable_inputs_retained_as_no_output':sum(r.get('unavailable_condition',False) for r in current),
                'full_condition_complete':not any(r.get('unavailable_condition') for r in current)})
    save(DEST/'Calendar_Policy_Raw_Results.json',{'results':calendar_private,'oracle':ref(DEST/'Source_Calendar_Oracle.json'),
        'real_calendar_writes':0,'execution':'Actual frozen TEST_ONLY memory planner; source oracle before prediction; original approval/adapter gates retained.'})
    summary={'scope':'PRESPECIFIED_NEW_SOURCE_RAW_AND_COMPATIBILITY_ARMS; EXECUTION_WRAPPER_CORRECTIONS_DISCLOSED; NOT_ORIGINAL_SPRING2026_R000',
        'source_pages':38,'provisional_dependency_groups':24,'eligible_references_per_condition':530,'approved_ambiguous_exclusions':14,
        'extraction':rows,'paired_extraction_comparisons':comparisons,'condition_availability':missing,'risk_selection':risk,'calendar':calendar,
        'bootstrap':{'seed':20260905,'replicates':10000,'unit':'Whole paired provisional dependency group; intervals conditional on grouping and source-family scope'},
        'source_scope_limitations':'Single institutional publication family; source content/annotation-development role overlap disclosed; no personal source blindness or absence of undocumented dependencies claimed.',
        'formal_whole_program_complete':False,'R002_FFPR_R005_full20_cohort_still_missing':True,
        'RQ4_new_generation_repeated':False,'RQ4_reused':ref(OUT/'Confirmed_Source_Release_v1/RQ4_Partial_Statistical_Results_v2.json')}
    save(PUBLIC/'Actual_Statistical_Results.json',summary)
    def csvsave(name,data):
        with (PUBLIC/name).open('x',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(data[0]));writer.writeheader();writer.writerows({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in r.items()} for r in data)
    csvsave('Extraction_Comparison.csv',rows);csvsave('Paired_Comparisons.csv',comparisons);csvsave('Calendar_Safety_Comparison.csv',calendar);csvsave('Risk_Selection_Comparison.csv',risk)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4));methods=['B1','B2_v5','P1','B3']
    for i,c in enumerate(CONDITIONS):
        a=[next(r for r in rows if r['condition']==c and r['method']==m)['micro_F1']*100 for m in methods]
        ax.bar(np.arange(4)+(i-1)*.24,a,width=.24,label=c)
    ax.set_xticks(range(4),methods);ax.set_ylabel('Exact-event micro-F1 (%)');ax.set_xlabel('Frozen method');ax.set_title('New-source extraction; expanded-title arm may have unavailable inputs');ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(PUBLIC/'Extraction_Comparison.png',dpi=180);plt.close(fig)
    print(json.dumps({'extraction':rows,'risk':risk,'calendar':calendar},indent=2))


if __name__=='__main__':run()
