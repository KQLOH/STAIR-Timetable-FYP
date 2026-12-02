"""Opt-in re-extraction into a new evidence graph; never patch ACCEPT or approval.

Original recognition remains in the immutable prior frame and returned history.
Same-source parser agreement is corroboration, not independent human verification.
"""
from backend.models.event import FieldState
from backend.reconstruction.models import Graph,digest
from backend.models.evidence import EvidenceSpan,BoundingBox
from backend.research.source_crosscheck import crosscheck,literal,FIELDS

PROTECTED=('day_of_week','date','start_time','end_time','source_timezone')

def present_values(group,field):
    return {digest(n.value) for n in group.domains.get(field,()) if n.state==FieldState.PRESENT}

def recover_frame(frame,native_graph,associations,witnesses,*,source_pdf_sha256):
    """Associations/witnesses come from measured source boxes, never Gold labels."""
    original=Graph.model_validate(frame['sealed_stacked_graph'])
    if original.source.model_dump()!=native_graph.source.model_dump():raise ValueError('RECOVERY_SOURCE_CHANGED')
    native={g.group_id:g for g in native_graph.groups};evidence={e.evidence_id:e for e in original.evidence}
    evidence.update({e.evidence_id:e for e in native_graph.evidence})
    groups=[];authority={};history=[]
    for old in original.groups:
        proposed=native[associations[old.group_id]]
        content={field:next((n.value for n in old.domains[field] if n.state==FieldState.PRESENT),None) for field in FIELDS}
        disagreement=crosscheck(content,proposed)
        changed=not disagreement['additional_gate_passed']
        reasons=[];witness=witnesses[old.group_id]
        if changed:
            if any(n.state in {FieldState.UNRESOLVED,FieldState.CONFLICTING} for f in FIELDS for n in proposed.domains.get(f,())):
                reasons.append('NATIVE_SOURCE_REMAINS_AMBIGUOUS')
            if not witness.get('parser_agreement'):reasons.append('PARSER_CORROBORATION_FAILED')
            for field in FIELDS:
                for node in proposed.domains.get(field,()):
                    if node.state!=FieldState.PRESENT:continue
                    spans=[e for e in native_graph.evidence if e.evidence_id in node.evidence_ids]
                    mapped=field=='session_type' and literal(node.raw).lower()=='lab' and node.value=='Practical'
                    if (not spans or any(e.route!='native_pdf' for e in spans)
                            or not node.raw or literal(node.raw) not in literal(witness.get('raw',''))
                            or not (literal(node.value)==literal(node.raw) or mapped)):
                        reasons.append('NATIVE_LITERAL_SUPPORT_FAILED:'+field)
            for field in PROTECTED:
                if present_values(old,field)!=present_values(proposed,field):reasons.append('PROTECTED_TEMPORAL_FIELD_CHANGED:'+field)
            for field in FIELDS:
                if present_values(old,field) and not present_values(proposed,field):reasons.append('PRESENT_FIELD_WOULD_BE_LOST:'+field)
        selected=old
        if changed and not reasons:
            span_id='native-corroboration:'+digest([source_pdf_sha256,old.group_id,witness['raw']])
            span=EvidenceSpan(evidence_id=span_id,source_document_id=original.source.source_document_id,
                route='native_pdf',raw_text=witness['raw'],page=witness['page'],bbox=BoundingBox(**witness['bbox']),
                confidence=None,transformations=('PDFium-literal-parser','same-source-not-independent',
                                                 'original-pdf-sha256:'+source_pdf_sha256))
            evidence[span_id]=span
            domains={f:tuple(n.model_copy(update={'evidence_ids':tuple(sorted({*n.evidence_ids,span_id})),
                      'transformations':(*n.transformations,'source-reacquisition-v1')})
                      if f in FIELDS and n.state==FieldState.PRESENT else n for n in nodes)
                     for f,nodes in proposed.domains.items()}
            selected=proposed.model_copy(update={'domains':domains,'evidence_ids':tuple(sorted({*proposed.evidence_ids,span_id}))})
        groups.append(selected);authority[selected.group_id]=frame['authority_by_group'][old.group_id]
        history.append({'old_group_id':old.group_id,'new_group_id':selected.group_id,'attempted':changed,
            'recovered':selected is not old,'refusal_reasons':reasons,'parser_agreement':witness.get('parser_agreement'),
            'previous_group':old.model_dump(mode='json') if selected is not old else None,
            'human_confirmation_created':False,'calendar_authority':False})
    updated=original.model_copy(update={'groups':tuple(sorted(groups,key=lambda g:g.group_id)),
                                     'evidence':tuple(evidence[k] for k in sorted(evidence))})
    Graph.model_validate(updated.model_dump(mode='json'))
    return {**frame,'sealed_stacked_graph':updated.model_dump(mode='json'),'authority_by_group':authority,
            'source_recovery':{'version':'source-reacquisition-v1','previous_frame_digest':digest(frame),'history':history,
                               'reference_values_used':False,'old_approvals_transferred':False}}
