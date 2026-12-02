"""Raster glyph corroboration using fonts fitted on agreeing source OCR controls.

No PDF text, reference annotations or room-name lexicon is consumed. Similarity
is a geometry diagnostic, never an invented OCR confidence.
"""
import argparse
import json
from pathlib import Path
import string

import numpy as np
from PIL import Image,ImageDraw,ImageFont

ALPHABET=string.ascii_letters+string.digits+'|-'


def trim(image):
    ink=np.asarray(image.convert('L'))<160
    y,x=np.nonzero(ink)
    return ink[y.min():y.max()+1,x.min():x.max()+1] if len(x) else None


def loss(source,template):
    if abs(source.shape[0]-template.shape[0])>3 or abs(source.shape[1]-template.shape[1])>3:
        return 1.
    shape=(max(source.shape[0],template.shape[0])+6,max(source.shape[1],template.shape[1])+6)
    actual=np.zeros(shape,dtype=bool);actual[3:3+source.shape[0],3:3+source.shape[1]]=source
    best=1.
    for dy in range(1,6):
        for dx in range(1,6):
            proposed=np.zeros(shape,dtype=bool)
            proposed[dy:dy+template.shape[0],dx:dx+template.shape[1]]=template
            union=(actual|proposed).sum()
            if union:best=min(best,float((actual^proposed).sum()/union))
    return best


def templates(font_path,sizes):
    result={ch:[] for ch in ALPHABET}
    for size in sizes:
        font=ImageFont.truetype(str(font_path),size)
        for ch in ALPHABET:
            image=Image.new('L',(100,100),255)
            ImageDraw.Draw(image).text((10,0),ch,font=font,fill=0)
            result[ch].append((size,trim(image)))
    return result


def rank(source,prototypes):
    rows=[]
    for ch,variants in prototypes.items():
        value,size=min((loss(source,image),size) for size,image in variants if image is not None)
        rows.append({'character':ch,'loss':value,'font_size':size})
    return sorted(rows,key=lambda r:(r['loss'],r['character']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    args=parser.parse_args();directory=args.directory;out=directory/'glyph_corroboration.json'
    if out.exists():raise FileExistsError(out)
    characters=json.loads((directory/'character_alternatives.json').read_text())['records']
    manifest={r['id']:r for r in json.loads((directory/'manifest.json').read_text())['images']}
    word_reads={r['id']:r for r in json.loads((directory/'word_alternatives.json').read_text())['records']}
    cases=[];controls=[]
    import re
    for record in characters:
        word=record['word']
        if not re.fullmatch(r'[A-Z0-9]{1,4}-[0-9]{1,4}',word['text']):continue
        source=Image.open(manifest[record['id']]['path']).convert('L')
        tile=source.crop((word['x']-1,word['y']-1,word['x']+word['width']+1,word['y']+word['height']+1))
        glyphs=[]
        for component in record['characters']:
            native=[t for v in component['alternatives'] if v['psm']==10 for t in v['tokens']]
            if len(native)!=1 or len(native[0]['text'])!=1 or native[0]['text'] not in ALPHABET or native[0]['confidence']<.5:
                glyphs=[];break
            left,right=component['x_range']
            glyphs.append({'native':native[0],'ink':trim(tile.crop((left,0,right,tile.height)))})
        if not glyphs:continue
        composed=''.join(g['native']['text'] for g in glyphs)
        independent_whole=next(r for r in word_reads[record['id']]['words'] if r['windows_word']==word)
        agreeing=any(v['text']==word['text'] and min((t['confidence'] for t in v['tokens']),default=0)>=.5
                     for v in independent_whole['alternatives'])
        case={'record':record,'glyphs':glyphs,'composed':composed}
        cases.append(case)
        if agreeing and composed==word['text']:
            controls.extend(glyphs)
    if not controls:raise ValueError('No independently agreeing source glyph controls')
    heights=[c['record']['word']['height'] for c in cases]
    sizes=range(max(8,int(min(heights))),int(max(heights)*1.6)+1)
    font_paths=[Path('C:/Windows/Fonts/arial.ttf'),Path('C:/Windows/Fonts/arialbd.ttf')]
    fits=[]
    for path in font_paths:
        prototypes=templates(path,sizes)
        values=[min(loss(g['ink'],template) for _,template in prototypes[g['native']['text']]) for g in controls]
        fits.append((sum(values)/len(values),str(path),prototypes,values))
    mean,font_path,prototypes,control_losses=min(fits,key=lambda f:(f[0],f[1]))
    rows=[]
    for case in cases:
        word=case['record']['word'];glyph_results=[];supported=True
        for index,glyph in enumerate(case['glyphs']):
            ranked=rank(glyph['ink'],prototypes);winner=ranked[0]
            # Unchanged characters retain native evidence. Changed characters
            # require a unique shape winner at least as good as source controls.
            changed=index>=len(word['text']) or glyph['native']['text']!=word['text'][index]
            valid=(winner['character']==glyph['native']['text'] and winner['loss']<ranked[1]['loss']
                   and winner['loss']<=max(control_losses))
            if changed and not valid:supported=False
            glyph_results.append({'native':glyph['native'],'changed':changed,'shape_supported':valid,'ranked':ranked[:5]})
        if len(case['composed'])!=len(word['text']):supported=False
        rows.append({'id':case['record']['id'],'word':word,'composed':case['composed'],
                     'native_confidence':min(g['native']['confidence'] for g in case['glyphs']),
                     'supported':supported,'glyphs':glyph_results})
    import hashlib
    output={'policy':'native-character-ocr-source-control-shape-v1','reference_values_used':False,
            'font':font_path,'font_sha256':hashlib.sha256(Path(font_path).read_bytes()).hexdigest(),
            'font_control_mean_loss':mean,'control_losses':control_losses,
            'font_fit':[{'font':f[1],'mean_loss':f[0]} for f in fits],
            'control_glyphs':len(controls),'rows':rows,
            'confidence_policy':'Native PSM10 minimum only; template loss is not confidence.'}
    out.write_text(json.dumps(output,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k!='rows'}))
    print([(r['id'],r['word']['text'],r['composed'],r['supported'],r['native_confidence']) for r in rows])


if __name__=='__main__':main()
