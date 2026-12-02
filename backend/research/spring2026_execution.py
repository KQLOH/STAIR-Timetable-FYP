"""Production decoding and a disposable, authority-free PRE-02 replay."""
from collections import Counter
from fractions import Fraction
from types import SimpleNamespace

from backend.calendar.mapping import map_event
from backend.calendar.eligibility import assess as calendar_assess
from backend.calendar.models import CalendarContext, CalendarError, CalendarInput, Entry, Eligibility, Snapshot
from backend.calendar.planning import _plan_operations
from backend.models.event import CanonicalTimetable, EventIdentity, FieldObservation, stable_session_key, FieldState
from backend.reconstruction.candidates import build_graph
from backend.reconstruction.decoder import decode
from backend.reconstruction.models import Context, Finding, Graph, Settings, development_settings, digest
from backend.research.spring2026_controlled_occurrence import attach_scenario, bind_occurrence, controlled_conflicts, contextualize_graph
from uuid import NAMESPACE_URL, uuid5
from backend.review.policy import assess_event
from backend.review.registration import FrozenSpring2026Features, routing_facts
from backend.review.selection import FrozenConfiguration, TAU_GRID
from backend.review.source_routing import source_conflicts

PARAMETERS = ('wX', 'wR', 'wC', 'omission_cost', 'P01_weight', 'P02_weight', 'wP')


def grid_entry(axes, policy):
    wx, wr, wc, omission, p01, p02, _ = axes
    runtime = policy['settings']
    settings = development_settings(**{**runtime, 'base_weights': dict(extraction=wx, relations=wr, completeness=wc),
                                    'omission_cost_units': omission, 'soft_weights': {'P01': p01, 'P02': p02}})
    config = FrozenConfiguration(profile=settings.profile_id, provider_id=FrozenSpring2026Features.provider_id,
        settings_digest=digest(settings.model_dump(mode='json')), artifacts=policy['artifacts'],
        parameters=dict(zip(PARAMETERS, (n/10000 for n in axes), strict=True)), parameter_order=PARAMETERS,
        weights=(wx, wr, wc), penalty_weight=1, required_accept_fields=policy['required_accept_fields'])
    return settings, config


def project_event(event, scope, gold_fields):
    values = event.revision.content.model_dump(mode='json')
    fields = {key: (values['course_code'] or values['course_name'] if field == 'course_identity' else values[field])
              for key, field in gold_fields.items()}
    return {'id': event.candidate_id, 'scope': scope, 'fields': {key: value for key, value in fields.items() if value is not None}}


def bind_source_authority(event, record, graph):
    if not record:
        return event
    authority_ids = set(record['identity_evidence_ids'])
    evidence = {span.evidence_id: span for span in graph.evidence}
    def resolves(ids):
        return tuple(graph.capture_aliases.get(i, i) for i in ids)
    refs = resolves(sorted(authority_ids))
    if not refs or set(refs) - evidence.keys() or not graph.source.source_family_id or not graph.source.timetable_id:
        raise ValueError('Cannot bind an unevidenced source session identity')
    if not all(evidence[i].route == 'authority' for i in refs):
        raise ValueError('Source session identity needs separately frozen authority evidence')
    source_id = record['source_session_id']
    identity = EventIdentity(event_id=event.identity.event_id, status='CONFIRMED',
        source_family_id=graph.source.source_family_id, timetable_id=graph.source.timetable_id,
        stable_source_session_id=source_id,
        stable_key=stable_session_key(graph.source.source_family_id, graph.source.timetable_id, source_id), evidence_ids=refs)
    changes = {obs.field_name: obs for obs in event.revision.observations}
    for field, data in record.get('applicability', {}).items():
        previous = changes[field]
        if data['state'] not in {'SOURCE_ABSENT', 'NOT_APPLICABLE'} or previous.state != 'MISSING':
            raise ValueError('Source applicability must never replace an observed field')
        ids = resolves(data['evidence_ids'])
        if not ids or set(ids) - evidence.keys() or not any(evidence[i].route == 'authority' for i in ids):
            raise ValueError('Source applicability lacks direct authority evidence')
        changes[field] = FieldObservation(field_name=field, **{**data, 'evidence_ids': ids, 'origin': 'authority'})
    revision = event.revision.model_copy(update={'observations': tuple(changes.values())})
    return event.model_copy(update={'identity': identity, 'revision': revision})


