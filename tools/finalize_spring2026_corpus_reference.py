"""Source-only corpus disposition using confirmed team references and frozen rules.

No predictions, OCR captures, recommendation windows, or model outputs are read.
Outstanding dispositions remain explicit; this is not a fabricated Gold release.
"""
import csv
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.models.evidence import EvidenceSpan
from backend.research.integrity import file_sha256
from tools.close_spring2026_development import wire

H=ROOT/'outputs/Chapter56_Experiment_Handover'
B=ROOT/'data/private_review/Spring2026_PRE02_Binding'
SOURCE_INDEX=Path('C:/Users/Asus/Documents/FYP/outputs/Chapter56_CUI_Spring2026_Reserve/page_source_inventory.json')
TEAM=ROOT/'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl'
PRIVATE=ROOT/'data/private_review/Spring2026_corpus_closure_v1'
OUT=H/'PRE01_Final_Closure'
MODE=re.compile(r'^(Lab|Online|Hybrid)[-: ]+',re.I)
ROOM=re.compile(r'(?:[A-Z]{1,4}-?\d{1,3}[A-Z]?|[A-Z]\d+-Lab|Lab-[A-Z]\d*|[\w .&/()\-]*\bLab(?:[- ][A-Z0-9]+)?(?: \([A-Z]-\d+\))?|RTES / DSD / CA \([A-Z]-\d+\)|Seminar Hall|CoE)',re.I)


def save(path,value):
    with path.open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,indent=2)


