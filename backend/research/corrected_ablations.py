"""Same-builder component ablations; no source labels or alternate parser."""
from backend.reconstruction.models import digest
from backend.reconstruction.scoring import support,applicable
from backend.reconstruction.adapter import canonical_event
from backend.reconstruction.constraints import event_findings

def without_geometry_association(graph):
    """Remove cross-region header assignments, retaining body OCR/confidence.

    This is conditional on the common OCR acquisition/cell inventory. It is not
    a claim to have removed geometry from the earlier crop recognition itself.
    """
    groups=[]
    for group in graph.groups:
        domains=dict(group.domains);removed=set()
        body_ids={eid for field in ('course_code','course_name','location') for node in domains[field]
            if node.state=='PRESENT' for eid in node.evidence_ids}
        for field in ('day_of_week','start_time','end_time'):
            retained=[]
            for node in domains[field]:
                if node.state=='MISSING' or set(node.evidence_ids)&body_ids:retained.append(node)
                else:removed.add(node.node_id)
            domains[field]=tuple(retained)
        groups.append(group.model_copy(update={'domains':domains,'relations':tuple(r for r in group.relations
            if r.left not in removed and r.right not in removed)}))
    return graph.model_copy(update={'groups':tuple(groups)})

def independent_fields(graph,settings):
    """Field-local extraction/completeness with the original normalisation.

    Relation and temporal coupling are the removed components; invalid outputs
    remain predictions for scoring. The common candidates/uncertainty survive.
    """
    events=[]
    for group in graph.groups:
        size=len(applicable(group))
        def key(n):
            present=n.state=='PRESENT'
            value=(settings.base_weights['extraction']*support(n,graph,settings)/10000+
                settings.base_weights['completeness']*present)/size-settings.omission_cost_units*(not present)
            return (-value,n.node_id)
        selection={f:min(nodes,key=key) for f,nodes in group.domains.items()}
        findings=event_findings(group,selection,graph)
        events.append(canonical_event(group,selection,graph,'unconstrained',findings))
    return events
