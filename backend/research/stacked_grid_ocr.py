"""Buffered OCR of a seven-day ruled grid with vertically stacked clock endpoints.

Development research only. Inference accepts raster and OCR evidence, never PDF
text or annotation. Existing S2a and registered methods retain their settings.
"""
from collections import defaultdict
import re

import numpy as np
from PIL import Image

from backend.layout.clock_axis import resolve_axis
from backend.layout.ruled import domain_group
from backend.models.evidence import BoundingBox, EvidenceSpan
from backend.models.event import FieldState
from backend.reconstruction.candidates import _node, build_graph
from backend.reconstruction.decoder import decode
from backend.reconstruction.models import EventGroup, development_settings, digest
from backend.services.ocr_runtime import detect_runtime, _LOCK
from backend.research.spring2026_evidence import BODY_ADAPTER, bind_body_tokens

PROFILE = 'stacked-clock-development-v4.1'
BODY_POLICY = {'version': 'chroma-v4', 'chroma_spread': 10,
               'preserve_dark_below': 70, 'raster_margin': 4.5,
               'ocr_scale': 1.5, 'psm': 6, 'reference_text_used': False}
DAY_ALIAS = ('mo', 'tu', 'we', 'th', 'fr', 'sa', 'su')
CLOCK = re.compile(r'(?<!\d)([0-2]?\d)\s*[:.;]\s*([0-5]\d)(?!\d)')
COMMON_ROOM = re.compile(r'^(?:[A-Z]{1,4}\s*[-–]\s*\d{1,3}[A-Z]?|[A-Z]-?\d{1,3})$', re.I)

def adaptive_source_tile(tile):
    """Fixed Sauvola25/k.2 on the supplied raster only; no source enrichment."""
    values=np.asarray(tile.convert('L'),dtype=np.float64);window=25;r=window//2
    padded=np.pad(values,((r,r),(r,r)),mode='reflect')
    def average(a):
        integral=np.pad(a,((1,0),(1,0))).cumsum(0).cumsum(1)
        return (integral[window:,window:]-integral[:-window,window:]-integral[window:,:-window]+integral[:-window,:-window])/(window*window)
    mean=average(padded);std=np.sqrt(np.maximum(0,average(padded*padded)-mean*mean))
    threshold=mean*(1+.2*(std/128-1))
    return Image.fromarray(np.where(values>threshold,255,0).astype('uint8'))


