"""Development-only raster line OCR diagnostic; never reads reference field values.

Line positions come from retained OCR geometry. All alternative readings and their
native confidences are retained; this tool does not replace evidence or select a
reading using evaluation labels.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps
import pytesseract

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.services.ocr_runtime import detect_runtime


def line_readings(image, region):
    x0, y0, x1, y1 = region['bbox']
    # Match the retained body OCR coordinate transform, without enlarging it.
    tile = image.crop((round((x0-4.5)*2), round((y0-4.5)*2),
                       round((x1+4.5)*2), round((y1+4.5)*2)))
    rgb = np.asarray(tile.convert('RGB'))
    grey = np.asarray(tile.convert('L')).copy()
    grey[((rgb.max(2)-rgb.min(2)) > 10) & (rgb.max(2) >= 70)] = 255
    # Remove continuous grid rules only. Fixed side trimming can cut letters
    # whose ink reaches a cell boundary.
    grey[:, (grey < 160).mean(axis=0) > .85] = 255
    lines = {}
    for word in region['ocr_words']:
        lines.setdefault(tuple(word['line']), []).append(word)
    output = []
    for words in lines.values():
        centre = float(np.median([w['tile_y'] for w in words]))
        lo, hi = max(0, round(centre-23)), min(tile.height, round(centre+23))
        strip = grey[lo:hi].copy()
        # Exclude border rules, then trim blank margins from the actual ink.
        ink = strip < 160
        yy, xx = np.nonzero(ink)
        if not len(xx):
            continue
        crop = ImageOps.expand(Image.fromarray(strip).crop(
            (int(xx.min()), int(yy.min()), int(xx.max()+1), int(yy.max()+1))), 12, 255)
        variants = []
        for psm in (7, 13):
            data = pytesseract.image_to_data(crop, lang='eng', config=f'--psm {psm}',
                                             output_type=pytesseract.Output.DICT, timeout=30)
            tokens = [{'text': text, 'confidence': float(data['conf'][i])/100}
                      for i, text in enumerate(data['text']) if text.strip()]
            variants.append({'psm': psm, 'tokens': tokens,
                             'text': ' '.join(t['text'] for t in tokens)})
        output.append({'original': ' '.join(w['text'] for w in words), 'alternatives': variants})
    return {'bbox': region['bbox'], 'original': region['raw'], 'lines': output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', nargs='+', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    pytesseract.pytesseract.tesseract_cmd = detect_runtime().executable
    h = ROOT/'outputs/Chapter56_Experiment_Handover'
    results = []
    for page in args.pages:
        readings = json.loads((h/f'field_binding_final/page_{page:03d}.json').read_text())['readings']
        image = Image.open(h/f'inputs/page_{page:03d}_400dpi.png').convert('RGB')
        with ThreadPoolExecutor(max_workers=4) as pool:
            regions = list(pool.map(lambda r: line_readings(image, r), readings['regions']))
        results.append({'page': page, 'regions': regions})
        print(f'page={page} regions={len(regions)}', flush=True)
    args.out.write_text(json.dumps({'policy': 'raster-line-psm7-and-13-diagnostic-v1',
                                    'reference_values_used': False, 'pages': results}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
