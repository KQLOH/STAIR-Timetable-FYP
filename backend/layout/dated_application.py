"""Application bridge for the existing source-dated reader; no registered changes."""
from io import BytesIO
from backend.layout.dated_week import parse_week, DETAIL_VERSION
from backend.models.event import FieldState
from backend.reconstruction.models import EventGroup, Context, development_settings, digest
from backend.reconstruction.candidates import build_graph, _node, FIELDS


def read_pdf(packet, raw):
    if packet.source.route!='ocr':return packet
    import pdfplumber
    with pdfplumber.open(BytesIO(raw)) as pdf:
        first=pdf.pages[0]
        if first.width*first.height*(200/72)**2>8_000_000:
            return packet
        image=first.to_image(resolution=200).original.convert('RGB')
        try:parsed,trace=parse_week(packet,image,details=True)
        except ValueError as error:
            if str(error).startswith('DATED_WEEK_'):return packet
            raise
    return parsed if trace.get('status')=='SOURCE_DATED_PARTIAL_FIELDS' and parsed.events else packet


def graph(packet):
    """Bind measured field observations to the unchanged development decoder."""
    if not packet.events or not all(e.revision.method_id==DETAIL_VERSION for e in packet.events):
        return None
    settings=development_settings(profile_id='ocr-layout-m52-v1')
    base=build_graph(packet.model_copy(update={'events':()}),settings)
    spans={s.evidence_id:s for s in packet.evidence};groups=[]
    for event in packet.events:
        revision=event.revision;domains={}
        for field in FIELDS:
            observation=next(o for o in revision.observations if o.field_name==field)
            missing=_node(packet.source,next(iter(spans.values())),field,'',0,0,Context()).model_copy(
                update={'value':None,'state':FieldState.MISSING,'raw':None,'evidence_ids':(),'ownership_units':()})
            # A field can only enter the domain with its reader's original source witnesses.
            refs=observation.evidence_ids
            value=revision.content.model_dump(mode='json')[field]
            if observation.state==FieldState.PRESENT and value is not None and refs and all(i in spans for i in refs):
                span=spans[refs[0]]
                node=_node(packet.source,span,field,span.raw_text,0,len(span.raw_text),Context(),value=value)
                node=node.model_copy(update={'evidence_ids':refs,'confidence':observation.confidence,'ownership_units':(event.candidate_id+':measured-field:'+field,), 'transformations':observation.transformations+
                    ('time-pair:'+event.candidate_id,)})
                # This reader has already established one field value from a
                # closed cell and unique axis. Do not invent a competing
                # "missing" reading. The decoder can still reject the event.
                domains[field]=(node,)
            elif observation.state==FieldState.UNRESOLVED and refs:
                key=digest([event.candidate_id,field,observation.raw_value])
                uncertain=missing.model_copy(update={'candidate_id':key,'node_id':'unresolved:'+key,'state':FieldState.UNRESOLVED,'raw':observation.raw_value,'evidence_ids':refs})
                domains[field]=(uncertain,missing)
            else:domains[field]=(missing,)
        from backend.layout.service import relations
        groups.append(EventGroup(group_id=event.candidate_id,evidence_ids=tuple(sorted({i for o in revision.observations for i in o.evidence_ids})),domains=domains,relations=relations(domains)))
    return base.model_copy(update={'evidence':packet.evidence,'groups':tuple(groups),'capture_aliases':{}}),settings,{'profile':'source-dated-week-details-v2','scope':'First dated weekly grid only; course overview is not extra sessions','calendar_write_authorized':False}
