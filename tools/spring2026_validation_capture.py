"""Run frozen raster/OCR primitives on one authorised validation page.

The worker receives page/cohort registration only, never Gold field values or
excluded-region labels. Reference association and scoring occur afterwards.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import hashlib

ROOT=Path(__file__).resolve().parents[1]
SNAPSHOT=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/selected_production_snapshot'
sys.path.insert(0,str(SNAPSHOT));sys.path.insert(1,str(ROOT))
from backend.research.shared_grid_ocr import acquire
from backend.services.extraction_adapter import adapt_extraction
from backend.research.stacked_grid_ocr import read_groups
from backend.research.spring2026_evidence import corroborate_line_text,corroborate_spatial_words,apply_native_glyph_support
from backend.services.ocr_runtime import detect_runtime
from tools.spring2026_line_evidence_probe import line_readings
from tools.spring2026_word_evidence_probe import recognise_word
from PIL import Image
import pypdfium2 as pdfium
import pytesseract


def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path,data):
    if path.exists():raise FileExistsError(path)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--pages',type=int,nargs='+',required=True)
    args=parser.parse_args();plan=read(args.plan)
    allowed={r['page']:r for r in plan['pages']}
    if plan['partition'] not in {'validation','test'} or set(args.pages)-allowed.keys():raise ValueError('Unreleased source page')
    if plan['partition']=='test':
        release=plan['release_evidence'];path=ROOT/release['path']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=release['sha256']:raise ValueError('R000 release changed')
        gate=read(path)
        if (gate['status']!='READY_FOR_DECLARED_BRANCHES' or not any(r['branch']=='R001' and r['status']=='READY_FOR_BRANCH' for r in gate['branches'])
                or set(allowed)!=set(gate['source_test_pages'])):raise ValueError('No applicable R000 release')
    if plan['corpus_gate_status']!='READY':raise ValueError('Source Gold gate is not ready')
    pytesseract.pytesseract.tesseract_cmd=detect_runtime().executable
    run_root=ROOT/plan['output_directory']
    for number in args.pages:
        destination=run_root/f'page_{number:03d}';destination.mkdir(exist_ok=True)
        if (destination/'capture_complete.json').exists():
            print(f'validation page {number}: complete cache retained',flush=True);continue
        image_path=destination/'source_200dpi.png';body_path=destination/'source_400dpi.png'
        if not image_path.exists() or not body_path.exists():
            with pdfium.PdfDocument(ROOT/plan['source_pdf']) as doc:
                source_page=doc[number-1]
                for dpi,path in ((200,image_path),(400,body_path)):
                    if not path.exists():source_page.render(scale=dpi/72).to_pil().convert('RGB').save(path)
        if not (destination/'raw_capture.json').exists():
            raw,sidecar,_=acquire(image_path);packet=adapt_extraction(raw)
            packet=packet.model_copy(update={'source':packet.source.model_copy(update={
                'source_family_id':'comsats-lahore-spring2026','timetable_id':allowed[number]['cohort']})})
            save(destination/'raw_capture.json',{'packet':packet.model_dump(mode='json'),'sidecar':sidecar.model_dump(mode='json')})
        else:
            from backend.layout.ruled_models import RuledEvidence
            sidecar=RuledEvidence.model_validate(read(destination/'raw_capture.json')['sidecar'])
        image=Image.open(image_path).convert('RGB');body=Image.open(body_path).convert('RGB')
        if not (destination/'body_readings.json').exists():
            readings=read_groups(image,sidecar.pages[0],body_image=body)
            save(destination/'body_readings.json',readings)
        else:readings=read(destination/'body_readings.json')
        if readings['status']!='COMPLETED':
            save(destination/'capture_complete.json',{'status':readings['status'],'regions':0,'partition':plan['partition']})
            print(f'validation page {number}: {readings["status"]}',flush=True);continue
        if not (destination/'line_evidence.json').exists():
            with ThreadPoolExecutor(max_workers=4) as pool:
                lines=list(pool.map(lambda r:line_readings(body,r),readings['regions']))
            save(destination/'line_evidence.json',lines)
        else:lines=read(destination/'line_evidence.json')
        corrected=[corroborate_line_text(r,d) for r,d in zip(readings['regions'],lines,strict=True)]
        if not (destination/'manifest.json').exists():
            entries=[]
            for index,region in enumerate(readings['regions']):
                path=destination/f'R{index:03d}.png';box=region['bbox']
                body.crop([round(v*2+(-9 if j<2 else 9)) for j,v in enumerate(box)]).save(path)
                entries.append({'id':f'R{index:03d}','path':str(path.resolve()),'page':number,
                                'bbox':box,'original':region['raw']})
            save(destination/'manifest.json',{'reference_values_used':False,'images':entries})
        manifest=read(destination/'manifest.json')
        if not (destination/'windows_raw.json').exists():
            script=SNAPSHOT/'tools/spring2026_windows_ocr.ps1'
            def quote(path):return "'"+str(path.resolve()).replace("'","''")+"'"
            command=f'& ([scriptblock]::Create([System.IO.File]::ReadAllText({quote(script)}))) -Manifest {quote(destination/"manifest.json")} -Out {quote(destination/"windows_raw.json")}'
            subprocess.run(['powershell.exe','-NoProfile','-Command',command],check=True,capture_output=True,text=True)
        windows={r['id']:r for r in read(destination/'windows_raw.json')['images']}
        word_rows=[];context_rows=[]
        if not (destination/'word_alternatives.json').exists() or not (destination/'line_alternatives.json').exists():
            for entry in manifest['images']:
                source=Image.open(entry['path']).convert('RGB');recognized=windows[entry['id']]
                words=[w for line in recognized['lines'] for w in line['words']]
                with ThreadPoolExecutor(max_workers=4) as pool:
                    observed=list(pool.map(recognise_word,[(source,w,(7,8,10)) for w in words]))
                native_lines=[]
                for line in recognized['lines']:
                    x=min(w['x'] for w in line['words']);y=min(w['y'] for w in line['words'])
                    right=max(w['x']+w['width'] for w in line['words']);bottom=max(w['y']+w['height'] for w in line['words'])
                    native_lines.append({'text':line['text'],'x':x,'y':y,'width':right-x,'height':bottom-y})
                with ThreadPoolExecutor(max_workers=4) as pool:
                    contexts=list(pool.map(recognise_word,[(source,w,(7,13)) for w in native_lines]))
                common={k:entry[k] for k in ('id','page','bbox','original')}
                word_rows.append({**common,'words':observed});context_rows.append({**common,'words':contexts})
            if not (destination/'word_alternatives.json').exists():save(destination/'word_alternatives.json',{'records':word_rows,'reference_values_used':False})
            if not (destination/'line_alternatives.json').exists():save(destination/'line_alternatives.json',{'records':context_rows,'reference_values_used':False})
        words={r['id']:r['words'] for r in read(destination/'word_alternatives.json')['records']}
        contexts={r['id']:r['words'] for r in read(destination/'line_alternatives.json')['records']}
        for index,entry in enumerate(manifest['images']):
            corrected[index]=corroborate_spatial_words(corrected[index],windows[entry['id']],words[entry['id']],
                                                     [*contexts[entry['id']],*lines[index]['lines']])
        if not (destination/'character_alternatives.json').exists():
            subprocess.run([sys.executable,str(ROOT/'tools/spring2026_character_evidence_probe.py'),
                            '--directory',str(destination)],check=True,capture_output=True,text=True)
        if not (destination/'glyph_corroboration.json').exists():
            result=subprocess.run([sys.executable,str(SNAPSHOT/'tools/spring2026_glyph_evidence.py'),
                '--directory',str(destination)],capture_output=True,text=True)
            if result.returncode:
                save(destination/'glyph_corroboration.json',{'rows':[],'status':'NO_VERIFIED_GLYPH_CONTROL_SUPPORT','stderr':result.stderr})
        glyphs=read(destination/'glyph_corroboration.json')['rows']
        for index,entry in enumerate(manifest['images']):
            corrected[index]=apply_native_glyph_support(corrected[index],[g for g in glyphs if g['id']==entry['id']])
        readings['regions']=corrected
        save(destination/'fused_readings.json',readings)
        save(destination/'capture_complete.json',{'status':'COMPLETED','regions':len(corrected),'partition':plan['partition'],
            'native_pdf_text_used':False,'reference_fields_used':False,
            'fused_readings_sha256':hashlib.sha256((destination/'fused_readings.json').read_bytes()).hexdigest()})
        print(f'validation page {number}: {len(corrected)} raster-derived regions captured',flush=True)


if __name__=='__main__':main()
