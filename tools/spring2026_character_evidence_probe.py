"""Reproduce the retained native character acquisition without reference values."""
import argparse
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image,ImageOps
import pytesseract

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.services.ocr_runtime import detect_runtime


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    args=parser.parse_args();directory=args.directory;out=directory/'character_alternatives.json'
    if out.exists():raise FileExistsError(out)
    manifest={r['id']:r for r in json.loads((directory/'manifest.json').read_text(encoding='utf-8-sig'))['images']}
    words=json.loads((directory/'word_alternatives.json').read_text(encoding='utf-8-sig'))
    pytesseract.pytesseract.tesseract_cmd=detect_runtime().executable
    records=[]
    for record in words['records']:
        for reading in record['words']:
            word=reading['windows_word']
            if not re.fullmatch(r'[A-Za-z0-9]{1,4}-[A-Za-z0-9]{1,4}',word['text']):continue
            image=Image.open(manifest[record['id']]['path']).convert('L')
            tile=image.crop((word['x']-1,word['y']-1,word['x']+word['width']+1,word['y']+word['height']+1))
            xs=np.flatnonzero((np.asarray(tile)<160).any(0))
            components=np.split(xs,np.flatnonzero(np.diff(xs)>1)+1);characters=[]
            for component in components:
                if not len(component):continue
                left,right=int(component.min()),int(component.max()+1)
                crop=ImageOps.expand(tile.crop((left,0,right,tile.height)),12,255);alternatives=[]
                for psm in (10,8):
                    data=pytesseract.image_to_data(crop,lang='eng',config=f'--psm {psm}',output_type=pytesseract.Output.DICT)
                    tokens=[{'text':text,'confidence':float(data['conf'][i])/100}
                            for i,text in enumerate(data['text']) if text.strip()]
                    alternatives.append({'psm':psm,'tokens':tokens})
                characters.append({'x_range':[left,right],'alternatives':alternatives})
            records.append({'id':record['id'],'word':word,'characters':characters})
    out.write_text(json.dumps({'reference_values_used':False,'records':records},indent=2),encoding='utf-8')
    print(f'Acquired {sum(len(r["characters"]) for r in records)} native glyph observations.')


if __name__=='__main__':main()
