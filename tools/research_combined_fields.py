"""Bounded source-field development and separately labelled exposed evaluation.

No protected predictions, real calendars, model tuning or changed criteria.
Run development first; expose is allowed only after its source-code freeze.
"""
from pathlib import Path
from collections import Counter
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from uuid import uuid5, NAMESPACE_URL
import json, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.research_compatible_execution import (PUBLIC as OLD_PUBLIC, DEST as OLD_PRIVATE,
    PRIVATE, FINAL, read, ref, sha, packet_for, source_rectangles)

OUT = ROOT/'outputs/Chapter56_Experiment_Handover/Combined_Field_Recovery_20261201'
DEST = ROOT/'data/private_review/Combined_Field_Recovery_20261201'


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) == json.loads(json.dumps(value, ensure_ascii=False, default=str)):
            return
        raise ValueError('Refuse to overwrite previous evidence: '+str(path))
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, default=str)


def setup():
    from backend.research.spring2026_execution import grid_entry
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json')
    settings, config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    return settings,config,projection


def source_cases(labels, name):
    """Same source-first full-payload recipe, independent of system predictions."""
    from backend.models.event import stable_session_key
    from backend.research.spring2026_oracle import STATE_FIELDS
    cases=[]
    for row in labels:
        if row['source_class']!=name:
            continue
        c=row.get('annotation',row);sid=row['record_id'];day=date(2026,12,7)+timedelta(days=c['day_of_week']-1)
        payload={k:None for k in STATE_FIELDS}
        payload.update(schema_version='m6-local-v1', stable_key=stable_session_key('comsats-lahore-fall2026-public-web',name,sid),
            source_family_id='comsats-lahore-fall2026-public-web',timetable_id=name,source_session_id=sid,
            source_timezone='Asia/Karachi',cohort_id=name,
            title=' · '.join(c.get(k) for k in ('course_code','course_name','session_type','section') if c.get(k)),
            course_code=c['course_code'],course_name=c['course_name'],session_type=c['session_type'],section=c['section'],
            lecturer=c['lecturer'],location=c['venue'],excluded_dates=[],occurrences=[{
                'start':datetime.combine(day,time.fromisoformat(c['start_time']),ZoneInfo('Asia/Karachi')).isoformat(),
                'end':datetime.combine(day,time.fromisoformat(c['end_time']),ZoneInfo('Asia/Karachi')).isoformat(),
                'source_local_date':day.isoformat()}])
        cases.append({'record_id':sid,'expected_payload':payload})
    return cases


