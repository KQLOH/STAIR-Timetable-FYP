"""Opt-in field acquisition from native cells and their literal source legend.

No Gold, temporal answers, confidence scores or calendar authority are inputs.
The companion HTML is an explicit additional source input, shared with controls;
this is not an OCR-only improvement. Historical constructors remain unchanged.
"""
from collections import defaultdict
from hashlib import sha256
import re

from backend.models.evidence import EvidenceSpan, SourceDocument
from backend.models.event import FieldState
from backend.reconstruction.candidates import _node
from backend.reconstruction.models import digest
from backend.layout.ruled import domain_group
from backend.research.native_source import ROOM

VERSION = 'source-fields-companion-legend-v1'
CODE = re.compile(r'^(?P<code>[A-Z]{2,}\d{3,4}[A-Z]?)(?:\s+-\s+(?P<section>[^\n]+))?$')
FIELDS = {'course_code', 'course_name', 'lecturer', 'section', 'location', 'session_type'}


def literal_range(text, value):
    """A native line wrap is whitespace, with original ownership retained.

    No spelling/fuzzy replacement; a non-contiguous or non-unique match fails.
    """
    if value in text:
        start=text.index(value)
        return start,start+len(value)
    matches=list(re.finditer(r'\s+'.join(re.escape(w) for w in value.split()),text))
    if len(matches)!=1:
        raise ValueError('FIELD_VALUE_NOT_IN_BOUND_SOURCE')
    return matches[0].span()


def source_legend(raw_html):
    """Read explicit legend roles, retaining duplicates rather than choosing one."""
    from bs4 import BeautifulSoup, NavigableString
    checksum = sha256(raw_html).hexdigest()
    soup = BeautifulSoup(raw_html, 'html.parser')
    entries = defaultdict(list)
    for index, entry in enumerate(soup.select('.courses .course')):
        code = entry.select_one('.cc')
        if code is None:
            continue
        section, staff = entry.select_one('.grp2'), entry.select_one('.ct')
        key = (code.get_text(' ', strip=True), section.get_text(' ', strip=True) if section else '')
        # Titles are literal direct text, not inferred from a course-code dictionary.
        title = ''.join(str(t) for t in entry.children if isinstance(t, NavigableString)).strip(' -\r\n\t')
        entries[key].append({'title': title, 'staff': staff.get_text(' ', strip=True) if staff else '',
                             'literal': entry.get_text(' ', strip=True), 'selector': f'.courses .course[{index}]'})
    return {'source_document': SourceDocument(source_document_id='companion-html:'+checksum,
        content_sha256=checksum, route='text', media_type='text/html', content_hash_basis='original_bytes').model_dump(mode='json'),
        'entries': dict(entries), 'version': VERSION}


def parse_cell(raw, legend):
    """Use only an explicit code-first cell grammar; leave other layouts alone."""
    lines = raw.splitlines()
    match = CODE.fullmatch(lines[0].strip()) if lines else None
    if not match:
        return None
    result = {'course_code': match['code'], 'section': match['section'], 'raw': raw, 'uncertainties': []}
    tail = lines[-1].strip() if len(lines) > 1 else ''
    venue = tail if ROOM.fullmatch(tail) else None
    staff_lines = lines[1:-1] if venue else lines[1:]
    staff = ' '.join(staff_lines).strip() or None
    hits = legend['entries'].get((match['code'], match['section'] or ''), [])
    entry = hits[0] if len(hits) == 1 else None
    result.update(location=venue, lecturer=staff, course_name=entry['title'] if entry else None, legend=entry)
    if len(hits) != 1:
        result['uncertainties'].append('LEGEND_NOT_UNIQUE')
    if staff and ('…' in staff or '...' in staff):
        prefix = re.split(r'…|\.\.\.', staff, maxsplit=1)[0]
        choices = [s.strip() for s in entry['staff'].split(',')] if entry else []
        matches = [s for s in choices if s.startswith(prefix)]
        if len(matches) == 1:
            result['lecturer'] = matches[0]
            result['lecturer_from_legend'] = True
        else:
            result['lecturer'] = None
            result['uncertainties'].append('TRUNCATED_LECTURER_NOT_UNIQUE')
    elif not staff and entry and entry['staff']:
        choices = [s.strip() for s in entry['staff'].split(',') if s.strip()]
        if len(choices) == 1:
            result['lecturer'] = choices[0]
            result['lecturer_from_legend'] = True
        else:
            result['uncertainties'].append('MULTIPLE_LEGEND_LECTURERS')
    # Unsupported tail text cannot silently become a lecturer or venue.
    if venue is None and len(lines) > 1:
        result['lecturer'] = None
        result['uncertainties'].append('VENUE_OR_ROLE_BOUNDARY_UNRESOLVED')
    return result


