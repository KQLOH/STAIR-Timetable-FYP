"""Acquire native token OCR on Windows-located raster words, without Gold text."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps
import pytesseract

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.services.ocr_runtime import detect_runtime


def recognise_word(task):
    source,word,*modes=task
    x,y,w,h=(word[k] for k in ('x','y','width','height'))
    crop=source.crop((max(0,int(x)-2),max(0,int(y)-2),
                      min(source.width,int(x+w)+2),min(source.height,int(y+h)+2)))
    rgb=np.asarray(crop.convert('RGB')); grey=np.asarray(crop.convert('L')).copy()
    grey[((rgb.max(2)-rgb.min(2))>10)&(rgb.max(2)>=70)]=255
    crop=ImageOps.expand(Image.fromarray(grey),12,255)
    variants=[]
    for psm in (modes[0] if modes else (7,8,10)):
        data=pytesseract.image_to_data(crop,lang='eng',config=f'--psm {psm}',
                                     output_type=pytesseract.Output.DICT,timeout=30)
        tokens=[{'text':t,'confidence':float(data['conf'][i])/100}
                for i,t in enumerate(data['text']) if t.strip()]
        variants.append({'psm':psm,'text':' '.join(t['text'] for t in tokens),'tokens':tokens})
    return {'windows_word':word,'alternatives':variants}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--lines',action='store_true')
    args=parser.parse_args();dest=args.directory/('line_alternatives.json' if args.lines else 'word_alternatives.json')
    if dest.exists():raise FileExistsError(dest)
    manifest=json.loads((args.directory/'manifest.json').read_text())
    windows=json.loads((args.directory/'windows_raw.json').read_text(encoding='utf-8-sig'))
    native={r['id']:r for r in windows['images']}
    pytesseract.pytesseract.tesseract_cmd=detect_runtime().executable
    results=[]
    for item in manifest['images']:
        source=Image.open(item['path']).convert('RGB')
        words=[w for line in native[item['id']]['lines'] for w in line['words']]
        if args.lines:
            words=[]
            for line in native[item['id']]['lines']:
                x=min(w['x'] for w in line['words']);y=min(w['y'] for w in line['words'])
                right=max(w['x']+w['width'] for w in line['words'])
                bottom=max(w['y']+w['height'] for w in line['words'])
                words.append({'text':line['text'],'x':x,'y':y,'width':right-x,'height':bottom-y})
        with ThreadPoolExecutor(max_workers=4) as pool:
            readings=list(pool.map(recognise_word,[(source,w,(7,13) if args.lines else (7,8,10)) for w in words]))
        results.append({'id':item['id'],'page':item['page'],'bbox':item['bbox'],
                        'original':item['original'],'words':readings})
        print(item['id'],len(readings),flush=True)
    dest.write_text(json.dumps({'reference_values_used':False,
        'policy':'windows-location-native-tesseract-word-v1','records':results},indent=2),encoding='utf-8')


if __name__=='__main__':main()
