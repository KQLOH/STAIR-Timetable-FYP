"""Bounded rereading of unresolved printed fields, never spelling corrections."""
import re
from PIL import ImageOps
from backend.services.ocr_runtime import detect_runtime, _LOCK


def reread(image, box, *, venue=False, session_type=False):
    import numpy as np
    import pytesseract
    crop=image.crop(box).convert('RGB');result={}
    runtime=detect_runtime()
    with _LOCK:
        old=pytesseract.pytesseract.tesseract_cmd
        pytesseract.pytesseract.tesseract_cmd=runtime.executable
        try:
            data=pytesseract.image_to_data(crop,lang='eng',config='--psm 6',output_type=pytesseract.Output.DICT,timeout=30)
            lines={}
            for i,text in enumerate(data['text']):
                if text.strip():lines.setdefault((data['block_num'][i],data['par_num'][i],data['line_num'][i]),[]).append(i)
            rows=[]
            for indices in lines.values():
                rows.append((' '.join(data['text'][i] for i in indices),min(data['top'][i] for i in indices),max(data['top'][i]+data['height'][i] for i in indices)))
            course=next((i for i,(t,_,_) in enumerate(rows) if re.search(r'\b[A-Z]{2,6}\d{3,4}\b',t)),None)
            if course is None:return result
            for index,(text,top,bottom) in enumerate(rows):
                if index<=course or index>course+2:continue
                band=crop.crop((0,max(0,top-4),crop.width,min(crop.height,bottom+4)))
                if venue and re.fullmatch(r'[A-Za-z0-9()\-]{2,21}',text) and re.search(r'\d',text):
                    # The observed venue slot admits codes, not arbitrary words.
                    reads=[]
                    for source in (band,band.convert('L').point(lambda v:255 if v>160 else 0)):
                        source=ImageOps.expand(source,border=15,fill='white')
                        reads.append(pytesseract.image_to_string(source,lang='eng',config='--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-',timeout=30).strip())
                    if reads[0]==reads[1] and re.fullmatch(r'[A-Z]+\d+[A-Z]?',reads[0]):
                        source=ImageOps.expand(band,border=15,fill='white')
                        boxes=pytesseract.image_to_boxes(source,lang='eng',config='--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-',timeout=30).splitlines()
                        characters=[line.split() for line in boxes]
                        glyph_reads=[];value=list(reads[0]);ambiguous=False
                        if ''.join(c[0] for c in characters)==reads[0]:
                            for pos,(char,left,low,right,high,_) in enumerate(characters):
                                if char not in {'O','I'} or pos==0:continue
                                glyph=source.crop((int(left)-2,source.height-int(high)-2,int(right)+2,source.height-int(low)+2))
                                glyph=glyph.resize((glyph.width*3,glyph.height*3));glyph=ImageOps.expand(glyph,border=20,fill='white')
                                pair=[pytesseract.image_to_string(glyph,lang='eng',config=f'--psm {psm}',timeout=30).strip() for psm in (7,10)]
                                glyph_reads.append([pos,pair])
                                if pair[0]==pair[1] and re.fullmatch(r'[A-Z0-9]',pair[0]):value[pos]=pair[0]
                                else:ambiguous=True
                        resolved=''.join(value)
                        if ambiguous or not re.fullmatch(r'[A-Z]+\d+[A-Z]?',resolved):continue
                        result['location']={'value':reads[0],'readings':reads,'original_reading':text,'box':(box[0],box[1]+max(0,top-4),box[2],box[1]+bottom+4),'method':'isolated-venue-line-psm7-code-alphabet-two-view-agreement'}
                        result['location'].update(value=resolved,glyph_readings=glyph_reads)
                if session_type and index==course+1 and re.fullmatch(r'[()A-Za-z0-9]{1,3}',text):
                    # Separate the printed parentheses from the central glyph.
                    mask=np.asarray(band.convert('L'))<160
                    columns=np.flatnonzero(mask.sum(axis=0)>1)
                    runs=[]
                    for x in columns:
                        if not runs or x>runs[-1][-1]+1:runs.append([])
                        runs[-1].append(int(x))
                    if len(runs)!=3:continue
                    middle=runs[1]
                    # Projection finds the dark stem; retain the faint crossbar
                    # between the parentheses rather than clipping to that stem.
                    left,right=runs[0][-1]+1,runs[2][0]
                    glyph=band.crop((left,0,right,band.height))
                    glyph=glyph.resize((glyph.width*3,glyph.height*3))
                    glyph=ImageOps.expand(glyph,border=20,fill='white')
                    reads=[pytesseract.image_to_string(glyph,lang='eng',config=f'--psm {psm}',timeout=30).strip() for psm in (10,13)]
                    if reads[0]==reads[1] and reads[0] in {'L','T','P'}:
                        result['session_type']={'value':{'L':'Lecture','T':'Tutorial','P':'Practical'}[reads[0]],'readings':reads,'original_reading':text,'box':(box[0]+left,box[1]+max(0,top-4),box[0]+right,box[1]+bottom+4),'method':'parenthesized-type-central-glyph-two-psm-agreement'}
        finally:pytesseract.pytesseract.tesseract_cmd=old
    return result
