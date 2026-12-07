"""Source-dated week-grid OCR profile, including two-line clock headers.

No institutional defaults, source-specific course/room strings, inferred term,
independent verification or calendar approval. Unsupported cells stay unresolved.
"""
from datetime import date
import re
from uuid import uuid5,NAMESPACE_URL
from backend.layout.ruled_capture import visible_grid
from backend.research.stacked_grid_ocr import crop_reader
from backend.layout.clock_axis import resolve_axis
from backend.models.event import CanonicalEvent,CanonicalTimetable,EventRevision,EventContent,FieldObservation,EventIdentity
from backend.models.evidence import EvidenceSpan,BoundingBox,ParseIssue
from backend.reconstruction.models import digest

VERSION='source-dated-week-grid-v1'
DETAIL_VERSION='source-dated-week-details-v2'
COURSE=re.compile(r'\b[A-Z]{2,6}\d{3,4}[A-Z]?\b')
DATE=re.compile(r'\b\d{4}-\d{2}-\d{2}\b')
CLOCK=re.compile(r'\b\d{1,2}:\d{2}\b')

def extract_dated_pdf(filename,content_type,content,*,details=False):
    from backend.services.file_extractor import extract_document
    from backend.services.extraction_adapter import adapt_extraction
    import pypdfium2 as pdfium
    if not content.startswith(b'%PDF'):raise ValueError('DATED_WEEK_PDF_REQUIRED')
    document=extract_document(filename,content_type,content,force_ocr=True)
    packet=adapt_extraction(document)
    with pdfium.PdfDocument(content) as doc:
        image=doc[0].render(scale=200/72).to_pil().convert('RGB')
        if image.width*image.height>8_000_000:raise ValueError('DATED_WEEK_PIXEL_CAP')
        parsed,trace=parse_week(packet,image,details=details)
    return {'data':parsed.model_dump(mode='json'),'layout_profile':DETAIL_VERSION if details else VERSION,'layout_evidence':None,
        'source_derivation':trace,'research_status':'OPT_IN_EXPLORATORY_PARTIAL_FIELDS',
        'scope':'First source-dated weekly grid; overview/other pages are not silently treated as additional sessions.',
        'calendar_write_authorized':False}

