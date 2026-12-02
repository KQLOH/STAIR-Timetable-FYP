"""Development-only shared sparse-page OCR for measured timetable grids.

Single Tesseract PSM 11 acquisition; every method receives these same words.
No PDF text layer, reference labels, crop retries, inferred fields or provider.
Original application upload OCR retains its existing PSM 6 configuration.
"""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from backend.services.ocr_runtime import detect_runtime,confidence,OCRRuntimeError,_LOCK
from backend.services.file_extractor import _region
from backend.models.extraction import BoundingBox,EvidencePage,DocumentEvidence
from backend.layout.ruled_capture import capture,check_image
from backend.layout.ruled_models import RuledEvidence

CONFIG={'version':'shared-grid-sparse-ocr-development-v1','language':'eng',
        'tesseract_config':'--psm 11','attempts':1,'native_pdf_text':False,
        'reference_labels':False,'all_conditions_use_identical_words':True}


def recognize_sparse(image):
    import pytesseract
    runtime=detect_runtime()
    with _LOCK:
        old=pytesseract.pytesseract.tesseract_cmd
        try:
            pytesseract.pytesseract.tesseract_cmd=runtime.executable
            data=pytesseract.image_to_data(image,lang='eng',config=CONFIG['tesseract_config'],
                output_type=pytesseract.Output.DICT,timeout=30)
        except Exception as e:raise OCRRuntimeError('SHARED_SPARSE_OCR_FAILED','Shared sparse OCR failed; no retry or substitute.') from e
        finally:pytesseract.pytesseract.tesseract_cmd=old
    runtime_record={**asdict(runtime),'config':CONFIG['tesseract_config'],'acquisition_version':CONFIG['version']}
    return data,runtime_record


def acquire(image_path):
    from PIL import Image
    path=Path(image_path);content=path.read_bytes();checksum=sha256(content).hexdigest()
    source_id='src-'+checksum[:24]
    with Image.open(path) as original:
        check_image(original,[]);image=original.convert('RGB')
    data,runtime=recognize_sparse(image)
    keys=['text','left','top','width','height','block_num','par_num','line_num']
    if not isinstance(data,dict) or not all(isinstance(data.get(k),(list,tuple)) for k in keys):
        raise ValueError('SHARED_OCR_COLUMNS_MISSING')
    count=len(data['text'])
    if any(len(data[k])!=count for k in keys):raise ValueError('SHARED_OCR_COLUMN_LENGTH_MISMATCH')
    if 'conf' in data and len(data['conf'])!=count:raise ValueError('SHARED_OCR_CONFIDENCE_LENGTH_MISMATCH')
    lines={}
    for i,t in enumerate(data['text']):
        if not str(t).strip():continue
        x,y,w,h=[float(data[k][i]) for k in ['left','top','width','height']]
        if not 0<=x<x+w<=image.width or not 0<=y<y+h<=image.height:
            raise ValueError('SHARED_OCR_WORD_BOX_INVALID')
        key=tuple(data[k][i] for k in ['block_num','par_num','line_num'])
        lines.setdefault(key,[]).append(i)
    regions=[]
    for line,(key,indices) in enumerate(sorted(lines.items()),1):
        boxes=[tuple(float(data[k][i]) for k in ['left','top','width','height']) for i in indices]
        scores=[confidence(data.get('conf',[None]*count)[i]) for i in indices]
        regions.append(_region(source_id,1,line,' '.join(str(data['text'][i]).strip() for i in indices),
            CONFIG['version'],sum(scores)/len(scores) if all(v is not None for v in scores) else None,
            BoundingBox(x0=min(b[0] for b in boxes),y0=min(b[1] for b in boxes),
                x1=max(b[0]+b[2] for b in boxes),y1=max(b[1]+b[3] for b in boxes)),group=f'page-1-line-{line}'))
    if not regions:raise ValueError('SHARED_OCR_NO_USABLE_TEXT')
    sidecar=capture(source_id,image,1,CONFIG['version'],data,runtime,regions,
        {'operation':'RGB conversion only after recorded PDF rasterization','scale_x':1.0,'scale_y':1.0,'rotation_applied_degrees':0})
    raw=DocumentEvidence(source_id=source_id,route_type='upload_image',original_label=path.name,
        media_type='image/png',checksum=checksum,parser_version=CONFIG['version'],pages=[EvidencePage(
            page=1,width=image.width,height=image.height,text='\n'.join(r.text for r in regions),regions=regions,runtime=runtime)])
    return raw,RuledEvidence(source_document_id=source_id,content_sha256=checksum,pages=(sidecar,)),data
