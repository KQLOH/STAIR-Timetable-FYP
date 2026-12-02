"""Source-only evidence bindings for the proposed Spring 2026 research branch."""
from collections import defaultdict
from itertools import groupby
from math import isfinite

from backend.reconstruction.models import digest

BODY_ADAPTER = 'spring2026-stacked-body-token-confidence-v1'
SHARED_ADAPTER = 'spring2026-shared-sparse-ocr-v1'


def refresh_exact_line_support(region, diagnostic):
    """Reacquire weak token confidence only when the raster line text agrees.

    This uses native Tesseract confidence from an alternate segmentation, not a
    confidence bonus or a reference-based spelling correction. Existing token
    positions and text remain unchanged. The full acquisition trace is retained.
    """
    from copy import deepcopy
    if diagnostic['bbox'] != region['bbox'] or diagnostic['original'] != region['raw']:
        raise ValueError('Line OCR diagnostic does not bind the original region')
    result = deepcopy(region)
    groups = {}
    for token in sorted(result['ocr_words'], key=lambda w: (tuple(w['line']), w['tile_x'])):
        groups.setdefault(tuple(token['line']), []).append(token)
    if len(groups) != len(diagnostic['lines']):
        raise ValueError('Line OCR diagnostic has different line ownership')
    changes = []
    for tokens, line in zip(groups.values(), diagnostic['lines']):
        text = ' '.join(t['text'] for t in tokens)
        if text != line['original']:
            raise ValueError('Line OCR diagnostic changes source line order')
        old = [t['confidence'] for t in tokens]
        if any(v is None for v in old) or min(old) >= .5:
            continue
        eligible = []
        for variant in line['alternatives']:
            native = variant['tokens']
            if (variant['psm'] in (7, 13) and variant['text'] == text
                    and [t['text'] for t in native] == [t['text'] for t in tokens]
                    and all(isfinite(t['confidence']) and 0 <= t['confidence'] <= 1 for t in native)
                    and min((t['confidence'] for t in native), default=0) >= .5):
                eligible.append(variant)
        if not eligible:
            continue
        best = max(eligible, key=lambda v: (min(t['confidence'] for t in v['tokens']), -v['psm']))
        for token, observed in zip(tokens, best['tokens']):
            token['confidence'] = observed['confidence']
        changes.append({'text': text, 'old_confidences': old, 'psm': best['psm'],
                        'native_confidences': [t['confidence'] for t in best['tokens']]})
    result['line_support_acquisition'] = {'policy': 'exact-text-native-line-support-v1',
                                           'reference_values_used': False, 'changes': changes}
    return result


def corroborate_line_text(region, diagnostic):
    """Research candidate: use matching PSM7/13 line readings, never a lexicon.

    Same-token-count alignment retains the old spatial anchors explicitly as
    alignment geometry, not as freshly measured character boxes. Native scores
    are taken from one complete reading rather than maximised token by token.
    The two modes share Tesseract and are not independent recognisers.
    """
    result = refresh_exact_line_support(region, diagnostic)
    groups = {}
    for token in sorted(result['ocr_words'], key=lambda w: (tuple(w['line']), w['tile_x'])):
        groups.setdefault(tuple(token['line']), []).append(token)
    changes = []
    for tokens, line in zip(groups.values(), diagnostic['lines']):
        variants = {v['psm']: v for v in line['alternatives'] if v['psm'] in (7, 13)}
        if set(variants) != {7, 13} or variants[7]['text'] != variants[13]['text']:
            continue
        text = variants[7]['text']
        if text == line['original']:
            continue
        eligible = [v for v in variants.values() if len(v['tokens']) == len(tokens)
                    and ' '.join(t['text'] for t in v['tokens']) == text
                    and all(isfinite(t['confidence']) and 0 <= t['confidence'] <= 1 for t in v['tokens'])
                    and min((t['confidence'] for t in v['tokens']), default=0) >= .5]
        if not eligible:
            continue
        best = max(eligible, key=lambda v: (min(t['confidence'] for t in v['tokens']), -v['psm']))
        changes.append({'original':line['original'], 'observed':text, 'psm':best['psm'],
                        'corroborating_modes':[7,13]})
        for token, observed in zip(tokens,best['tokens']):
            token.update(text=observed['text'], confidence=observed['confidence'],
                         geometry_origin='retained-source-token-alignment')
    lines = [' '.join(t['text'] for t in tokens) for tokens in groups.values()]
    result['raw'] = '\n'.join(lines)
    result['venue'] = lines[-1] if region['venue'] else None
    result['course'] = ' '.join(lines[:-1] if result['venue'] else lines)
    result['line_text_acquisition'] = {'policy':'two-segmentation-same-line-v1',
                                      'reference_values_used':False,'changes':changes}
    return result


