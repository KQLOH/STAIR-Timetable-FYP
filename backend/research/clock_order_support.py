"""Source-only ranking evidence from a partially legible, ruled daily axis."""

from backend.models.event import FieldState
from backend.reconstruction.models import Relation
from backend.research.deferred_axis import boundary_readings
from backend.research.stacked_grid_ocr import evidence_for


def clock_support(observations):
    """Find each observed reading that participates in an increasing daily axis.

    Gaps can constrain order but supply no clock values. Conflicting readings
    remain available to the decoder. An impossible axis supplies no support.
    """
    slots = [item['columns'][0] for item in observations]
    if not 1 <= len(slots) <= 32 or slots != list(range(1, len(slots) + 1)):
        raise ValueError('ORDERED_PRINTED_CLOCK_BOUNDARIES_REQUIRED')
    domains = boundary_readings(observations)
    last = len(slots) + 1
    observed = {}
    for boundary in range(1, last + 1):
        readings = domains.get((boundary, boundary == last), {})
        if readings:
            observed[boundary] = {
                value: int(value[:2]) * 60 + int(value[3:]) for value in readings
            }
    if not observed:
        return {}

    def reachable(boundaries, reverse=False):
        previous = None
        limit = last if reverse else 1
        result = {}
        for boundary in boundaries:
            distance = abs(boundary - limit)
            if reverse:
                bound = 1440 if previous is None else max(previous.values())
                permitted = {p: m for p, m in observed[boundary].items() if m <= bound - distance}
            else:
                bound = 0 if previous is None else min(previous.values())
                permitted = {p: m for p, m in observed[boundary].items() if m >= bound + distance}
            if not permitted:
                return {}
            result[boundary] = permitted
            previous, limit = permitted, boundary
        return result

    forward = reachable(observed)
    backward = reachable(reversed(observed), reverse=True)
    if not forward or not backward:
        return {}
    return {boundary: frozenset(set(forward[boundary]) & set(backward[boundary]))
            for boundary in observed}


def add_source_clock_relations(graph, packet, readings):
    """Add matching clock/day relations while preserving all candidate nodes."""
    support = clock_support(readings['axis']['observations'])
    source_slots = {
        evidence_for(packet, 'cell', region['bbox'], region['raw']).evidence_id: region['slots']
        for region in readings['regions']
    }
    groups = []
    for group in graph.groups:
        cell, = (evidence_id for evidence_id in group.evidence_ids if evidence_id in source_slots)
        first, last = source_slots[cell]
        day, = (node for node in group.domains['day_of_week'] if node.state == FieldState.PRESENT)
        relations = list(group.relations)
        for field, boundary in (('start_time', first), ('end_time', last + 1)):
            compatible = support.get(boundary)
            if not compatible:
                continue
            for node in group.domains[field]:
                if node.state == FieldState.PRESENT:
                    relations.append(Relation(
                        left=node.node_id, right=day.node_id,
                        kind='header_scope', compatible=node.value in compatible,
                    ))
        groups.append(group.model_copy(update={'relations': tuple(relations)}))
    return graph.model_copy(update={'groups': tuple(groups)}), support