def parse_week(packet,image,*,timezone=None,details=False):
    candidates=[]
    for threshold in (210,230,245):
        grid=visible_grid(image,pixel_threshold=threshold)
        if grid['status']=='MEASURED' and len(grid['ys'])>=9 and len(grid['xs'])>=8:candidates.append(grid)
    if not candidates:return packet.model_copy(update={'events':()}),{'status':'UNSUPPORTED_GRID','events':0}
    grid=min(candidates,key=lambda g:(abs(len(g['ys'])-10),g['pixel_threshold']))
    xs,ys=grid['xs'],grid['ys']
    if not 9<=len(ys)<=12:return packet.model_copy(update={'events':()}),{'status':'UNSUPPORTED_WEEK_ROWS','events':0}
    crops=[];cells=[]
    for row in range(len(ys)-1):
        # Visible closed separators; do not split merged source sessions.
        boundaries=[i for i,c in enumerate(grid['raw_vertical_coverage'][row]) if c>=.94]
        for left,right in zip(boundaries,boundaries[1:]):
            box=(xs[left]+2,ys[row]+2,xs[right]-2,ys[row+1]-2)
            if box[0]>=box[2] or box[1]>=box[3]:continue
            import numpy as np
            ink=np.asarray(image.crop(box).convert('L'))<160
            if int(ink.sum())<12:continue
            key=len(cells);cells.append({'row':row,'left':left,'right':right,'bbox':box});crops.append((key,box))
    if len(crops)>72:raise ValueError('DATED_WEEK_CELL_CAP')
    words=crop_reader(image,crops)
    def text(key):return ' '.join(w['text'] for w in words[key])
    def score(key):
        values=[w['confidence'] for w in words[key] if w.get('confidence') is not None]
        return sum(values)/len(values) if values else None
    daydates={}
    for i,c in enumerate(cells):
        if c['left']==0:
            found=DATE.findall(text(i))
            if len(set(found))==1:
                try:daydates[c['row']]=date.fromisoformat(found[0])
                except ValueError:pass
    if len(daydates)<3:return packet.model_copy(update={'events':()}),{'status':'INSUFFICIENT_SOURCE_DATES','events':0}
    header=min(daydates)
    top={c['left']:i for i,c in enumerate(cells) if c['row']==0 and c['left']>0}
    lower={c['left']:i for i,c in enumerate(cells) if c['row']==1 and c['left']>0 and c['row']<header}
    pairs=[];columns=[]
    for col in sorted(top):
        a=CLOCK.findall(text(top[col]));b=CLOCK.findall(text(lower[col])) if col in lower else []
        if len(a)==2:pairs.append(tuple(a));columns.append((col,cells[top[col]]['right']));lower[col]=top[col]
        elif len(a)==len(b)==1:pairs.append((a[0],b[0]));columns.append((col,cells[top[col]]['right']))
    complete=bool(columns and columns[0][0]==1 and columns[-1][1]==len(xs)-1 and all(a[1]==b[0] for a,b in zip(columns,columns[1:])))
    axis=resolve_axis(pairs,same_day_axis_confirmed=complete and len(daydates)>=3)
    if axis['status']!='RESOLVED_UNIQUE':return packet.model_copy(update={'events':()}),{'status':'UNRESOLVED_CLOCK_AXIS','proof':axis,'events':0,
        'columns':columns,'grid_shape':[len(xs),len(ys)],'date_rows':list(daydates),
        'header_readings':[(c['row'],c['left'],c['right'],text(i)) for i,c in enumerate(cells) if c['row']<2]}
    evidence=list(packet.evidence);events=[];issues=[]
    for i,cell in enumerate(cells):
        if cell['row']<header or cell['left']==0:continue
        raw=text(i);code=COURSE.search(raw)
        if not code:continue
        scoped=[j for j,(a,b) in enumerate(columns) if a>=cell['left'] and b<=cell['right']]
        if (cell['row'] not in daydates or not scoped or columns[scoped[0]][0]!=cell['left'] or columns[scoped[-1]][1]!=cell['right']):
            issues.append(ParseIssue(code='DATED_WEEK_UNRESOLVED_SOURCE_CELL'));continue
        sid='dated-cell:'+digest([packet.source.content_sha256,cell,raw]);bbox=BoundingBox(x0=cell['bbox'][0],y0=cell['bbox'][1],x1=cell['bbox'][2],y1=cell['bbox'][3],coordinate_space='PIXELS')
        evidence.append(EvidenceSpan(evidence_id=sid,source_document_id=packet.source.source_document_id,route='ocr',raw_text=raw,bbox=bbox,page=1,confidence=score(i)))
        # Bind date/header evidence as separate source spans, not a fabricated
        # date or time appended to the body OCR text.
        refs=[sid]
        for key in [k for k,c in enumerate(cells) if c['row']==cell['row'] and c['left']==0]+[top[columns[j][0]] for j in scoped]+[lower[columns[j][0]] for j in scoped]:
            eid='dated-header:'+digest([packet.source.content_sha256,cells[key],text(key)])
            if eid not in {e.evidence_id for e in evidence}:
                box=cells[key]['bbox']
                evidence.append(EvidenceSpan(evidence_id=eid,source_document_id=packet.source.source_document_id,route='ocr',raw_text=text(key),page=1,confidence=score(key),bbox=BoundingBox(x0=box[0],y0=box[1],x1=box[2],y1=box[3],coordinate_space='PIXELS')))
            refs.append(eid)
        content={'course_code':code.group(),'day_of_week':daydates[cell['row']].isoweekday(),'date':daydates[cell['row']],
            'start_time':axis['intervals'][scoped[0]][0],'end_time':axis['intervals'][scoped[-1]][1]}
        kind=re.search(r'\(([LTP])\)',raw)
        if kind:content['session_type']={'L':'Lecture','T':'Tutorial','P':'Practical'}[kind[1]]
        marker=None;venue_marker=None
        if details:
            # Explicit cell grammar: code (type) venue lecturer clock interval.
            # No neighbouring session supplies a missing or unclear type.
            metadata=re.search(r'\b'+re.escape(code.group())+r'\s*\((?P<type>[A-Za-z0-9])\)\s+'
                r'(?P<venue>\S{2,21})\s+(?P<lecturer>[A-Za-z][A-Za-z .\'-]+?)\s+'
                r'\d{1,2}:\d{2}\s*[AP]M\s*[-–—]',raw)
            if metadata:
                # OCR punctuation in a room code is unresolved, not repaired by guessing.
                if re.fullmatch(r'[A-Z][A-Z0-9-]{1,20}',metadata['venue']):content['location']=metadata['venue']
                else:venue_marker=metadata['venue']
                content['lecturer']=metadata['lecturer'].strip()
                if metadata['type'] not in {'L','T','P'}:marker=metadata['type']
        if details and ('location' not in content or 'session_type' not in content):
            from backend.layout.cell_fields import reread
            recovered=reread(image,cell['bbox'],venue='location' not in content,session_type='session_type' not in content)
            for field,reading in recovered.items():
                eid='dated-field:'+digest([packet.source.content_sha256,cell,field,reading])
                field_box=BoundingBox(x0=reading['box'][0],y0=reading['box'][1],x1=reading['box'][2],y1=reading['box'][3],coordinate_space='PIXELS')
                import json
                reading_text=reading['value'] if field=='location' else reading['readings'][0]
                evidence.append(EvidenceSpan(evidence_id=eid,source_document_id=packet.source.source_document_id,route='ocr',raw_text=reading_text,bbox=field_box,page=1,transformations=(reading['method'],'original-ocr:'+reading['original_reading'],'recognition-trace:'+json.dumps(reading.get('glyph_readings',reading['readings'])))))
                refs.append(eid);content[field]=reading['value']
        if re.search('replac',raw,re.I):content['source_class_status']='replacement'
        version=DETAIL_VERSION if details else VERSION
        scores=[e.confidence for e in evidence if e.evidence_id in refs and e.confidence is not None]
        observations=[FieldObservation(field_name=f,state='PRESENT',evidence_ids=tuple(refs),origin='derived',confidence=min(scores) if scores else None,
            transformations=(version,'measured-header-cell-association')) for f in content]
        uncertain={k:v for k,v in {'session_type':marker,'location':venue_marker}.items() if v}
        observations.extend(FieldObservation(field_name=f,state='UNRESOLVED' if f in uncertain else 'MISSING',
            raw_value=uncertain.get(f),evidence_ids=(sid,) if f in uncertain else ()) for f in EventContent.model_fields if f not in content)
        rev=EventRevision(revision_id=uuid5(NAMESPACE_URL,sid+':'+version) if details else uuid5(NAMESPACE_URL,sid),source_document_id=packet.source.source_document_id,method_id=version,configuration_digest=digest(version),
            content=EventContent.model_validate(content),observations=tuple(observations))
        events.append(CanonicalEvent(candidate_id=sid,identity=EventIdentity(event_id=uuid5(NAMESPACE_URL,'event:'+sid)),revision=rev,extraction_status='PARTIAL'))
    return CanonicalTimetable(source=packet.source,evidence=tuple(evidence),events=tuple(events),issues=tuple(issues)),{
        'status':'SOURCE_DATED_PARTIAL_FIELDS','events':len(events),'clock_proof':axis,'source_dates':len(daydates),
        'timezone_not_assumed':True,'unverified_location_and_lecturer_retained_missing':not details,
        'literal_detail_profile':details,'calendar_write_authorized':False}