def corroborate_spatial_words(region, windows, word_readings, context_readings):
    """Join native OCR word evidence by source geometry, with no reference text.

    Missing/split Windows lines never replace an entire original field. A word
    may change only when both engines observed that exact text and Tesseract
    supplies native support at or above the existing 0.5 cutoff.
    """
    from copy import deepcopy
    result = deepcopy(region)
    groups = {}
    for token in sorted(result['ocr_words'],key=lambda w:(tuple(w['line']),w['tile_x'])):
        groups.setdefault(tuple(token['line']),[]).append(token)
    changes=[]
    for tokens in groups.values():
        centre=sum(t['tile_y'] for t in tokens)/len(tokens)
        candidates=[line for line in windows['lines'] if len(line['words'])==len(tokens)
                    and abs(sum(w['y']+w['height']/2 for w in line['words'])/len(tokens)-centre)<18]
        if len(candidates)!=1:
            continue
        line,=candidates
        native_words=sorted(line['words'],key=lambda w:w['x'])
        if any(abs(t['tile_x']-w['x'])>20 for t,w in zip(tokens,native_words)):
            continue
        for index,(token,word) in enumerate(zip(tokens,native_words)):
            if token['text']==word['text'] and token['confidence'] is not None and token['confidence']>=.5:
                continue
            supporting=[]
            for reading in word_readings:
                if reading['windows_word']!=word:
                    continue
                for variant in reading['alternatives']:
                    if len(variant['tokens'])==1:
                        supporting.append((variant['tokens'][0],f"word-psm{variant['psm']}"))
            for reading in context_readings:
                # Retained line centres may differ by a few pixels from the
                # Windows box. Line text is not used as a truth label.
                native_line=reading.get('windows_word')
                if native_line and abs(native_line['y']+native_line['height']/2-centre)>=18:
                    continue
                if not native_line and reading.get('original')!=' '.join(t['text'] for t in tokens):
                    continue
                for variant in reading['alternatives']:
                    if len(variant['tokens'])==len(tokens):
                        supporting.append((variant['tokens'][index],f"context-psm{variant['psm']}"))
            eligible=[(t,source) for t,source in supporting if t['text']==word['text']
                      and isfinite(t['confidence']) and .5<=t['confidence']<=1]
            if not eligible:
                continue
            observed,source=max(eligible,key=lambda item:item[0]['confidence'])
            changes.append({'original':token['text'],'observed':observed['text'],
                            'old_confidence':token['confidence'],'native_confidence':observed['confidence'],
                            'native_source':source,'windows_bbox':{k:word[k] for k in ('x','y','width','height')},
                            'windows_confidence':None})
            token.update(text=observed['text'],confidence=observed['confidence'])
    lines=[' '.join(t['text'] for t in tokens) for tokens in groups.values()]
    result['raw']='\n'.join(lines)
    result['venue']=lines[-1] if region['venue'] else None
    result['course']=' '.join(lines[:-1] if result['venue'] else lines)
    result['spatial_word_acquisition']={'policy':'two-engine-spatial-native-support-v1',
                                       'reference_values_used':False,'changes':changes}
    return result


def apply_native_glyph_support(region, rows):
    """Apply composed native OCR only with source-fitted glyph-shape support."""
    from copy import deepcopy
    result=deepcopy(region);changes=[]
    for row in rows:
        word=row['word'];glyphs=row['glyphs']
        if (not row['supported'] or len(glyphs)!=len(word['text'])
                or ''.join(g['native']['text'] for g in glyphs)!=row['composed']
                or any(len(g['native']['text'])!=1 or not isfinite(g['native']['confidence'])
                       or not .5<=g['native']['confidence']<=1 for g in glyphs)
                or any(g['changed'] and not g['shape_supported'] for g in glyphs)):
            continue
        tokens=[t for t in result['ocr_words'] if t['text']==word['text']
                and abs(t['tile_x']-word['x'])<=20
                and abs(t['tile_y']-(word['y']+word['height']/2))<18]
        if len(tokens)!=1 or row['composed']==word['text']:
            continue
        token,=tokens
        native=min(g['native']['confidence'] for g in glyphs)
        changes.append({'original':token['text'],'observed':row['composed'],
                        'native_confidence':native,'shape_diagnostic':row})
        token.update(text=row['composed'],confidence=native)
    groups={}
    for token in sorted(result['ocr_words'],key=lambda w:(tuple(w['line']),w['tile_x'])):
        groups.setdefault(tuple(token['line']),[]).append(token)
    lines=[' '.join(t['text'] for t in tokens) for tokens in groups.values()]
    result['raw']='\n'.join(lines)
    result['venue']=lines[-1] if region['venue'] else None
    result['course']=' '.join(lines[:-1] if result['venue'] else lines)
    result['glyph_acquisition']={'policy':'native-character-ocr-source-control-shape-v1',
                                 'reference_values_used':False,'changes':changes}
    return result