def graph_for_frame(frame, settings):
    packet = CanonicalTimetable.model_validate(frame['packet'])
    context = Context.model_validate(frame.get('context', {}))
    if 'sealed_stacked_graph' in frame:
        base = frame['sealed_stacked_graph']
        graph = (Graph.model_validate(base) if isinstance(base, dict) else base).model_copy(
            update={'settings_digest': digest(settings.model_dump(mode='json'))})
    else:
        graph = build_graph(packet, settings, context)
    if frame.get('observed_alternatives'):
        from backend.research.evidence_alternatives import add_observed_alternatives
        graph=add_observed_alternatives(graph,frame['observed_alternatives'])
    if frame.get('controlled_occurrence'):
        graph = contextualize_graph(graph, frame['controlled_occurrence'])
    return graph


def finalize_revision(event):
    """Bind the final observed content and applicability to a fresh identity."""
    body = event.revision.model_dump(mode='json', exclude={'revision_id'})
    return event.model_copy(update={'revision': event.revision.model_copy(update={
        'revision_id': uuid5(NAMESPACE_URL, 'source-bound-revision-v2:'+digest(body))})})


def decode_page(frame, settings: Settings, configuration, gold_fields, *, include_predecision=False):
    graph = graph_for_frame(frame, settings)
    result = decode(graph, settings, 'constrained', include_candidate_groups=True)
    output = result['canonical_output']
    metadata = {}
    if include_predecision:
        metadata['predecision'] = {
            'group_ids': tuple(group.group_id for group in graph.groups),
            'candidate_groups': result['execution_metadata'].get('candidate_groups', {}),
            'group_status': {group_id: component['status'] for component in (output or {}).get('components', ())
                             for group_id in component['group_ids']},
            'graph_digest': digest(graph.model_dump(mode='json')),
        }
    if output is None:
        bundle = (CalendarInput(packet=CanonicalTimetable(source=graph.source), reconstruction_status=result['status'])
                  if include_predecision else None)
        return {'predictions': [], 'routing': [], 'events': (), 'bundle': bundle, 'status': result['status'], **metadata}
    decoded = CanonicalTimetable.model_validate(output['packet'])
    provider = FrozenSpring2026Features(settings)
    provider.validate_configuration(configuration)
    groups = result['execution_metadata']['candidate_groups']
    if set(frame.get('authority_by_group', {})) - {group.group_id for group in graph.groups}:
        raise ValueError('Lineage points outside the frozen source graph')
    run = SimpleNamespace(candidate_groups=groups.items(), search_status=output['status'], decoder_mode='constrained',
                          component_statuses=[(group, c['status']) for c in output['components'] for group in c['group_ids']],
                          unresolved_ids=tuple(e['candidate_id'] for e in output['unresolved_candidates']),
                          profile=settings.profile_id, input_digest=frame.get('_frame_digest') or digest(frame),
                          reconstruction_digest=result['canonical_digest'],
                          base_score_digest=output['base_score_digest'], graph=lambda: graph, original_json='{}')
    findings = tuple(Finding.model_validate(f) for f in output['findings'])
    conflicts = source_conflicts(graph)
    events = tuple(bind_source_authority(event, frame.get('authority_by_group', {}).get(groups[event.candidate_id]), graph)
                   for event in decoded.events)
    scenario = frame.get('controlled_occurrence')
    timezone_ids = graph.context.timezone_authority_ids
    if scenario:
        # Scenario context has already participated in search and validation.
        # Only source-proven absent recurrence fields remain to be bound.
        authority = next(s for s in graph.evidence if s.evidence_id == 'controlled-week:'+graph.source.timetable_id)
        updated = []
        for event in events:
            observations = tuple(o.model_copy(update={'state':FieldState.NOT_APPLICABLE, 'origin':'authority',
                'evidence_ids':(authority.evidence_id,), 'justification':'Approved single-occurrence controlled scenario.'})
                if o.field_name in {'recurrence','teaching_weeks','excluded_weeks'} and o.state == 'MISSING' else o
                for o in event.revision.observations)
            updated.append(event.model_copy(update={'revision':event.revision.model_copy(update={'observations':observations})}))
        events = tuple(updated)
    events = tuple(finalize_revision(event) for event in events)
    # Preserve real rule results, binding assessment to the final revision.
    # Source-absence binding changes no selected field values or constraints.
    events = tuple(event.model_copy(update={'validation':event.validation.model_copy(
        update={'revision_id':event.revision.revision_id})}) for event in events)
    routing = []
    for original, event in zip(decoded.events, events, strict=True):
        base = assess_event(run, event, findings, source_graph=graph, source_findings=conflicts)
        features = None
        def feature_provider(*_):
            nonlocal features
            values = provider(run, original, graph.evidence, findings)
            features = values.model_copy(update={'revision_digest': digest(event.revision.model_dump(mode='json'))}) if values else None
            return features
        valid, accept, review, score = routing_facts(run, event, findings, base, configuration, feature_provider,
                                                    graph=graph, source=graph.source, refs=graph.evidence)
        routing.append({'ledger_id': event.candidate_id, 'revision_digest': digest(event.revision.model_dump(mode='json')),
                        'score': float(score) if score is not None else None, 'gate_passed': valid,
                        'hard_violation': any(f.severity == 'HARD' and f.passed is False for f in base.findings),
                        'review_eligible': review, 'unresolved_soft_issue': not accept})
        if frame.get('additional_evidence_gate'):
            from backend.research.evidence_alternatives import evidence_routing
            check=evidence_routing(event,configuration.required_accept_fields)
            routing[-1]['additional_evidence_check']=check
            if not check['additional_gate_passed']:
                routing[-1]['gate_passed']=False
                routing[-1]['unresolved_soft_issue']=True
        if scenario:
            routing[-1].update(
                feature_indices=None if features is None else features.model_dump(exclude={'revision_digest'}),
                missing_accept_fields=sorted(o.field_name for o in event.revision.observations
                    if o.field_name in configuration.required_accept_fields and o.state == 'MISSING'),
                source_reason_codes=list(base.source_routing.reason_codes))
    extra = CalendarContext.model_validate(frame.get('calendar_context', {}))
    aliases = graph.capture_aliases
    def remap(ids):
        return tuple(aliases.get(k, k) for k in ids)
    extra = extra.model_copy(update={'timezone_evidence_ids': timezone_ids, 'term': graph.context.term,
        'exception_evidence_ids': remap(extra.exception_evidence_ids),
        'weeks': tuple(w.model_copy(update={'evidence_ids': remap(w.evidence_ids)}) for w in extra.weeks),
        'lineage': tuple(l.model_copy(update={'evidence_ids': remap(l.evidence_ids)}) for l in extra.lineage)})
    bundle = CalendarInput(packet=decoded.model_copy(update={'events': events, 'evidence': graph.evidence}),
                           reconstruction_status=output['status'], context=extra)
    return {'predictions': [project_event(event, frame['scope'], gold_fields) for event in decoded.events],
            'routing': routing, 'events': tuple(events), 'bundle': bundle, 'status': output['status'], **metadata}


