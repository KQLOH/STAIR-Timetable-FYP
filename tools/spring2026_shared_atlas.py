"""Expose the frozen OCR atlas as native token boxes for all comparators.

This observes the selected crop reader without changing its return values.
No reference values, inferred course fields or inferred clocks become tokens.
"""
from math import isclose
import json
from pathlib import Path
import pytesseract
from PIL import Image


def acquire_tokens(directory,stacked_module,sidecar,packet,*,robust=False):
    image=Image.open(directory/'source_200dpi.png').convert('RGB')
    body=Image.open(directory/'source_400dpi.png').convert('RGB')
    read=lambda name:json.loads((directory/name).read_text(encoding='utf-8-sig'))
    fused=read('fused_readings.json');original=read('body_readings.json')
    old_reader=stacked_module.crop_reader;old_data=pytesseract.image_to_data
    tokens=[];covered=[];counter=0
    def reader(source,crops,**kwargs):
        nonlocal counter
        observed=[]
        def collect(*args,**options):
            result=old_data(*args,**options);observed.append(result);return result
        pytesseract.image_to_data=collect
        try:result=old_reader(source,crops,**kwargs)
        finally:pytesseract.image_to_data=old_data
        if not crops:return result
        data,=observed
        policy=kwargs.get('body_policy') or stacked_module.BODY_POLICY
        scale=2 if kwargs.get('digits') else policy['ocr_scale'] if kwargs.get('character_only') else 1.5
        scale*=policy.get('scale_boost',1)
        sx,sy=image.width/source.width,image.height/source.height
        mappings=[];y=28
        for key,box in crops:
            height=max(1,round((box[3]-box[1])*scale))
            mappings.append((key,y,y+height,box));y+=height+28
            covered.append([box[0]*sx,box[1]*sy,box[2]*sx,box[3]*sy])
        for i,text in enumerate(data['text']):
            if not text.strip():continue
            top=data['top'][i];height=data['height'][i];centre=top+height/2
            owner=next((m for m in mappings if m[1]<=centre<m[2]),None)
            if not owner or top<owner[1] or top+height>owner[2]:continue
            key,start,_,box=owner;tile_x=(data['left'][i]-15)/scale;tile_y=(centre-start)/scale
            line=(data['block_num'][i],data['par_num'][i],data['line_num'][i])
            confidence=float(data['conf'][i])/100
            if kwargs.get('character_only'):
                region=next((r for r in fused['regions'] if (r['day'],r['slots'][0],r['slots'][1]+1)==key),None)
                if region:
                    found=[w for w in region['ocr_words'] if tuple(w['line'])==line
                           and isclose(w['tile_x'],tile_x,abs_tol=1e-6) and isclose(w['tile_y'],tile_y,abs_tol=1e-6)]
                    if len(found)==1:text=found[0]['text'];confidence=found[0]['confidence']
            left=(box[0]+tile_x)*sx;top_source=(box[1]+(top-start)/scale)*sy
            counter+=1
            tokens.append({'token_id':f'atlas-{counter:05d}','text':text,
                'bbox':[left,top_source,left+data['width'][i]/scale*sx,top_source+height/scale*sy],
                'confidence':confidence,'page_num':1,'reading_order':counter})
        return result
    stacked_module.crop_reader=reader
    try:replayed=stacked_module.read_groups(image,sidecar,body_image=body,robust=robust)
    finally:stacked_module.crop_reader=old_reader;pytesseract.image_to_data=old_data
    # Equal original readings prove the observer did not substitute OCR or
    # change the production evidence. JSON round-trip normalises integer keys.
    if json.loads(json.dumps(replayed))!=original:raise ValueError('Frozen OCR atlas replay differs from original capture')
    for word in sidecar.words:
        b=word.bbox;x=(b.x0+b.x1)/2;y=(b.y0+b.y1)/2
        if any(a<=x<=c and d<=y<=e for a,d,c,e in covered):continue
        tokens.append({'token_id':word.evidence_id,'text':word.text,'bbox':[b.x0,b.y0,b.x1,b.y1],
            'confidence':word.confidence,'reading_order':counter+word.reading_order,'page_num':1})
    return {'source_id':packet.source.source_document_id,'page_id':directory.name,'split':'test',
        'width':image.width,'height':image.height,'image_path':str((directory/'source_200dpi.png').resolve()),
        'tokens':tokens,'raw_text':'\n'.join(t['text'] for t in tokens),
        'policy':'Native selected OCR atlas boxes, frozen source-only cross-engine/glyph corroboration; no reconstructed event fields or Gold present values.'}
