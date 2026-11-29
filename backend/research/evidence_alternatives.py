"""Opt-in additional domains from retained independent OCR observations only."""
from backend.models.event import FieldState
from backend.models.evidence import EvidenceSpan
from backend.reconstruction.models import FieldNode,digest

def add_observed_alternatives(graph,observations):
    """Input carries full literal source reading, field and original group ID.

    Callers must supply acquired evidence, never a Gold value. New options do
    not erase originals, unknowns, or applicability and never gain confidence
    that the recognition engine did not provide.
    """
    indexed={g.group_id:g for g in graph.groups};spans=list(graph.evidence);changes={}
    for record in observations:
        gid=record['group_id'];field=record['field'];raw=record['raw'];value=record['value']
        if gid not in indexed or field not in indexed[gid].domains:raise ValueError('ALTERNATIVE_SCOPE_INVALID')
        if not raw or not isinstance(value,str) or ' '.join(value.split()) not in ' '.join(raw.split()):raise ValueError('ALTERNATIVE_VALUE_NOT_LITERAL')
        confidence=record.get('confidence')
        sid='independent-ocr:'+digest([graph.source.source_document_id,gid,field,raw,record['engine']])
        span=EvidenceSpan(evidence_id=sid,source_document_id=graph.source.source_document_id,route='ocr',raw_text=raw,
            page=record.get('page',1),bbox=record.get('bbox'),confidence=confidence,transformations=('independent-ocr:'+record['engine'],))
        if sid not in {e.evidence_id for e in spans}:spans.append(span)
        domains=changes.setdefault(gid,dict(indexed[gid].domains));domain=list(domains[field])
        if any(n.state==FieldState.PRESENT and n.value==value for n in domain):continue
        if sum(n.state!=FieldState.MISSING for n in domain)>=8:raise ValueError('ALTERNATIVE_DOMAIN_CAP')
        domain.insert(0,FieldNode(candidate_id=gid,node_id='alternative:'+digest([sid,field,value]),field=field,value=value,
            raw=value,state=FieldState.PRESENT,evidence_ids=(sid,),confidence=confidence,transformations=('observed-independent-ocr-v1','source-whitespace-collapse')))
        domains[field]=tuple(domain)
    return graph.model_copy(update={'evidence':tuple(spans),'groups':tuple(g.model_copy(update={'domains':changes[g.group_id]})
        if g.group_id in changes else g for g in graph.groups)})

def evidence_routing(event,required_fields):
    """Conservative additional gate, never a calendar permission or probability."""
    reasons=[];scores=[]
    for obs in event.revision.observations:
        if obs.field_name not in set(required_fields)|{'course_code','course_name'}:continue
        if obs.field_name in required_fields and obs.state in {FieldState.MISSING,FieldState.UNRESOLVED}:reasons.append('UNRESOLVED:'+obs.field_name)
        values={a.normalized_value for a in obs.alternatives if a.normalized_value is not None}
        if len(values)>1:reasons.append('COMPETING_SOURCE_READINGS:'+obs.field_name)
        if obs.state==FieldState.PRESENT and obs.confidence is not None:scores.append(obs.confidence)
        if obs.field_name in {'course_code','course_name','location'} and obs.state==FieldState.PRESENT:
            if obs.confidence is None:reasons.append('UNKNOWN_SOURCE_SUPPORT:'+obs.field_name)
            elif obs.confidence<.5:reasons.append('WEAK_SOURCE_SUPPORT:'+obs.field_name)
    return {'additional_gate_passed':not reasons,'source_support_index':min(scores) if scores else None,
        'reason_codes':reasons,'score_is_probability':False,'calendar_authority_granted':False}