def table(path,rows):
    with path.open('x',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def field_split(record):
    lines=[line.strip() for line in record['native_source_text'].splitlines() if line.strip()]
    prefix=MODE.match(lines[0]); venue=None;split=len(lines)
    proposed=record['proposed_fields']['location']['value']
    for index in range(1,len(lines)):
        tail=' '.join(lines[index:])
        if (proposed and tail==' '.join(str(proposed).split())) or ROOM.fullmatch(tail):
            venue=tail;split=index;break
    title=' '.join(lines[:split])
    if prefix:title=title[prefix.end():]
    # A slash in a named lab with no unique printed room code is genuinely
    # unresolved under the same source interpretation as DEV-012-01/02.
    unresolved=bool(venue and ' / ' in venue and not re.search(r'\([A-Z]-\d+\)',venue))
    return title,venue,'Practical' if prefix and prefix[1].lower()=='lab' else None,unresolved


def main():
    PRIVATE.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
    records=[json.loads(line) for line in TEAM.read_text(encoding='utf-8-sig').splitlines()]
    index={r['page']:r for r in json.loads(SOURCE_INDEX.read_text())}
    partition=json.loads((B/'approved_partition_manifest.json').read_text())['pages']
    pages={r['page_number']:r for r in partition if r['partition']!='development'}
    for number,metadata in pages.items():metadata.setdefault('page_id',f'page_{number:03d}')
    registry=file_sha256(B/'exact_event_field_registry_v1.json')
    source_hash=json.loads((B/'authorized_development_v2/source_manifest.json').read_text())[0]['original_sha256']
    labels=[];pending=[];changes=[];by_page=defaultdict(list);inconsistencies=[];ownership_repairs=[]
    for original in records:
        page=original['page'];number=int(original['region_candidate_id'].rsplit('R',1)[1])-1
        native=index[page]['events'][number]
        if native['bbox_pdf_points']!=original['source_box_pdf_points']:
            inconsistencies.append(original['region_candidate_id']);continue
        if ' '.join(native['text'].split())!=' '.join(original['native_source_text'].split()):
            # crop() includes partly intersecting glyphs from a neighbouring
            # cell. Resolve a disagreement only from strict source ownership.
            import pdfplumber
            with pdfplumber.open(B/'original_comsats.pdf') as document:
                page_source=document.pages[page-1];box=tuple(original['source_box_pdf_points'])
                contained=page_source.within_bbox(box).extract_text() or ''
                overlapping=page_source.crop(box).extract_text() or ''
                if (' '.join(contained.split())!=' '.join(native['text'].split())
                        or ' '.join(overlapping.split())!=' '.join(original['native_source_text'].split())):
                    inconsistencies.append(original['region_candidate_id']);continue
                foreign=[{k:c[k] for k in ('text','x0','x1','top','bottom')} for c in page_source.chars
                    if c['text'].strip() and c['x0']<box[0]<c['x1'] and box[1]<=c['top']<=box[3]
                    and (c['x0']+c['x1'])/2<box[0]]
                ownership_repairs.append({'record_id':original['region_candidate_id'],
                    'original_review_text':original['native_source_text'],'source_owned_text':contained,
                    'foreign_glyphs':foreign,'reason':'Neighbour glyph intersects crop but its centre lies outside this source cell.'})
                original={**original,'native_source_text':contained}
        title,venue,kind,unknown=field_split(original)
        ident=original['region_candidate_id']
        sid='cui-sp26-'+hashlib.sha256(json.dumps([source_hash,page,original['source_box_pdf_points']],separators=(',',':')).encode()).hexdigest()
        row={'record_id':ident,'source_session_id':sid,'native_source':original['native_source_text'],
             'proposed_course_name':title,'weekday':original['proposed_fields']['day_of_week']['value'],
             'start_time':original['proposed_fields']['start_time']['value'],
             'end_time':original['proposed_fields']['end_time']['value'],'type_value':kind or '',
             'timetable_cohort':index[page]['cohort'],'room_value':venue if venue and not unknown else '',
             'room_state':'UNRESOLVED_PRINTED_ALTERNATIVES' if unknown else 'PRESENT' if venue else 'SOURCE_ABSENT'}
        if native['day']+1!=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday').index(row['weekday'])+1 or native['start']!=row['start_time'] or native['end']!=row['end_time']:
            raise ValueError(f'Confirmed core/source inventory discrepancy: {ident}')
        x0,y0,x1,y1=original['source_box_pdf_points']
        span=EvidenceSpan(evidence_id=f'cell:{ident}',source_document_id='comsats-sp26-classes-20260413-1730',
            route='native_pdf',raw_text=original['native_source_text'],page=page,
            bbox={'x0':x0,'y0':y0,'x1':x1,'y1':y1,'coordinate_space':'PDF_POINTS'})
        revision=wire(row,span,registry)
        annotations=revision.model_dump(mode='json')
        if unknown:
            for observation in annotations['observations']:
                if observation['field_name']=='location':observation['raw_value']=venue
            pending.append({'record_id':ident,'partition':pages[page]['partition'],'source_page':page,
                'source_region':json.dumps(original['source_box_pdf_points']),'source_venue':venue,
                'cause':'Multiple printed laboratory labels without a unique room identifier.',
                'existing_policy_option':'EXCLUDED_AMBIGUOUS with symmetric source-region scoring and transparent counts.',
                'alternative_requires_decision':'Extend field-only UNKNOWN scoring beyond two development records.',
                'team_review_repeated':False})
        source_projection={name:observation['state'] for observation in annotations['observations'] for name in [observation['field_name']]}
        for field,previous in original['proposed_fields'].items():
            now=annotations['content'].get(field)
            if previous['value']!=now or previous['state'] not in ('PROPOSED_'+source_projection.get(field,''),source_projection.get(field)):
                changes.append({'record_id':ident,'field':field,'previous_value':json.dumps(previous['value']),
                    'previous_state':previous['state'],'resolved_value':json.dumps(now),'resolved_state':source_projection.get(field),
                    'basis':'Same source-only normalization and absence rules as frozen development wire(); cohort suffix remains in cohort_id, not a separately labelled section.'})
        item={'record_id':ident,'source_session_id':sid,'source_page':page,'page_id':pages[page]['page_id'],
              'partition':pages[page]['partition'],'dependency_group':pages[page]['dependency_group'],
              'cohort':index[page]['cohort'],'source_evidence':span.model_dump(mode='json'),
              'revision':annotations,'team_review_status':original['review_status'],
              'team_confirmation_refs':original['team_confirmation_refs'],
              'source_disposition':'PENDING_AMBIGUOUS_VENUE' if unknown else 'RESOLVED_SOURCE_FIELDS',
              'formal_gold_released':False}
        labels.append(item);by_page[page].append(item)
    if inconsistencies:raise ValueError('Source inventory mismatches: '+','.join(inconsistencies))
    with (PRIVATE/'source_labels_resolved.jsonl').open('x',encoding='utf-8') as stream:
        for row in labels:stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    table(OUT/'outstanding_source_dispositions.csv',pending)
    table(PRIVATE/'source_field_normalization_log.csv',changes)
    save(PRIVATE/'source_glyph_ownership_corrections.json',ownership_repairs)
    # Source completeness is an event-set check, not a feasible-window filter.
    import pdfplumber
    checks=[];cohort=[]
    with pdfplumber.open(B/'original_comsats.pdf') as pdf:
        for page,metadata in sorted(pages.items()):
            source=index[page];rows=by_page[page];docpage=pdf.pages[page-1]
            words=docpage.extract_words();day_alias={'mo','tu','we','th','fr','sa','su'}
            printed_days={w['text'].lower().strip('.') for w in words if w['text'].lower().strip('.') in day_alias}
            counts=Counter(event['day'] for event in source['events'])
            # All source characters must be attributable to a known body region
            # or lie outside the printed teaching grid. Six points admits glyph
            # overhang at a rule, without moving a source event boundary.
            unmatched=[]
            for char in docpage.chars:
                x=(char['x0']+char['x1'])/2;y=(char['top']+char['bottom'])/2
                if not char['text'].strip() or not (88.92<=x<=780.12 and 113.16<=y<=581.64):continue
                if not any(box[0]-6<=x<=box[2]+6 and box[1]-3<=y<=box[3]+3
                           for box in (event['bbox_pdf_points'] for event in source['events'])):
                    unmatched.append({'text':char['text'],'x':x,'y':y})
            blocked=[r['record_id'] for r in rows if r['source_disposition']!='RESOLVED_SOURCE_FIELDS']
            complete=(len(rows)==len(source['events']) and printed_days==day_alias and not unmatched and not source['issues'])
            check={'source_page':page,'page_id':metadata['page_id'],'partition':metadata['partition'],
                'dependency_group':metadata['dependency_group'],'cohort':source['cohort'],
                'source_sessions':len(source['events']),'confirmed_regions':len(rows),'source_issues':source['issues'],
                'printed_weekdays':sorted(printed_days),'weekday_counts':[counts[i] for i in range(7)],
                'unattributed_source_characters':unmatched,'complete_printed_source_inventory':complete,
                'unresolved_records':blocked,'existing_team_review_reused':True,'independent_blind_review_claimed':False}
            checks.append(check)
            if metadata['partition']=='test':
                cohort.append({'schedule_id':f'S26-TEST-{page:03d}','source_page':page,'dependency_group':metadata['dependency_group'],
                    'cohort':source['cohort'],'printed_sessions':len(rows),'source_complete':complete,
                    'pending_venue_records':','.join(blocked),'source_field_eligible':complete and not blocked,
                    'calendar_scope':'Approved controlled week only; no institutional effective-date claim.',
                    'final_eligibility':'PENDING_COHORT_PROTOCOL_BINDING','selection_used_prediction_or_free_window':False})
            print(f'source-only page {page}: inventory_complete={complete}, pending_venues={len(blocked)}',flush=True)
    save(PRIVATE/'page_source_completeness.json',checks)
    table(OUT/'complete_schedule_source_eligibility.csv',cohort)
    summary={'scope':'SOURCE_ONLY_POST_D2_DISPOSITION; NO_VALIDATION_OR_TEST_INFERENCE',
        'source_regions':len(labels),'source_fields_resolved':sum(r['source_disposition']=='RESOLVED_SOURCE_FIELDS' for r in labels),
        'pending_venue_regions':len(pending),'pending_by_partition':dict(Counter(r['partition'] for r in pending)),
        'partitions':dict(Counter(r['partition'] for r in labels)),
        'source_complete_pages':sum(c['complete_printed_source_inventory'] for c in checks),
        'technical_source_inventory_exceptions':[c['source_page'] for c in checks if not c['complete_printed_source_inventory']],
        'test_source_field_eligible_schedules':sum(c['source_field_eligible'] for c in cohort),
        'confirmed_team_rows_reused':len(records),'independent_review_claimed':False,'new_approval_claimed':False,
        'original_review_records_modified':False,'previous_PRE02_configuration_modified':False,
        'source_glyph_ownership_repairs':ownership_repairs,
        'normalization_policy':{'implementation':'tools.close_spring2026_development.wire',
            'implementation_sha256':file_sha256(ROOT/'tools/close_spring2026_development.py'),
            'source_field_registry_sha256':registry},
        'team_confirmed_source':{'path':str(TEAM.relative_to(ROOT)),'sha256':file_sha256(TEAM)},
        'raw_labels':{'path':str((PRIVATE/'source_labels_resolved.jsonl').relative_to(ROOT)),
            'sha256':file_sha256(PRIVATE/'source_labels_resolved.jsonl')},
        'gold_release':'PENDING_FINAL_AMBIGUITY_DISPOSITION_AND_APPROVAL_BOUND_CLOSURE; labels not misrepresented as final Gold.'}
    save(OUT/'source_disposition_result.json',summary)
    print(json.dumps(summary))


if __name__=='__main__':main()