def crop_reader(image, crops, *, digits=False, character_only=False, body_policy=None):
    """Keep each word attached to the source crop and relative baseline."""
    import pytesseract

    if not crops:
        return {}
    policy = body_policy or BODY_POLICY
    if len(crops) > 72 or len({key for key, _ in crops}) != len(crops):
        raise ValueError('STACKED_CROP_CAP_OR_DUPLICATE')
    scale = 2 if digits else policy['ocr_scale'] if character_only else 1.5
    scale *= policy.get('scale_boost',1)
    gap = 28
    tiles = []
    for key, box in crops:
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
            raise ValueError('STACKED_CROP_OUTSIDE_SOURCE')
        tile = image.crop(box)
        if character_only:
            rgb = np.asarray(tile.convert('RGB'))
            spread = rgb.max(2) - rgb.min(2)
            grey = np.asarray(tile.convert('L')).copy()
            # Decorative corner markers are saturated. Retain neutral type.
            grey[(spread > policy['chroma_spread']) &
                 (rgb.max(2) >= policy['preserve_dark_below'])] = 255
            tile = Image.fromarray(grey)
        else:
            tile = tile.convert('L')
        if policy.get('adaptive_binarization')=='sauvola25-k02':
            tile=adaptive_source_tile(tile)
        tile = tile.resize((max(1, round(tile.width*scale)), max(1, round(tile.height*scale))))
        tiles.append((key, box, tile))
    width = max(tile.width for _, _, tile in tiles) + 30
    canvas = Image.new('L', (width, sum(tile.height + gap for _, _, tile in tiles) + gap), 255)
    mapping = []
    y = gap
    for key, box, tile in tiles:
        canvas.paste(tile, (15, y))
        mapping.append((key, y, y + tile.height, box))
        y += tile.height + gap
    if canvas.width * canvas.height > 40_000_000:
        raise ValueError('STACKED_OCR_CANVAS_CAP')
    config = '--psm 6' + (' -c tessedit_char_whitelist=0123456789:.;' if digits else '')
    executable = detect_runtime().executable
    with _LOCK:
        original = pytesseract.pytesseract.tesseract_cmd
        try:
            pytesseract.pytesseract.tesseract_cmd = executable
            data = pytesseract.image_to_data(canvas, lang='eng', config=config,
                                             output_type=pytesseract.Output.DICT, timeout=30)
        finally:
            pytesseract.pytesseract.tesseract_cmd = original
    results = {key: [] for key, _ in crops}
    for index, word in enumerate(data['text']):
        if not word.strip():
            continue
        top = data['top'][index]
        centre = top + data['height'][index] / 2
        owner = next((entry for entry in mapping if entry[1] <= centre < entry[2]), None)
        if owner and top >= owner[1] and top + data['height'][index] <= owner[2]:
            key, start, _, box = owner
            from backend.services.ocr_runtime import confidence
            results[key].append({'text': word, 'tile_y': (centre-start)/scale,
                                 'tile_x': (data['left'][index]-15)/scale,
                                 'confidence': confidence(data.get('conf', [None]*len(data['text']))[index]),
                                 'line': (data['block_num'][index], data['par_num'][index], data['line_num'][index])})
    return results


def coordinate_bands(image, page, *, robust=False):
    grid = page.grid
    xs, ys = grid.get('xs', []), grid.get('ys', [])
    if robust and (grid.get('status') != 'MEASURED' or len(ys) != 9 or len(xs) != 26):
        from backend.layout.ruled_capture import visible_grid
        for threshold in (185, 210, 230):
            observed = visible_grid(image, page.words, pixel_threshold=threshold)
            if observed.get('status')=='MEASURED' and len(observed['ys'])==9 and len(observed['xs'])==26:
                grid=observed;xs,ys=grid['xs'],grid['ys'];break
    if grid.get('status') != 'MEASURED' or len(ys) != 9:
        raise ValueError(f'STACKED_UNSUPPORTED_GRID:{len(xs)}:{len(ys)}')
    method = 'FAINT_RULE_PIXEL_MEASUREMENT' if grid is not page.grid else 'MEASURED_GRID'
    if len(xs) != 26:
        # Empty body slots can obscure the global separator detector. A
        # replacement must be directly visible through the header itself.
        pixels = np.asarray(image.convert('L'))
        ink = (pixels[ys[0]+4:ys[1]-4] < 150).mean(axis=0)
        dark_columns = np.flatnonzero(ink >= .82)
        runs = np.split(dark_columns, np.flatnonzero(np.diff(dark_columns) > 1) + 1)
        proposed = [round(float(np.mean(run))) for run in runs if 1 <= len(run) <= 6]
        if len(proposed) != 26 or any(min(abs(p-x) for p in proposed) > 3 for x in xs):
            raise ValueError(f'STACKED_UNSUPPORTED_GRID:{len(xs)}:{len(ys)}')
        xs = proposed
        method = 'DIRECT_HEADER_RULE_MEASUREMENT'
    if max(np.diff(xs[1:])) - min(np.diff(xs[1:])) > 8:
        raise ValueError('STACKED_INCONSISTENT_SLOT_GEOMETRY')
    return xs, ys, method


