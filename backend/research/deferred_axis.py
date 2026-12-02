"""Matched source-clock domain diagnostic; no implicit meridiem or Gold values."""
from backend.layout.clock_axis import readings, resolve_axis

VERSION='deferred-axis-intervention-v1'


def boundary_readings(observations, *, explicit_24=False):
    """Index literal clock hypotheses by the measured printed boundary and field.

    Adjacent cells may repeat the same boundary. When their readings agree,
    keep the common interpretations (including explicit meridiem evidence).
    Conflicting readings remain alternatives. Time order is a decoder rule.
    """
    boundaries = {}
    for observation in observations:
        slot, following = observation['columns']
        if following != slot + 1 or len(observation['readings']) != 2:
            raise ValueError('CLOCK_BOUNDARY_GEOMETRY_INVALID')
        for side, reading in enumerate(observation['readings']):
            boundaries.setdefault(slot + side, []).append((slot, side, reading['raw']))

    domains = {}
    for boundary, witnesses in boundaries.items():
        for end in (False, True):
            support = {}
            observed = []
            for slot, side, raw in witnesses:
                values = set(readings(raw, end=end, explicit_24=explicit_24))
                if values:
                    observed.append(values)
                for minute in values:
                    support.setdefault(minute, []).append((slot, side, raw))
            common = set.intersection(*observed) if observed else set()
            domains[boundary, end] = {
                f'{minute // 60:02d}:{minute % 60:02d}': tuple(support[minute])
                for minute in sorted(common or support)
            }
    return domains


def compare_axis(ranges, *, same_day_axis_confirmed=False, explicit_24=False):
    domains=[]
    for raw_start,raw_end in ranges:
        starts=readings(raw_start,explicit_24=explicit_24)
        ends=readings(raw_end,end=True,explicit_24=explicit_24)
        domains.append([(a,b) for a in starts for b in ends])
    clock=lambda v:f'{v//60:02d}:{v%60:02d}'
    independent=[min(d) if d else None for d in domains]
    interval_only=[min((pair for pair in d if pair[0]<pair[1]),default=None) for d in domains]
    display=lambda rows:[None if pair is None else [clock(v) for v in pair] for pair in rows]
    joint=resolve_axis(ranges,same_day_axis_confirmed=same_day_axis_confirmed,explicit_24=explicit_24)
    return {'version':VERSION,'literal_domains':domains,'independent':display(independent),
        'interval_only':display(interval_only),'joint':joint,
        'shared_domain':True,'values_generated_from_reference':False,'calendar_authority':False}