def acquire_fields(graph, readings, raw_html):
    """Return new graph + identical shared field ledger for matched controls.

    Existing group IDs, clock domains, scenario and source identity stay intact.
    A companion document has its own digest/identity; it is not labelled OCR.
    Source absence is deliberately not granted by this acquisition function.
    """
    legend = source_legend(raw_html)
    if not any(CODE.fullmatch(s.raw_text.splitlines()[0].strip())
               for g in graph.groups for s in graph.evidence if s.evidence_id in g.evidence_ids
               and s.bbox and s.raw_text and s.evidence_id.startswith('stacked-')):
        return graph, {'version':VERSION, 'records':[{'group_id':g.group_id,
            'status':'UNCHANGED_UNSUPPORTED_LAYOUT'} for g in graph.groups],
            'Gold_used':False,'calendar_authority':False,'absence_authority_granted':False}
    # Canonical packets have one capture identity. Make the linked inputs an
    # explicit derived composite, instead of falsely attributing HTML to a PDF.
    basis = {'version': VERSION, 'primary_capture': graph.source.model_dump(mode='json'),
             'companion_source': legend['source_document']}
    composite = graph.source.model_copy(update={'source_document_id':'source-bundle:'+digest(basis),
        'content_sha256':digest(basis), 'route':'text', 'media_type':'application/json',
        'content_hash_basis':'parser_output_json','predecessor_document_id':graph.source.source_document_id})
    graph = graph.model_copy(update={'source':composite, 'evidence':tuple(s.model_copy(update={
        'source_document_id':composite.source_document_id,
        'transformations':(*s.transformations,'original-capture:'+s.source_document_id)}) for s in graph.evidence)})
    evidence = {s.evidence_id: s for s in graph.evidence}
    groups, records = [], []
    for group in graph.groups:
        cells = [s for s in graph.evidence if s.evidence_id in group.evidence_ids and s.bbox
                 and s.evidence_id.startswith('stacked-') and CODE.match(s.raw_text.splitlines()[0] if s.raw_text else '')]
        # The course cell, not the clock/day spans, must be uniquely identifiable.
        cells = list({s.evidence_id: s for s in cells}.values())
        if len(cells) != 1:
            groups.append(group)
            records.append({'group_id': group.group_id, 'status': 'UNCHANGED_UNSUPPORTED_LAYOUT'})
            continue
        cell = cells[0]
        parsed = parse_cell(cell.raw_text, legend)
        if parsed is None:
            groups.append(group)
            continue
        native = cell.model_copy(update={'route': 'native_pdf', 'confidence': None,
            'transformations': (*cell.transformations, VERSION)})
        evidence[native.evidence_id] = native
        nodes = [n for field, domain in group.domains.items() if field not in FIELDS
                 for n in domain if n.state != FieldState.MISSING]
        entry = parsed['legend']
        span = None
        if entry:
            span = EvidenceSpan(evidence_id='legend:'+digest([legend['source_document'], entry]),
                source_document_id=composite.source_document_id, route='text',
                raw_text=entry['literal'], locator=entry['selector'], transformations=(VERSION,
                    'original-capture:'+legend['source_document']['source_document_id']))
            evidence[span.evidence_id] = span
        for field in ('course_code', 'section', 'location', 'lecturer', 'course_name'):
            value = parsed.get(field)
            if value is None:
                continue
            owner = span if field == 'course_name' or field == 'lecturer' and parsed.get('lecturer_from_legend') else native
            if owner is None:
                raise ValueError('FIELD_VALUE_NOT_IN_BOUND_SOURCE:'+field)
            start,end = literal_range(owner.raw_text,value)
            nodes.append(_node(graph.source, owner, field, owner.raw_text[start:end], start, end, graph.context,
                shared=owner is span, value=value))
        for field, code in (('lecturer', 'TRUNCATED_LECTURER_NOT_UNIQUE'),
                            ('lecturer', 'MULTIPLE_LEGEND_LECTURERS'), ('course_name', 'LEGEND_NOT_UNIQUE'),
                            ('location', 'VENUE_OR_ROLE_BOUNDARY_UNRESOLVED')):
            if code in parsed['uncertainties']:
                node = _node(graph.source, native, field, native.raw_text, 0, len(native.raw_text), graph.context)
                nodes.append(node.model_copy(update={'state': FieldState.UNRESOLVED, 'value': None, 'shared': True}))
        # Keep cell provenance for source association, including if title is in the legend.
        rebuilt = domain_group(group, nodes, diagnostics=(VERSION,))
        groups.append(rebuilt.model_copy(update={'evidence_ids': tuple(sorted({*rebuilt.evidence_ids, native.evidence_id}))}))
        records.append({'group_id': group.group_id, 'status': 'SOURCE_FIELDS_ACQUIRED',
            'fields': {f: parsed.get(f) for f in FIELDS if f != 'session_type'},
            'uncertainties': parsed['uncertainties'], 'cell_evidence_id': native.evidence_id,
            'legend_evidence_id': span.evidence_id if span else None})
    return graph.model_copy(update={'groups': tuple(groups), 'evidence': tuple(evidence.values())}), {
        'version': VERSION, 'composite_basis':basis, 'companion_source': legend['source_document'], 'records': records,
        'Gold_used': False, 'calendar_authority': False, 'absence_authority_granted': False,
        'comparison_requirement': 'Same original inputs and this field ledger supplied to all new matched controls.'}