def bind_body_tokens(region, source_sha256):
    """Return distinct course and venue support, preserving missing confidence."""
    ordered = sorted(region['ocr_words'], key=lambda token: (tuple(token['line']), token['tile_x']))
    lines = [list(tokens) for _, tokens in groupby(ordered, key=lambda token: tuple(token['line']))]
    text = [' '.join(token['text'] for token in line) for line in lines]
    if not text or '\n'.join(text) != region['raw']:
        raise ValueError('Stacked OCR tokens cannot reproduce the original crop text')
    venue = region['venue']
    course = text[:-1] if venue else text
    if ' '.join(course) != region['course'] or (venue and text[-1] != venue):
        raise ValueError('Stacked field text disagrees with its source line ownership')

    token_lines = []
    offset = 0
    for line, raw_line in zip(lines, text):
        identifiers = []
        for token in line:
            observed = token['confidence']
            if observed is not None and (not isfinite(observed) or not 0 <= observed <= 1):
                raise ValueError('Observed OCR confidence outside [0,1]')
            token_id = digest([BODY_ADAPTER, source_sha256, region['bbox'], offset, token])
            identifiers.append({'id': token_id, 'confidence': observed})
            offset += 1
        token_lines.append(identifiers)

    def support(part):
        tokens = [token for line in part for token in line]
        if not tokens:
            raise ValueError('A populated OCR field has no contributing tokens')
        values = [token['confidence'] for token in tokens]
        return {'token_ids': tuple(token['id'] for token in tokens),
                'confidence': min(values) if all(value is not None for value in values) else None}

    return {'course_name': support(token_lines[:-1] if venue else token_lines),
            **({'location': support(token_lines[-1:])} if venue else {})}


def shared_page_input(packet, measured, *, page_id, split, image_path):
    """Bind a sparse OCR token frame for all R001 methods, with no stacked reads."""
    from pathlib import Path
    from hashlib import sha256

    if measured['page'] != 1 or not measured['words']:
        raise ValueError('Expected one nonempty frozen OCR raster page')
    source_hash = packet.source.content_sha256
    image = Path(image_path)
    if sha256(image.read_bytes()).hexdigest() != source_hash:
        raise ValueError('Raster does not match canonical OCR packet')
    tokens = []
    seen = set()
    for word in measured['words']:
        identifier = word['evidence_id']
        if identifier in seen:
            raise ValueError('Duplicate OCR token identifier')
        seen.add(identifier)
        tokens.append({'token_id': identifier, 'text': word['text'],
                       'bbox': [word['bbox'][k] for k in ('x0', 'y0', 'x1', 'y1')],
                       'page_num': 1, 'confidence': word['confidence'], 'reading_order': word['reading_order']})
    source_regions = defaultdict(list)
    for word in sorted(measured['words'], key=lambda row: row['reading_order']):
        source_regions[word['parent_line_id']].append(word['text'])
    if ({span.evidence_id for span in packet.evidence} != set(source_regions)
            or any(' '.join(span.raw_text.split()) != ' '.join(' '.join(source_regions[span.evidence_id]).split())
                   for span in packet.evidence)):
        raise ValueError('Canonical OCR lines do not bind the same frozen word frame')
    dto = {'source_id': packet.source.source_document_id, 'page_id': page_id, 'split': split,
           'width': measured['width'], 'height': measured['height'], 'tokens': tokens,
           'raw_text': '\n'.join(span.raw_text for span in packet.evidence), 'image_path': str(image)}
    return {'version': SHARED_ADAPTER, 'packet': packet, 'baseline_input': dto,
            'evidence_digest': digest([SHARED_ADAPTER, source_hash, measured, packet.model_dump(mode='json')])}


def replay_shared_page(frame, settings, baseline_b1, baseline_b2, context=None):
    """Run all methods on frozen sparse evidence. No OCR acquisition here."""
    from copy import deepcopy
    from backend.layout.clock_axis import resolve_axis
    from backend.reconstruction.models import Context
    from backend.reconstruction.service import reconstruct

    return {'evidence_digest': frame['evidence_digest'],
            'B1': baseline_b1(deepcopy(frame['baseline_input'])),
            'B2': baseline_b2(deepcopy(frame['baseline_input']), clock_axis_resolver=resolve_axis),
            'P1': reconstruct(frame['packet'], 'constrained', context or Context(), settings)}
