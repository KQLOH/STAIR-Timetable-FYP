"""Apply an approved one-week scenario to routing without substituting Gold fields."""

from datetime import date, timedelta

from backend.models.event import EventContent, EventRevision, FieldObservation
from backend.models.evidence import EvidenceSpan
from backend.reconstruction.models import Finding, FieldNode, digest


def contextualize_graph(graph, specification):
    """Bind approved scenario facts before search, never reference event values.

    Dates are derived only from a unique source weekday. Unknown/multi-valued
    weekdays retain their original unresolved date domain.
    """
    graph, authority, dates = attach_scenario(graph, specification)
    groups = []
    for group in graph.groups:
        days = {n.value for n in group.domains['day_of_week'] if n.state == 'PRESENT'}
        facts = {'cohort_id': graph.source.timetable_id, 'source_timezone': specification['timezone']}
        if len(days) == 1:
            day = next(iter(days))
            if isinstance(day, int) and 1 <= day <= 7:
                facts['date'] = dates[day-1]
        domains = dict(group.domains)
        for field, value in facts.items():
            if any(n.state != 'MISSING' for n in domains[field]):
                continue
            domains[field] = (FieldNode(candidate_id=group.group_id,
                node_id='scenario:'+digest([group.group_id, field, value]), field=field,
                value=value, state='PRESENT', evidence_ids=(authority.evidence_id,), shared=True,
                transformations=('approved-controlled-scenario-v2',)),)
        groups.append(group.model_copy(update={'domains': domains}))
    context = graph.context.model_copy(update={
        'timezone_authority_ids': tuple(dict.fromkeys((*graph.context.timezone_authority_ids, authority.evidence_id)))})
    return graph.model_copy(update={'groups': tuple(groups), 'context': context})


def attach_scenario(graph, specification):
    start, end = (date.fromisoformat(value) for value in specification['week'])
    if start.isoweekday() != 1 or end != start + timedelta(days=6) or not graph.source.timetable_id:
        raise ValueError('Controlled replay requires one bounded Monday–Sunday week and an evidenced timetable')
    dates = tuple((start + timedelta(days=index)).isoformat() for index in range(7))
    source = graph.source
    span = EvidenceSpan(evidence_id='controlled-week:'+source.timetable_id, source_document_id=source.source_document_id,
        route='authority', raw_text='Controlled single-occurrence replay, no institutional recurrence: '
        + ' '.join((*dates, specification['timezone'], source.timetable_id)),
        locator='Frozen controlled scenario and timetable scope')
    return graph.model_copy(update={'evidence': (*graph.evidence, span)}), span, dates


def bind_occurrence(event, authority, dates, timezone):
    revision = event.revision
    content = revision.content
    if (content.day_of_week is None or content.date or content.source_timezone or content.recurrence
            or content.teaching_weeks or content.excluded_weeks or content.end_day_offset
            or content.cohort_id or not event.identity.timetable_id):
        return event
    observations = {o.field_name: o for o in revision.observations}
    values = {'date': dates[content.day_of_week-1], 'source_timezone': timezone, 'cohort_id': event.identity.timetable_id}
    states = {**{name:'PRESENT' for name in values},
              **{name:'NOT_APPLICABLE' for name in ('recurrence','teaching_weeks','excluded_weeks')}}
    # Never overwrite an observed or ambiguous source value, including recurrence.
    if any(observations[name].state != 'MISSING' for name in states):
        return event
    for name, state in states.items():
        observations[name] = FieldObservation(field_name=name,state=state,origin='authority',
            evidence_ids=(authority.evidence_id,),justification='Applies only to the approved single-occurrence scenario.')
    revised = EventRevision.model_validate({**revision.model_dump(), 'observations':tuple(observations.values()),
        'content':EventContent.model_validate({**content.model_dump(),**values})})
    return event.model_copy(update={'revision':revised})


def controlled_conflicts(events, groups, findings):
    """Resolve only unknown C01 decisions using bound cohort and occurrence dates."""
    by_group = {groups[e.candidate_id]:e for e in events}
    results = []
    for item in findings:
        if item.rule_id != 'C01' or item.passed is not None or len(item.group_ids) != 2:
            results.append(item)
            continue
        left, right = (by_group.get(g) for g in item.group_ids)
        if not left or not right:
            results.append(item)
            continue
        a,b = left.revision.content,right.revision.content
        if not (a.date and b.date and a.cohort_id and b.cohort_id and a.source_timezone == b.source_timezone
                and a.source_timezone and not a.end_day_offset and not b.end_day_offset
                and a.start_time and a.end_time and b.start_time and b.end_time):
            results.append(item)
            continue
        overlap = (a.cohort_id == b.cohort_id and a.date == b.date
                   and max(a.start_time,b.start_time) < min(a.end_time,b.end_time))
        ids = {i for event in (left,right) for o in event.revision.observations if o.field_name=='date' for i in o.evidence_ids}
        results.append(Finding(rule_id='C01',severity='HARD',passed=not overlap,group_ids=item.group_ids,
            evidence_ids=tuple(sorted(set(item.evidence_ids)|ids)),
            reason='Controlled same-cohort dated intervals overlap' if overlap else 'No overlap in the controlled dated occurrence scope'))
    return tuple(results)
