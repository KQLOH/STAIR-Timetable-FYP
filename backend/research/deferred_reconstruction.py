"""Common literal body candidates with an explicit source-axis intervention.

This is a new research constructor boundary, not the original frozen B3.
It never grants calendar authority or resolves competing body readings.
"""
from backend.research.deferred_axis import compare_axis
from backend.reconstruction.models import digest

def literal_body(group):
    fields={}
    for field,nodes in group.domains.items():
        if field in {'start_time','end_time'}:continue
        values={n.value for n in nodes if n.state=='PRESENT' and n.value is not None}
        if len(values)==1:fields[field]=next(iter(values))
    return fields

def construct(group, region, ranges, *, same_day_axis_confirmed):
    body=literal_body(group)
    axis=compare_axis(ranges,same_day_axis_confirmed=same_day_axis_confirmed)
    result={}
    for method in ('independent','interval_only','joint'):
        intervals=axis['joint']['intervals'] if method=='joint' else axis[method]
        first,last=region['slots'];fields=dict(body)
        if intervals and intervals[first-1] and intervals[last-1]:
            fields.update(start_time=intervals[first-1][0],end_time=intervals[last-1][1])
        result[method]=fields
    return {'shared_body_digest':digest(body),'shared_domain_digest':digest(axis['literal_domains']),
            'candidates':result,'calendar_authority':False}
