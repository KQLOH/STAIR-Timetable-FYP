"""Package the existing stacked OCR and geometric session crosswalk."""

import json
from pathlib import Path

from backend.models.event import CanonicalTimetable
from backend.reconstruction.models import development_settings
from backend.research.stacked_grid_ocr import evidence_for, stacked_graph
from tools.spring2026_evaluation import checked, read


def intersection_over_union(a,b):
    overlap = max(0, min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return overlap / ((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-overlap)


def production_frames(root, out, spec, pages):
    from backend.research.integrity import file_sha256

    def save(path, value):
        with path.open('x',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,separators=(',',':'))
        return {'path':path.relative_to(root).as_posix(),'sha256':file_sha256(path)}

    source = read(checked(root,spec['source_reference']))['rows']
    captures=read(checked(root,spec['development_capture_index']))['pages']
    settings=development_settings(**spec['settings'], profile_id='stacked-grid-clock-development-v1')
    records=[]
    for item in captures:
        page=pages[item['page_id']]
        raw=read(checked(root,item['raw_capture']))
        readings=read(checked(root,item['stacked_capture']))['readings']
        readings['day_crops']={int(key):value for key,value in readings['day_crops'].items()}
        packet=CanonicalTimetable.model_validate(raw['packet'])
        packet=packet.model_copy(update={'source':packet.source.model_copy(update={
            'source_family_id':'comsats-lahore-spring2026','timetable_id':page.timetable_id})})
        graph=stacked_graph(packet,readings,settings,body_confidence=True)
        scope={'page_id':page.page_id,'timetable_id':page.timetable_id}
        roster=[r for r in source if r['source_page']==page.page_number]
        if len(roster)!=len(graph.groups):
            raise ValueError('Candidate and session geometry frame changed')
        spans={span.evidence_id:span for span in graph.evidence}
        cell_ids={evidence_for(packet,'cell',region['bbox'],region['raw']).evidence_id for region in readings['regions']}
        authority=[]
        crosswalk={}
        for group in graph.groups:
            cell_id,=cell_ids.intersection(group.evidence_ids)
            box=spans[cell_id].bbox
            rect=(box.x0,box.y0,box.x1,box.y1)
            matches=[r['source_session_id'] for r in roster
                     if intersection_over_union(rect,[v*200/72 for v in r['region']])>=.75]
            if len(matches)!=1:
                raise ValueError(f'Source geometry does not uniquely bind a session on page {page.page_number}')
            identity=f'source-geometry:{matches[0]}'
            from backend.models.evidence import EvidenceSpan
            authority.append(EvidenceSpan(evidence_id=identity,source_document_id=packet.source.source_document_id,
                                          route='authority',raw_text=matches[0],page=1,bbox=box,
                                          locator='Verified source geometry crosswalk; no reference field values.'))
            crosswalk[group.group_id]={'source_session_id':matches[0],'identity_evidence_ids':[identity]}
        if len({row['source_session_id'] for row in crosswalk.values()})!=len(roster):
            raise ValueError('Candidate groups must own distinct source session IDs')
        graph=graph.model_copy(update={'evidence':(*graph.evidence,*authority)})
        path=out/f'{page.page_id}_production_frame.json'
        binding=save(path,{'partition':'development','scope':scope,'original_source_sha256':item['source_pdf_sha256'],
                           'sealed_stacked_graph':graph.model_dump(mode='json'),'packet':packet.model_dump(mode='json'),
                           'authority_by_group':crosswalk})
        records.append({'page_id':page.page_id,'capture':binding})
    return save(out/'development_frame.json',{'pages':records})
