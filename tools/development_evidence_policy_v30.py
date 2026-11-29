"""Matched20-development-page candidate/evidence-policy comparison only."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.development_improvement_v30 import *
from backend.models.event import CanonicalTimetable
from backend.reconstruction.models import Graph
from backend.research.stacked_grid_ocr import stacked_graph
from backend.research.spring2026_execution import grid_entry,decode_page

ROOM=re.compile(r'(?:[A-Z0-9]+-\d+[A-Z]?|[A-Z]+\d+[A-Z]?|(?:[\w-]+ )*Lab(?:-[\w]+)?(?: \([A-Z]+-\d+\))?)',re.I)
def box_for(group,graph):
    ids=next((n.evidence_ids for n in group.domains['course_name'] if n.state=='PRESENT'),())
    span=next(e for e in graph.evidence if e.evidence_id in ids and e.bbox)
    return [span.bbox.x0,span.bbox.y0,span.bbox.x1,span.bbox.y1]
def main(calendar_only=False,components=False):
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy());projection=read(DEV/'reference_projection.json');results=[]
    from backend.models.evidence import EvidenceSpan
    if calendar_only or components:
        from backend.research.spring2026_execution import calendar_page,payload_digest
        from backend.calendar.models import Entry
        oracle=read(ROOT/read(DEV/'pre02_input.json')['oracle']['path'])
        calendar_rows=[]
    for path in sorted(BASE.glob('page_*.json')):
        old=read(path);page=path.stem;directory=OLD/'clean'/page;packet=CanonicalTimetable.model_validate(read(directory/'raw_capture.json')['packet'])
        readings=read(directory/'fused_readings.json');readings['day_crops']={int(k):v for k,v in readings['day_crops'].items()}
        graph=stacked_graph(packet,readings,settings,body_confidence=True,source_field_segmentation=True)
        original=Graph.model_validate(old['sealed_stacked_graph']);mapping={};evidence=list(graph.evidence);observed=[]
        windows={r['id']:r for r in read(directory/'windows_raw.json')['images']}
        for group in graph.groups:
            box=box_for(group,graph)
            candidates=[g for g in original.groups if max(abs(a-b) for a,b in zip(box,box_for(g,original)))<1]
            if len(candidates)!=1:raise ValueError('SOURCE_GEOMETRY_ASSOCIATION_NOT_UNIQUE')
            authority=old['authority_by_group'][candidates[0].group_id];mapping[group.group_id]=authority
            for eid in authority['identity_evidence_ids']:
                span=next(s for s in original.evidence if s.evidence_id==eid)
                if eid not in {s.evidence_id for s in evidence}:evidence.append(span.model_copy(update={'source_document_id':packet.source.source_document_id}))
            index=next(i for i,r in enumerate(readings['regions']) if max(abs(a-b) for a,b in zip(box,r['bbox']))<1)
            source=windows[f'R{index:03d}'];lines=[' '.join(w['text'] for w in line['words']).strip() for line in source['lines']]
            if not lines:continue
            venue=lines[-1] if len(lines)>1 and ROOM.fullmatch(lines[-1]) else None
            title=' '.join(lines[:-1] if venue else lines)
            prefix=re.match(r'^(Lab|Online|Hybrid)-',title,re.I)
            if prefix:title=title[prefix.end():]
            raw='\n'.join(lines)
            for field,value in [('course_name',title),('location',venue)]:
                if not value or field in authority.get('applicability',{}):continue
                if not any(n.state=='PRESENT' and n.value==value for n in group.domains[field]):
                    observed.append({'group_id':group.group_id,'field':field,'raw':raw,'value':value,'engine':'Windows-native-retained-reading',
                        'confidence':None,'bbox':{'x0':box[0],'y0':box[1],'x1':box[2],'y1':box[3],'coordinate_space':'PIXELS'}})
        graph=graph.model_copy(update={'evidence':tuple(evidence)})
        base={**old,'packet':packet.model_dump(mode='json'),'sealed_stacked_graph':graph.model_dump(mode='json'),'authority_by_group':mapping}
        refs=[r for r in projection['rows'] if r['scope']['page_id']==page]
        variants=[('candidate_alternatives_only',{**base,'observed_alternatives':observed}),('evidence_gate_only',{**base,'additional_evidence_gate':True})] if components else [('same_fresh_evidence',base),('independent_alternatives_and_gate',{**base,'observed_alternatives':observed,'additional_evidence_gate':True})]
        for label,frame in variants:
            decoded=decode_page(frame,settings,config,projection['gold_fields']);metrics=evaluate(decoded['predictions'],refs)
            good={p for p,r in metrics['exact_pairs']};accept=[r for r in decoded['routing'] if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5]
            record={'page':page,'method':label,'field_alternative_observations':len(observed) if 'observed_alternatives' in frame else 0,
                'metrics':metrics,'accepted':len(accept),'incorrect_accepts':sum(r['ledger_id'] not in good for r in accept),
                'source_groups':len(graph.groups),'search_status':decoded['status'],'routing':decoded['routing'],
                'predictions':decoded['predictions'],'source_present_Gold_values_used':False}
            if components:save(PRIVATE/'evidence_policy_components'/f'{page}_{label}.json',record)
            if calendar_only or components:
                previous=read(PRIVATE/'evidence_policy'/f'{page}_{label}.json') if not components else record
                if not components and digest(previous)!=digest(record):raise ValueError('Frozen development comparison changed during calendar execution')
                initial=tuple(Entry.model_validate(e) for e in oracle['initial_snapshots'][page])
                entries,operations=calendar_page(decoded,initial,.5)
                targets=[r for r in oracle['rows'] if r['page_id']==page]
                keys={r['stable_key'] for r in targets if r.get('stable_key')}
                checked=[]
                for target in targets:
                    actual={e.entry_id:payload_digest(e.payload) for e in entries.values() if
                        (e.payload.stable_key==target['stable_key'] if target.get('stable_key') else e.payload.stable_key not in keys)}
                    checked.append({'row_id':target['row_id'],'harmful':actual!=target['expected_entries'],
                        'observed_entries':actual,'expected_entries':target['expected_entries']})
                calendar_record={'page':page,'method':label,'operations':operations,'rows':checked}
                save(PRIVATE/'evidence_policy_calendar'/f'{page}_{label}.json',calendar_record)
                calendar_rows.append(calendar_record)
            elif not components:save(PRIVATE/'evidence_policy'/f'{page}_{label}.json',record)
            results.append(record)
        print('evidence-policy',page,len(observed),flush=True)
    summary={}
    labels=('candidate_alternatives_only','evidence_gate_only') if components else ('same_fresh_evidence','independent_alternatives_and_gate')
    for label in labels:
        rs=[r for r in results if r['method']==label];t,f,n=[sum(r['metrics']['exact_event'][k] for r in rs) for k in ('tp','fp','fn')]
        k=sum(r['accepted'] for r in rs);wrong=sum(r['incorrect_accepts'] for r in rs)
        summary[label]={'tp':t,'fp':f,'fn':n,'f1':2*t/(2*t+f+n),'accepted':k,'incorrect_accepts':wrong,'coverage':k/217,
            'risk':wrong/k if k else None,'source_alternative_observations':sum(r['field_alternative_observations'] for r in rs)}
    if calendar_only or components:
        metric_summary=summary
        from collections import Counter
        summary={}
        for label in labels:
            source=[r for r in calendar_rows if r['method']==label];rows=[x for r in source for x in r['rows']];actions=Counter()
            for r in source:actions.update(r['operations'])
            summary[label]={'harmful':sum(r['harmful'] for r in rows),'common_rows':len(rows),
                'HFSL':sum(r['harmful'] for r in rows)/len(rows),'operations':dict(actions)}
        save(OUT/('evidence_policy_components_results.json' if components else 'evidence_policy_calendar_results.json'),{'component_metrics':metric_summary if components else None,'scope':'20 DEVELOPMENT PAGES, controlled initial state; in-memory full eligibility and planner, no external writes',
            'results':summary,'new_independent_claim':False,'persistent_adapter_regression_tests_reused':True})
        print(summary,flush=True);return
    save(OUT/'evidence_policy_results.json',{'scope':'20 DEVELOPMENT PAGES ONLY; post-exposure exploratory, not formal selection','results':summary,
        'criterion':'Unchanged exact matcher; only two approved DEV unknown venues masked. New gate is stricter, never a write permission.',
        'regression_handling':'Variant remains opt-in; stable default is retained regardless of development results.'})
    print(summary,flush=True)
if __name__=='__main__':main(calendar_only='--calendar' in sys.argv,components='--components' in sys.argv)

