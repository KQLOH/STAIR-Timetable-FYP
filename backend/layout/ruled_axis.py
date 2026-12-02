"""Versioned source-axis development entry; never claims PRE-02 registration.

Uses the existing ruled-grid extractor and decoder. Only a complete measured
clock header with corroborated weekday rows may enable unique same-day clock
normalization. Original S2a HTTP behavior remains unchanged.
"""
import re
from backend.layout.clock_axis import resolve_axis,POLICY
from backend.layout.ruled import ruled_graph,time_header,row_header_text,SHORT_DAYS
from backend.reconstruction.models import digest
from backend.reconstruction.decoder import decode
from backend.services.normalizer import normalize_day

PROFILE='source-axis-development-v1'
CONFIG={'profile_id':PROFILE,'status':'DEVELOPMENT_ONLY_NOT_REGISTERED',
        'clock_policy':POLICY,'base_reader':'ocr-ruled-grid-s2a-v1',
        'full_header_required':True,'min_distinct_weekdays':3,
        'raw_ocr_not_rewritten':True,'no_reference_inference':True}


def source_axis(packet,page,pagecells,day_axis,derived_cells):
    bands={}
    for cell in pagecells:
        match=time_header(cell)
        if cell['col']>0 and not cell['ambiguous'] and match:
            bands.setdefault(cell['row'],[]).append(cell)
    days=[];day_cells=[]
    for c in pagecells:
        if id(c) not in day_axis:continue
        value=day_axis[id(c)]
        if value is None:
            raw,_=row_header_text(c);name=normalize_day(raw)
            if name:value=['MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY','SUNDAY'].index(name)+1
        if value is not None:days.append(value);day_cells.append(c)
    last_col=max((c['end_col'] for c in pagecells),default=0)
    values={};reports=[]
    explicit=any(s.page==page.page and re.search(r'\b24[ -]hour\b',s.raw_text,re.I) for s in packet.evidence)
    for row,headers in sorted(bands.items()):
        headers.sort(key=lambda c:c['col'])
        complete=(headers[0]['col']==1 and headers[-1]['end_col']==last_col
            and all(a['end_col']==b['col'] for a,b in zip(headers,headers[1:])))
        corroborated=len(set(days))>=3
        pairs=[tuple(time_header(c)[i] for i in [1,2]) for c in headers]
        result=resolve_axis(pairs,same_day_axis_confirmed=complete and corroborated,explicit_24=explicit)
        basis=[derived_cells[id(c)].evidence_id for c in headers+day_cells if id(c) in derived_cells]
        proof={'page':page.page,'row':row,'header_source_ids':basis,
            'columns':[[c['col'],c['end_col']] for c in headers],
            'complete_measured_header':complete,'observed_distinct_weekdays':sorted(set(days)),
            'raw_clock_pairs':pairs,'result':result}
        proof_id=digest(proof);reports.append({**proof,'proof_digest':proof_id})
        if result['status']=='RESOLVED_UNIQUE':
            for cell,interval in zip(headers,result['intervals']):
                values[id(cell)]={'interval':interval,'basis_evidence_ids':basis,'proof_digest':proof_id}
    return values,reports


def compare_axis_modes(packet,supplement):
    graph,settings,layout=ruled_graph(packet,supplement,axis_normalizer=source_axis)
    settings=settings.model_copy(update={'profile_id':PROFILE})
    graph=graph.model_copy(update={'settings_digest':digest(settings.model_dump(mode='json')),
        'diagnostics':graph.diagnostics+('SOURCE_AXIS_DEVELOPMENT_NOT_REGISTERED',)})
    runs={mode:decode(graph,settings,mode) for mode in ['constrained','unconstrained']}
    for mode,result in runs.items():
        c=result.get('canonical_output')
        if c is None:continue
        c['method_id']='P1-source-axis-development-v1' if mode=='constrained' else 'B3-source-axis-development-v1'
        c['layout']=layout;c['development_configuration']=CONFIG
        result['canonical_digest']=digest(c)
    a,b=[runs[m].get('canonical_output') for m in ['constrained','unconstrained']]
    parity=bool(a and b and a['candidate_graph_digest']==b['candidate_graph_digest']
        and a['base_score_digest']==b['base_score_digest']
        and [(x['assignments_visited'],x['operations']) for x in a['components']]
            ==[(x['assignments_visited'],x['operations']) for x in b['components']])
    return {'runs':runs,'matching_checks_passed':parity,'registered_comparator_ready':False,
            'scope':'SOURCE_AXIS_DEVELOPMENT_ONLY','configuration':CONFIG}