def clock_axis(image, xs, ys, *, body_policy=None):
    top, bottom = ys[:2]
    # Glyphs are printed below the slot number. Independent adjacent labels
    # may corroborate each joining endpoint, but never assume a period length.
    cut = top + round((bottom-top)*.47)
    crops = [(i, (xs[i]+4, cut, xs[i+1]-4, bottom-4)) for i in range(1, 25)]
    readings = crop_reader(image, crops, digits=True,body_policy=body_policy)
    values = [set() for _ in range(25)]
    observations = []
    for j, box in crops:
        words = readings[j]
        split = (box[3]-box[1])*.53
        native = []
        for offset in (0, 1):
            flecks = [w['text'] for w in words if (w['tile_y'] >= split) == bool(offset)]
            raw = ' '.join(flecks)
            match = CLOCK.fullmatch(raw.strip())
            value = f'{int(match[1])}:{match[2]}' if match else None
            if value:
                values[j-1+offset].add(value)
            native.append({'raw': raw, 'value': value})
        observations.append({'columns': [j, j+1], 'bbox': box, 'readings': native})
    if not all(len(v) == 1 for v in values):
        return {'status': 'AXIS_ENDPOINT_AMBIGUITY', 'endpoints': [sorted(v) for v in values],
                'observations': observations}
    labels = [next(iter(value)) for value in values]
    result = resolve_axis(list(zip(labels, labels[1:])), same_day_axis_confirmed=True)
    return {**result, 'observations': observations}


def identify_days(image, xs, ys, *, body_policy=None):
    left, right = xs[:2]
    crops = [(i, (left+4, ys[i]+5, right-5, ys[i+1]-5)) for i in range(1, 8)]
    words = crop_reader(image, crops,body_policy=body_policy)
    result = {}
    for index, box in crops:
        raw = ' '.join(word['text'] for word in words[index])
        for day in DAY_ALIAS:
            if re.fullmatch(day + r'[.\W]*', raw.strip().lower()):
                result[index] = {'weekday': DAY_ALIAS.index(day)+1, 'raw': raw, 'bbox': box}
                break
    if any(index != record['weekday'] for index, record in result.items()):
        return {}
    return result


def occupied_regions(image, xs, ys, days, *, robust=False):
    dark = np.asarray(image.convert('L')) < (210 if robust else 130)
    scale = max(.5,min(1.,image.width/2200)) if robust else 1.
    inset = max(2,round(5*scale))
    crops = []
    for row in sorted(days):
        y0, y1 = ys[row:row+2]
        lo, hi = y0+inset, y1-inset
        separators = [1]
        for i in range(2, len(xs)-1):
            x = xs[i]
            if dark[lo:hi, x-2:x+3].any(1).mean() >= .84:
                separators.append(i)
        separators.append(len(xs)-1)
        for left, right in zip(separators, separators[1:]):
            box = (xs[left]+inset, y0+inset, xs[right]-inset, y1-inset)
            a,b,c,d = box
            ink = dark[b:d,a:c]
            if not ink.size or ink.sum() < 38*scale*scale:
                continue
            crops.append(((row,left,right), box))
    if len(crops) > 72:
        raise ValueError('STACKED_OCCUPIED_CELL_CAP')
    return crops


