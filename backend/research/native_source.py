"""Opt-in native-PDF evidence. No reference labels, OCR scores or calendar grants."""
from copy import deepcopy
from hashlib import sha256
import re

VERSION = 'native-source-geometry-v1'
ROOM = re.compile(r'(?:[A-Z0-9]+-\d+(?:-?[A-Z])?|[A-Z]+\d+-Lab|(?:[\w-]+ )*Lab(?:-[\w]+)?(?: \([A-Z]+-\d+\))?)')

def native_tokens(page, shared):
    """Preserve native word coordinates in the SAME measured raster geometry."""
    sx, sy = shared['width']/page.width, shared['height']/page.height
    words = []
    for index, word in enumerate(page.extract_words(x_tolerance=2, y_tolerance=2)):
        words.append({'token_id':'native-'+sha256(f'{shared["page_id"]}|{index}|{word}'.encode()).hexdigest(),
            'text':word['text'],'bbox':[word['x0']*sx,word['top']*sy,word['x1']*sx,word['bottom']*sy],
            'confidence':None,'page_num':1,'reading_order':index,'route':'native_pdf'})
    return {**deepcopy(shared),'tokens':words,'raw_text':page.extract_text() or '',
            'policy':{'version':VERSION,'ocr_confidence_invented':False,'references_used':False}}

def native_body_tokens(page, shared, readings):
    """Matched hybrid condition: identical original OCR headers, native body.

    Both baseline and graph builder see the same admissible source evidence.
    Cell membership is measured geometry, never an annotation label.
    """
    native=native_tokens(page,shared)
    def inside(word):
        x,y=(word['bbox'][0]+word['bbox'][2])/2,(word['bbox'][1]+word['bbox'][3])/2
        return any(r['bbox'][0]<=x<=r['bbox'][2] and r['bbox'][1]<=y<=r['bbox'][3] for r in readings['regions'])
    words=[{**word,'route':word.get('route','ocr')} for word in shared['tokens'] if not inside(word)]
    words.extend(word for word in native['tokens'] if inside(word))
    words.sort(key=lambda w:(w['bbox'][1],w['bbox'][0],w['token_id']))
    return {**deepcopy(shared),'tokens':words,'raw_text':'\n'.join(word['text'] for word in words),
            'policy':{'version':VERSION+'-matched-hybrid','header':'identical original OCR',
                      'body':'native PDF literals within measured cells','references_used':False}}

def cell_text(tokens, box):
    selected=[w for w in tokens if box[0] <= (w['bbox'][0]+w['bbox'][2])/2 <= box[2]
              and box[1] <= (w['bbox'][1]+w['bbox'][3])/2 <= box[3]]
    rows=[]
    for word in sorted(selected,key=lambda w:(w['bbox'][1],w['bbox'][0])):
        height=max(1,word['bbox'][3]-word['bbox'][1]);cy=(word['bbox'][1]+word['bbox'][3])/2
        matches=[r for r in rows if abs(r[0]-cy)<=.4*height]
        if matches:matches[0][1].append(word)
        else:rows.append((cy,[word]))
    return '\n'.join(' '.join(w['text'] for w in sorted(row,key=lambda w:w['bbox'][0])) for _,row in rows)

def native_readings(readings, shared):
    """Reuse measured cell/axis ownership, acquire body values from native words.

    Temporal interpretation is held constant in this body-acquisition condition.
    Old OCR remains in its separate immutable capture, not silently relabelled.
    """
    result=deepcopy(readings)
    result['day_crops']={int(day):value for day,value in result['day_crops'].items()}
    for region in result['regions']:
        raw=cell_text(shared['tokens'],region['bbox']);lines=raw.splitlines()
        if not lines:raise ValueError('EMPTY_NATIVE_CELL')
        venue=lines[-1] if len(lines)>1 and ROOM.fullmatch(lines[-1]) else None
        region.update(raw=raw,course=' '.join(lines[:-1] if venue else lines),venue=venue,
                      ocr_words=[],field_status='NATIVE_PDF_LITERAL_NOT_HUMAN_CONFIRMED')
        for key in ('line_support_acquisition','line_text_acquisition','spatial_word_acquisition','glyph_acquisition'):
            region.pop(key,None)
    result['body_preprocessing']=VERSION
    return result

def bind_native_routes(graph):
    """Native cell provenance has no OCR confidence. Keep temporal OCR unchanged."""
    ids={eid for g in graph.groups for field in ('course_name','location','session_type')
         for node in g.domains.get(field,()) if node.state in {'PRESENT','UNRESOLVED'} for eid in node.evidence_ids}
    evidence=tuple(e.model_copy(update={'route':'native_pdf','confidence':None,
                    'transformations':(*e.transformations,VERSION)}) if e.evidence_id in ids else e for e in graph.evidence)
    groups=tuple(g.model_copy(update={'domains':{field:tuple(n.model_copy(update={'confidence':None,
        'transformations':(*n.transformations,VERSION)}) if set(n.evidence_ids)&ids else n for n in nodes)
        for field,nodes in g.domains.items()}}) for g in graph.groups)
    return graph.model_copy(update={'groups':groups,'evidence':evidence})