def payload_digest(payload):
    from datetime import timezone

    values = payload.model_dump(mode='json')
    for key in ('candidate_id', 'revision_id', 'revision_digest', 'mapping_evidence', 'source_document_id', 'source_content_sha256'):
        values.pop(key)
    # The oracle serializes instants in UTC. Compare instants rather than offsets.
    values['occurrences'] = [item.model_copy(update={
        'start': item.start.astimezone(timezone.utc), 'end': item.end.astimezone(timezone.utc),
    }).model_dump(mode='json') for item in payload.occurrences]
    return digest(values)


def calendar_page(decoded, initial_entries, tau):
    """Plan and apply only to ephemeral memory. No registry, approvals or remote calls."""
    entries = {entry.entry_id: entry for entry in initial_entries}
    if decoded['bundle'] is None:
        return entries, {'ABORTED': 1}
    eligible = []
    for event, route in zip(decoded['events'], decoded['routing'], strict=True):
        qualification = calendar_assess(decoded['bundle'], event, test_authorized=True)
        payload, reason = None, 'THRESHOLD_OR_SOURCE_GATE'
        if (route['gate_passed'] and not route['unresolved_soft_issue'] and route['score'] is not None
                and Fraction(str(route['score'])) >= Fraction(str(tau))):
            try:
                payload = qualification.payload if qualification.sandbox_write_permitted else None
                if not payload: reason = '|'.join(qualification.reason_codes)
            except CalendarError as exc:
                reason = exc.code
        eligible.append(Eligibility(candidate_id=event.candidate_id, revision_id=event.revision.revision_id,
            revision_digest=route['revision_digest'], status='TEST_ELIGIBLE' if payload else 'BLOCKED',
            sandbox_write_permitted=payload is not None, authority_kind='ISOLATED_SYNTHETIC_TEST' if payload else 'APPLICATION_BLOCKED',
            payload=payload, reason_codes=() if payload else (reason,)))
    plan = _plan_operations(decoded['bundle'], Snapshot(sandbox_id='test:pre02-memory', scope='TEST_ONLY',
                            calendar_version=0, entries=initial_entries), tuple(eligible))
    for op in plan.operations:
        if op.action in {'CREATE', 'UPDATE'}:
            entries[op.entry_id] = Entry(entry_id=op.entry_id, payload=op.after)
    return entries, dict(Counter(op.action for op in plan.operations))