def read_groups(image, page, *, body_image=None, body_policy=None, robust=False, defer_clock=False):
    xs, ys, geometry_method = coordinate_bands(image, page, robust=robust)
    if robust:
        # Source-measured slot width determines sampling, not an answer label.
        boost=max(1.,min(3.,60/float(np.median(np.diff(xs[1:])))))
        body_policy={**(body_policy or BODY_POLICY),'scale_boost':boost}
    axis = clock_axis(image, xs, ys,body_policy=body_policy)
    days = identify_days(image, xs, ys,body_policy=body_policy)
    if robust and body_image is not None and (axis['status']!='RESOLVED_UNIQUE' or len(days)<7):
        sx,sy=body_image.width/image.width,body_image.height/image.height
        if not 1.95<=sx<=2.05 or not 1.95<=sy<=2.05:raise ValueError('STACKED_BODY_SCALE_MISMATCH')
        bx,by=[round(x*sx) for x in xs],[round(y*sy) for y in ys]
        native_policy={**(body_policy or BODY_POLICY),'scale_boost':1}
        if axis['status']!='RESOLVED_UNIQUE':
            alternative=clock_axis(body_image,bx,by,body_policy=native_policy)
            if alternative['status']=='RESOLVED_UNIQUE':
                alternative['previous_lower_resolution_observations']=axis['observations']
                alternative['header_acquisition']='EXISTING_NATIVE_HIGHER_RESOLUTION_RASTER'
                for item in alternative['observations']:
                    item['bbox']=[v/(sx if j%2==0 else sy) for j,v in enumerate(item['bbox'])]
                axis=alternative
        if len(days)<7:
            observed=identify_days(body_image,bx,by,body_policy=native_policy)
            for key,value in observed.items():
                value['bbox']=[v/(sx if j%2==0 else sy) for j,v in enumerate(value['bbox'])]
            if len(observed)>len(days):days=observed
    if not axis.get('observations') or len(days) < 4 or (axis['status'] != 'RESOLVED_UNIQUE' and not defer_clock):
        return {'axis': axis, 'day_crops': days, 'regions': [], 'status': 'BLOCKED_AXIS_OR_WEEKDAY',
                'geometry_method': geometry_method}
    crops = occupied_regions(image, xs, ys, days, robust=robust)
    if body_image is None:
        words = crop_reader(image, crops,body_policy=body_policy)
    else:
        sx, sy = body_image.width/image.width, body_image.height/image.height
        if not 1.95 <= sx <= 2.05 or not 1.95 <= sy <= 2.05:
            raise ValueError('STACKED_BODY_SCALE_UNSUPPORTED')
        policy = body_policy or BODY_POLICY
        margin = policy['raster_margin']
        body_crops = [(key, (round((x0-margin)*sx), round((y0-margin)*sy), round((x1+margin)*sx), round((y1+margin)*sy)))
                      for key,(x0,y0,x1,y1) in crops]
        words = crop_reader(body_image, body_crops, character_only=True, body_policy=policy)
    regions = []
    for key, box in crops:
        column_row, left, right = key
        raw_lines = defaultdict(list)
        for word in sorted(words[key], key=lambda w: (w['line'], w.get('tile_x', 0))):
            raw_lines[word['line']].append(word['text'])
        lines = [' '.join(line) for line in raw_lines.values() if line]
        meaningful = [line for line in lines if re.search(r'[A-Za-z]{2}', line)]
        if not meaningful:
            continue
        venue = lines[-1] if len(lines) >= 2 and COMMON_ROOM.fullmatch(lines[-1]) else None
        course = ' '.join(lines[:-1] if venue else lines)
        intervals = axis.get('intervals')
        regions.append({'day': column_row, 'start': intervals[left-1][0] if intervals else None,
                        'end': intervals[right-2][1] if intervals else None, 'course': course,
                        'venue': venue, 'raw': '\n'.join(lines), 'bbox': box, 'slots': [left, right-1],
                        'ocr_words': words[key], 'field_status': 'OCR_READING_NOT_HUMAN_VERIFIED'})
    return {'axis': axis, 'day_crops': days, 'regions': regions, 'status': 'COMPLETED',
            'geometry_method': geometry_method,
            'body_preprocessing': (body_policy or BODY_POLICY) if body_image is not None or body_policy is not None else 'original-raster-greyscale'}


def evidence_for(packet, kind, box, raw):
    key = digest([packet.source.content_sha256, kind, list(box), raw])
    return EvidenceSpan(evidence_id='stacked-'+key, source_document_id=packet.source.source_document_id,
                        route='ocr', page=1, raw_text=raw, bbox=BoundingBox(x0=box[0], y0=box[1], x1=box[2],
                        y1=box[3], coordinate_space='PIXELS'), transformations=(PROFILE,))