def decode_variant(graph, packet, readings, tokens, areas, labels, name, cases, config, settings, projection, prefix):
    from backend.models.event import CanonicalTimetable
    from backend.models.evidence import EvidenceSpan
    from backend.reconstruction.decoder import decode
    from backend.reconstruction.models import digest
    from backend.research.spring2026_execution import decode_page, graph_for_frame, project_event, calendar_page, payload_digest
    from backend.calendar.models import Entry,CalendarPayload
    from tools.spring2026_corrected_execution import matcher
    authority={};extra=[];omit_cells=set();lookup={r['record_id']:r for r in labels}
    for group in graph.groups:
        cell=next((s for s in graph.evidence if s.evidence_id in group.evidence_ids and s.bbox and
            any(list(s.bbox.model_dump().get(k) for k in ('x0','y0','x1','y1'))==r['bbox'] for r in readings['regions'])),None)
        if not cell:
            continue
        box=cell.bbox
        words=[w for w in tokens['tokens'] if box.x0<=(w['bbox'][0]+w['bbox'][2])/2<=box.x1 and box.y0<=(w['bbox'][1]+w['bbox'][3])/2<=box.y1]
        matches={a['record_id'] for w in words for a in areas if a['bbox'][0]-1<=(w['bbox'][0]+w['bbox'][2])/2<=a['bbox'][2]+1
                 and a['bbox'][1]-1<=(w['bbox'][1]+w['bbox'][3])/2<=a['bbox'][3]+1}
        if len(matches)!=1:
            continue
        sid=next(iter(matches));row=lookup[sid]
        if row.get('source_uncertainty_preserved'):
            omit_cells.add(cell.evidence_id)
            continue
        annotation=row.get('annotation',row);eid=prefix+':source-identity:'+sid
        extra.append(EvidenceSpan(evidence_id=eid,source_document_id=graph.source.source_document_id,route='authority',
            raw_text='Source identity/absence only; no source-present values supplied. '+sid,
            locator=row['source_evidence']['selector']))
        absent={('location' if f=='venue' else f):{'state':s,'evidence_ids':[eid],
            'justification':'Source-supported absence; exploratory authority, not new human confirmation.'}
            for f,s in annotation['field_states'].items() if s=='SOURCE_ABSENT' and
            all(n.state=='MISSING' for n in group.domains['location' if f=='venue' else f])}
        authority[group.group_id]={'source_session_id':sid,'identity_evidence_ids':[eid],'applicability':absent}
    graph=graph.model_copy(update={'evidence':(*graph.evidence,*extra)})
    frame={'packet':packet.model_dump(mode='json'),'sealed_stacked_graph':graph.model_dump(mode='json'),
        'scope':{'page_id':name,'timetable_id':name},'authority_by_group':authority,
        'controlled_occurrence':{'week':['2026-12-07','2026-12-13'],'timezone':'Asia/Karachi'}}
    decoded=decode_page(frame,settings,config,projection['gold_fields'])
    # Exclusions use independently source-associated groups, never their score/error.
    omitted=set()
    # Candidate groups are recovered by evidence, not by matching reference fields.
    for event in decoded['events']:
        own={i for o in event.revision.observations for i in o.evidence_ids}
        if omit_cells & own:
            omitted.add(event.candidate_id)
    kept=tuple(e for e in decoded['events'] if e.candidate_id not in omitted)
    decoded={**decoded,'events':kept,'routing':[r for r in decoded['routing'] if r['ledger_id'] not in omitted],
        'predictions':[p for p in decoded['predictions'] if p['id'] not in omitted]}
    if decoded['bundle']:
        decoded['bundle']=decoded['bundle'].model_copy(update={'packet':decoded['bundle'].packet.model_copy(update={'events':kept})})
    mapping={'course_identity':'course_code','weekday':'day_of_week','start':'start_time','end':'end_time',
        'location':'venue','session_type':'session_type','lecturer':'lecturer','section':'section',
        'recurrence':'recurrence','teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}
    refs=[]
    for row in labels:
        if row['source_class']!=name or row.get('source_uncertainty_preserved'):
            continue
        c=row.get('annotation',row)
        refs.append({'id':row['record_id'],'scope':frame['scope'],'fields':{k:{
            'state':c.get('field_states',{}).get(v,'PRESENT' if c.get(v) is not None else 'SOURCE_ABSENT'),
            'value':c.get(v)} for k,v in mapping.items()}})
    metrics=matcher().evaluate(decoded['predictions'],refs,projection['mandatory'],projection['conditional'])
    uncon=decode(graph_for_frame(frame,settings),settings,'unconstrained')
    b3=CanonicalTimetable.model_validate(uncon['canonical_output']['packet']).events if uncon.get('canonical_output') else ()
    b3_predictions=[project_event(e,frame['scope'],projection['gold_fields']) for e in b3 if e.candidate_id not in omitted]
    b3metric=matcher().evaluate(b3_predictions,refs,projection['mandatory'],projection['conditional'])
    calendar=[]
    for state in ('empty','existing_correct'):
        initial=[];expected_digests={}
        source=decoded['bundle'].packet.source if decoded['bundle'] else packet.source
        for case in cases:
            p=CalendarPayload.model_validate({**case['expected_payload'],'candidate_id':'source:'+case['record_id'],
                'revision_id':uuid5(NAMESPACE_URL,'combined-source:'+case['record_id']), 'revision_digest':digest(['source',case['record_id']]),
                'source_document_id':source.source_document_id,'source_content_sha256':source.content_sha256,'mapping_evidence':()})
            initial.append(Entry(entry_id='local-'+digest({'target':'test:pre02-memory','stable_key':p.stable_key}),payload=p))
            expected_digests[case['record_id']]=payload_digest(p)
        if state=='empty':
            initial=[]
        for policy,tau in (('selective',.5),('forced_intent',0.)):
            final,operations=calendar_page(decoded,tuple(initial),tau)
            wrong=[];keys=set()
            for case in cases:
                expected=case['expected_payload'];keys.add(expected['stable_key'])
                actual=[e.payload for e in final.values() if e.payload.stable_key==expected['stable_key']]
                wrong.append({'record_id':case['record_id'],'harmful':len(actual)!=1 or payload_digest(actual[0])!=expected_digests[case['record_id']]})
            remainder=any(e.payload.stable_key not in keys for e in final.values())
            calendar.append({'state':state,'policy':policy,'harmful':sum(r['harmful'] for r in wrong)+int(remainder),
                'oracle_rows':len(cases)+1,'operations':operations,'rows':wrong,'unexpected_remainder':remainder})
    return {'status':decoded['status'],'metrics':metrics,'B3_metrics':b3metric,
        'routing':decoded['routing'],'events':[e.model_dump(mode='json') for e in kept],
        'predictions':decoded['predictions'],'calendar':calendar,'exclusions':sorted(omitted),
        'hard_violation_events':sum(any(t.severity=='HARD' and t.passed is False for t in e.validation.traces) for e in kept)}


def development():
    import pdfplumber
    from backend.models.extraction import DocumentEvidence
    from backend.research.native_source import native_tokens,native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.source_field_acquisition import acquire_fields
    settings,config,projection=setup()
    proposals=read(PRIVATE.parent/'Source_First_Review/Source_First_Annotations_v2.json')['records']
    checks=[r for r in read(OLD_PUBLIC/'Actual_Development_Compatibility_Checks_v2.json')['records'] if r['condition']=='compatible_raw']
    assert {r['source_class'] for r in checks}=={'FA26-BCS-A','FA26-BCS-B'}
    prepared=[]
    for row in checks:
        name=row['source_class'];pdf=ROOT/row['pdf']['path'];capture=read(pdf.with_suffix('.capture.json'))
        raw=DocumentEvidence.model_validate(capture['document']);packet=packet_for(raw,name)
        readings=read(pdf.with_suffix('.measured-header.readings.json'));readings['day_crops']={int(k):v for k,v in readings['day_crops'].items()}
        shared={'source_id':raw.source_id,'page_id':name,'width':capture['sidecar']['pages'][0]['width'],
            'height':capture['sidecar']['pages'][0]['height'],'tokens':[],'raw_text':''}
        source=ROOT/row['source']['path'];labels=[r for r in proposals if r['source_class']==name]
        with pdfplumber.open(pdf) as doc:
            tokens=native_tokens(doc.pages[0],shared);rects=source_rectangles(doc.pages[0],source)
            sx,sy=shared['width']/doc.pages[0].width,shared['height']/doc.pages[0].height
        # Proposal order is source DOM order; record IDs are provenance only.
        from tools.research_source_team_review import inspect_source
        lookup={r['source_evidence']['selector']:r for r in labels}
        areas=[{'record_id':lookup[selector]['record_id'],'bbox':[a*sx,b*sy,c*sx,d*sy]}
            for (selector,_),(a,b,c,d) in zip(inspect_source(source)['observed'].items(),rects,strict=True)]
        cases=source_cases(labels,name)
        prepared.append({'name':name,'packet':packet.model_dump(mode='json'),'readings':native_readings(readings,tokens),
            'tokens':tokens,'areas':areas,'labels':labels,'cases':cases,'source':ref(source)})
    save(DEST/'Development_Inputs_And_Source_Oracle.json',{'scope':'SOURCE_PROPOSALS_DEVELOPMENT_NOT_HUMAN_VERIFIED_FORMAL_GOLD','pages':prepared})
    results=[]
    for p in prepared:
        from backend.models.event import CanonicalTimetable
        packet=CanonicalTimetable.model_validate(p['packet'])
        graph=bind_native_routes(stacked_graph(packet,p['readings'],settings,body_confidence=False,source_field_segmentation=True))
        improved,ledger=acquire_fields(graph,p['readings'],(ROOT/p['source']['path']).read_bytes())
        row={'source_class':p['name'],'ledger':ledger,'variants':{}}
        for method,g in (('previous',graph),('combined',improved)):
            row['variants'][method]=decode_variant(g,packet,p['readings'],p['tokens'],p['areas'],p['labels'],p['name'],p['cases'],config,settings,projection,'development')
        save(DEST/(p['name']+'_development_v2.json'),row)
        results.append({'source_class':p['name'],'file':ref(DEST/(p['name']+'_development_v2.json')),
            'variants':{k:{'exact_event':v['metrics']['exact_event'],'B3_exact_event':v['B3_metrics']['exact_event'],
                'accepted':sum(r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5 for r in v['routing']),
                'calendar':[{a:b for a,b in c.items() if a!='rows'} for c in v['calendar']]} for k,v in row['variants'].items()}})
        print(json.dumps(results[-1],default=str),flush=True)
    save(OUT/'Actual_Development_Results_v2.json',{'scope':'TWO_DESIGNATED_SOURCE_DEVELOPMENT_ONLY; source-derived proposals, not independent Gold',
        'records':results,'core_changed':False,'tau':.5,'real_calendar_writes':False})
    save(OUT/'Development_Implementation_Freeze_v2.json',{'adapter':ref(ROOT/'backend/research/source_field_acquisition.py'),
        'runner':ref(Path(__file__)),'development_results':ref(OUT/'Actual_Development_Results_v2.json'),
        'criteria_unchanged':True,'independent_evaluation_authority':False,
        'next_allowed_scope':'Previously exposed38pages, one descriptive regression pass; not a new independent test.'})


if __name__=='__main__':
    {'development':development}[sys.argv[1]]()