def run_configuration(frames, oracle, settings, configuration, gold_fields, oracle_digest):
    frame_ids = [frame['scope']['page_id'] for frame in frames]
    if len(set(frame_ids)) != len(frame_ids):
        raise ValueError('Duplicate development page input')
    by_page = {page: [r for r in oracle['rows'] if r['page_id'] == page] for page in frame_ids}
    if any(not rows for rows in by_page.values()) or sum(map(len, by_page.values())) != len(oracle['rows']):
        raise ValueError('Independent oracle must cover each development page with no out-of-frame rows')
    captures = {tau: {'tau': tau, 'oracle_digest': oracle_digest, 'rows': [], 'operations': Counter()} for tau in TAU_GRID}
    predictions, routing, failures = [], [], []
    for frame in frames:
        page = frame['scope']['page_id']
        decoded = decode_page(frame, settings, configuration, gold_fields)
        predictions.extend(decoded['predictions'])
        routing.extend(decoded['routing'])
        if decoded['status'] != 'COMPLETE_FINITE_SEARCH':
            failures.append({'page_id': page, 'status': decoded['status']})
        initial = tuple(Entry.model_validate(entry) for entry in oracle['initial_snapshots'][page])
        targets = by_page[page]
        def state(entries, target):
            key = target.get('stable_key')
            return {e.entry_id: payload_digest(e.payload) for e in entries if e.payload.stable_key == key}
        keys = {r.get('stable_key') for r in targets if r.get('stable_key')}
        remainder = [r for r in targets if r.get('stable_key') is None]
        if len(keys) + len(remainder) != len(targets) or len(remainder) != 1 or remainder[0]['target'] != 'NO_ACTION':
            raise ValueError('Oracle needs non-overlapping stable identities and one no-action remainder per page')
        def observed(entries, row):
            if row['stable_key'] is None:
                return {e.entry_id: payload_digest(e.payload) for e in entries if e.payload.stable_key not in keys}
            return state(entries, row)
        if any(observed(initial, row) != row['initial_entries'] for row in targets):
            raise ValueError('Local initial state differs from independent oracle')
        cached = {}
        for tau, capture in captures.items():
            intent = tuple(r['ledger_id'] for r in decoded['routing'] if r['gate_passed'] and not r['unresolved_soft_issue']
                           and r['score'] is not None and Fraction(str(r['score'])) >= Fraction(str(tau)))
            if intent not in cached:
                cached[intent] = calendar_page(decoded, initial, tau)
            entries, dispositions = cached[intent]
            capture['operations'].update(dispositions)
            capture['rows'].extend({'row_id': row['row_id'], 'initial_state_digest': digest(row['initial_entries']),
                                    'reconciliation': 'CONFIRMED', 'observed_entries': observed(entries.values(), row)}
                                   for row in targets)
    return {'predictions': predictions, 'routing_rows': routing, 'observed_calendar_by_tau': list(captures.values()),
            'failures': failures}


def run_checkpoint(directory, key, frames, oracle, settings, configuration, gold_fields, oracle_digest):
    """Resume exact cases only. Publish after a complete, validated JSON write."""
    import json
    import os
    from uuid import uuid4

    identity = digest([key, configuration.checksum()])
    target = directory / f'{identity}.json'
    if target.exists():
        record = json.loads(target.read_bytes())
        body = record['result']
        if record['identity'] != identity or record['checksum'] != digest(body):
            raise ValueError('Configuration checkpoint is inconsistent')
        return body, True
    body = run_configuration(frames, oracle, settings, configuration, gold_fields, oracle_digest)
    temporary = directory / f'{identity}.{uuid4().hex}.tmp'
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump({'identity': identity, 'checksum': digest(body), 'result': body}, stream, ensure_ascii=False, allow_nan=False)
    os.replace(temporary, target)
    return body, False