def stacked_graph(packet, readings, settings, *, body_confidence=False, source_field_segmentation=False,
                  defer_clock=False, explicit_24=False):
    """Bind a completed stacked reading to its common P1/B3 candidate graph."""
    if readings['status'] != 'COMPLETED':
        raise ValueError('Stacked reading never completed')
    graph = build_graph(packet, settings)
    header_spans = {}
    for slot in readings['axis']['observations']:
        raw_text = ' / '.join(reading['raw'] or '[unreadable]' for reading in slot['readings'])
        header_spans[slot['columns'][0]] = evidence_for(packet, 'clock', slot['bbox'], raw_text)
    boundary_domains = None
    if defer_clock:
        from backend.research.deferred_axis import boundary_readings
        observations = readings['axis']['observations']
        if len(header_spans) != len(observations) or not header_spans:
            raise ValueError('CLOCK_BOUNDARY_GEOMETRY_INVALID')
        boundary_domains = boundary_readings(observations, explicit_24=explicit_24)
    day_spans = {day: evidence_for(packet, 'day', data['bbox'], data['raw'])
                 for day, data in readings['day_crops'].items()}
    evidence = {span.evidence_id: span for span in (*graph.evidence, *header_spans.values(), *day_spans.values())}
    groups = []
    for region in readings['regions']:
        cell = evidence_for(packet, 'cell', region['bbox'], region['raw'])
        evidence[cell.evidence_id] = cell
        day = day_spans[region['day']]
        first, last = region['slots']
        axis_spans = tuple(header_spans[i].evidence_id for i in range(first,last+1))
        key = digest([cell.evidence_id, axis_spans, day.evidence_id])
        # Ownership offsets must refer to the raw source span, not to a joined
        # display string or to the start of the unrelated course label.
        course_end = cell.raw_text.rfind('\n'+region['venue']) if region['venue'] else len(cell.raw_text)
        if course_end < 0:
            raise ValueError('STACKED_FIELD_NOT_IN_SOURCE')
        course_raw = cell.raw_text[:course_end]
        if ' '.join(course_raw.split()) != region['course']:
            raise ValueError('STACKED_COURSE_NOT_IN_SOURCE')
        support = bind_body_tokens(region, packet.source.content_sha256) if body_confidence else {}

        def attach_confidence(node):
            bound = support.get(node.field)
            if bound is None:
                return node
            return node.model_copy(update={'confidence': bound['confidence'], 'transformations': (
                *node.transformations, BODY_ADAPTER, *('ocr-token:'+token_id for token_id in bound['token_ids']))})

        nodes = [attach_confidence(_node(packet.source, cell, 'course_name', course_raw, 0, course_end,
                       graph.context, value=region['course'])),
                 _node(packet.source, day, 'day_of_week', day.raw_text, 0, len(day.raw_text),
                       graph.context, shared=True, value=region['day'])]
        for field, slot, value in [('start_time', first, region['start']), ('end_time', last, region['end'])]:
            axis_span = header_spans[slot]
            if boundary_domains is not None:
                end = field == 'end_time'
                domain = boundary_domains[slot + int(end), end]
                for clock, witnesses in domain.items():
                    witness_slot, side, raw = witnesses[0]
                    span = header_spans[witness_slot]
                    offset = span.raw_text.rsplit(' / ', 1)[0] if side else ''
                    start = len(offset) + 3 if side else 0
                    node = _node(packet.source, span, field, raw, start, start + len(raw),
                                 graph.context, shared=True, value=clock)
                    nodes.append(node.model_copy(update={
                        'evidence_ids': tuple(sorted({header_spans[i].evidence_id for i, _, _ in witnesses})),
                        'transformations': (*node.transformations, 'time-pair:' + key, 'deferred-printed-clock'),
                    }))
                if not domain:
                    node = _node(packet.source, axis_span, field, axis_span.raw_text, 0,
                                 len(axis_span.raw_text), graph.context, shared=True)
                    nodes.append(node.model_copy(update={'state': FieldState.UNRESOLVED, 'value': None}))
                continue
            node = _node(packet.source, axis_span, field, axis_span.raw_text, 0, len(axis_span.raw_text),
                         graph.context, shared=True, value=value)
            nodes.append(node.model_copy(update={'evidence_ids': tuple(sorted(header_spans[i].evidence_id for i in header_spans)),
                                                'transformations': node.transformations + ('time-pair:'+key, PROFILE)}))
        if region['venue']:
            location_start = cell.raw_text.rfind(region['venue'])
            nodes.append(attach_confidence(_node(packet.source, cell, 'location', region['venue'], location_start, len(cell.raw_text),
                               graph.context, value=region['venue'])))
        if source_field_segmentation:
            # Parse only retained OCR text. Source labels never supply these values.
            lines = cell.raw_text.splitlines()
            room = re.compile(r'(?:[A-Z0-9]+-\d+(?:-?[A-Z])?|[A-Z]+\d+-Lab|(?:[\w-]+ )*Lab(?:-[\w]+)?(?: \([A-Z]+-\d+\))?)')
            venue = lines[-1] if len(lines)>1 and room.fullmatch(lines[-1]) else None
            ambiguous_venue = lines[-1] if len(lines)>1 and ' / ' in lines[-1] and lines[-1].endswith(' Lab') else None
            prefix = re.match(r'^(Lab|Online|Hybrid)-', lines[0], re.I)
            tail = venue or ambiguous_venue
            end = cell.raw_text.rfind('\n'+tail) if tail else len(cell.raw_text)
            start = prefix.end() if prefix else 0
            course_raw = cell.raw_text[start:end]
            nodes = [node for node in nodes if node.field not in {'course_name','location'}]
            course_node = _node(packet.source,cell,'course_name',course_raw,start,end,graph.context,
                                value=' '.join(course_raw.split()))
            # Removing a mode/type prefix or venue cannot increase OCR support.
            bound = support.get('course_name')
            if bound:
                course_node = course_node.model_copy(update={'confidence':bound['confidence'],
                    'transformations':(*course_node.transformations,BODY_ADAPTER)})
            nodes.append(course_node)
            if venue:
                offset = cell.raw_text.rfind(venue)
                node = _node(packet.source,cell,'location',venue,offset,len(cell.raw_text),graph.context,value=venue)
                # The old crop course support includes any newly split tail tokens.
                nodes.append(node.model_copy(update={'confidence':(support.get('location') or bound or {}).get('confidence')}))
            elif ambiguous_venue:
                offset = cell.raw_text.rfind(ambiguous_venue)
                node = _node(packet.source,cell,'location',ambiguous_venue,offset,len(cell.raw_text),
                             graph.context,value=ambiguous_venue)
                nodes.append(node.model_copy(update={'state':FieldState.UNRESOLVED,'value':None}))
            if prefix and prefix[1].lower() == 'lab':
                nodes.append(_node(packet.source,cell,'session_type',prefix[1],0,len(prefix[1]),graph.context,value='Practical'))
        group = EventGroup(group_id=key, evidence_ids=(cell.evidence_id,), domains={})
        groups.append(domain_group(group, nodes))
    return graph.model_copy(update={'groups': tuple(sorted(groups, key=lambda g:g.group_id)),
                                   'evidence': tuple(evidence[k] for k in sorted(evidence))})


def compare(packet, readings, *, body_confidence=False):
    """Bind P1 and B3 to the same candidate graph, decode and retain failures."""
    if readings['status'] != 'COMPLETED':
        return {'runs': {}, 'parity': False}
    settings = development_settings(profile_id=PROFILE)
    graph = stacked_graph(packet, readings, settings, body_confidence=body_confidence)
    outputs = {name: decode(graph, settings, mode) for name, mode in [('P1','constrained'),('B3','unconstrained')]}
    p1, b3 = [outputs[name].get('canonical_output') for name in ('P1', 'B3')]
    parity = bool(p1 and b3 and p1['candidate_graph_digest'] == b3['candidate_graph_digest']
                  and p1['base_score_digest'] == b3['base_score_digest'])
    return {'runs': outputs, 'parity': parity}
