"""Compare chronological and day-diversified shortlists on verified development inputs."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
import os
from pathlib import Path
import sys
from time import monotonic
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.analysis.batched_ranking import BatchedRankingProvider
from backend.analysis.grounded import provider_input, validate_output
from backend.analysis.models import AnalysisInput
from backend.analysis.research_ranking import ranked_options
from backend.analysis.service import analyze
from backend.models.evidence import EvidenceSpan, SourceDocument
from backend.models.event import CanonicalEvent, CanonicalTimetable, EventIdentity, EventRevision
from backend.reconstruction.models import digest
from backend.research.recommendation_candidates import diversified_provider_input
from tools.rq23_development_inputs import DEVELOPMENT_CATALOG, DEV, ROOT, read, ref, save, sha, spring_inputs
from tools.spring2026_r005 import TeamReferenceAuthority


OUTPUT = ROOT / 'outputs/RQ_Development_20261201'
DETAIL = ROOT / 'data/private_review/RQ_Development_20261201/rq4'
MODEL_BINDING = ROOT / 'outputs/Advanced_Research_Development_20261130/model_binding.json'


def make_request(frame, references, inventory):
    """Create a controlled-week input from the D2 development inventory and Gold."""
    week = frame['controlled_occurrence']
    monday, sunday = map(date.fromisoformat, week['week'])
    zone = ZoneInfo(week['timezone'])
    cohort = frame['scope']['timetable_id']
    document, = {item['source_document_id'] for item in references}
    source = SourceDocument(
        source_document_id=document, content_sha256=inventory['source_sha256'],
        route='native_pdf', content_hash_basis='original_bytes', media_type='application/pdf',
        source_family_id='comsats-lahore-spring2026', timetable_id=cohort,
    )
    authority = EvidenceSpan(
        evidence_id='development-controlled-week',
        source_document_id=document, route='authority',
        raw_text=f'Development single occurrence week {monday} to {sunday} in {week["timezone"]}',
    )
    events = []
    for row in references:
        revision = EventRevision.model_validate(row['label']['revision'])
        weekday = revision.content.day_of_week
        if not weekday or revision.content.date or revision.content.recurrence:
            raise ValueError('DEVELOPMENT_SCENARIO_CANNOT_REPLACE_SOURCE_DATES')
        overrides = {'date': monday + timedelta(days=weekday - 1),
                     'source_timezone': week['timezone'], 'cohort_id': cohort}
        content = {**revision.content.model_dump(), **overrides}
        observations = []
        for item in revision.observations:
            value = getattr(revision.content, item.field_name)
            if item.field_name in overrides and value is None:
                item = item.model_copy(update={
                    'state': 'PRESENT', 'origin': 'authority', 'evidence_ids': (authority.evidence_id,),
                    'justification': 'Controlled development scope only.',
                })
            elif item.field_name in overrides and value != overrides[item.field_name]:
                raise ValueError('DEVELOPMENT_SCENARIO_CONFLICTS_WITH_SOURCE')
            observations.append(item)
        revised = EventRevision.model_validate({
            **revision.model_dump(), 'content': content, 'observations': observations,
            'method_id': 'controlled-development-reference-v1',
            'revision_id': uuid5(NAMESPACE_URL, f'development:{revision.revision_id}:{monday}'),
            'version': revision.version + 1, 'previous_revision_id': revision.revision_id,
        })
        events.append(CanonicalEvent(
            candidate_id=row['reference_event_id'],
            identity=EventIdentity(event_id=uuid5(NAMESPACE_URL, row['reference_event_id'])),
            revision=revised, extraction_status='EXTRACTED',
        ))
    evidence = tuple(EvidenceSpan.model_validate(span) for span in inventory['evidence'])
    page = frame['scope']['page_id']
    return AnalysisInput(
        event_set_id='development-' + page, profile='m7-development-v1',
        packet=CanonicalTimetable(source=source, evidence=(*evidence, authority), events=tuple(events)),
        scope={'scope_id': page, 'timetable_id': cohort, 'cohort_id': cohort,
               'start': monday, 'end': sunday, 'timezone': week['timezone']},
        context={'timezone_evidence_ids': [authority.evidence_id]},
        declared_kind='HUMAN_REVIEWED_APPLICATION', long_block_minutes=180,
        availability=[{'start': datetime.combine(monday + timedelta(days=day), time(8), zone),
                       'end': datetime.combine(monday + timedelta(days=day), time(18), zone)}
                      for day in range(5)],
    )


def run_condition(provider, request, payload, best_windows):
    if provider.execution_location != 'LOCAL':
        raise ValueError('UNAPPROVED_EXTERNAL_PROVIDER')
    before = monotonic()
    try:
        raw = provider.complete_sync(payload)
        checked = validate_output(raw, payload)
    except (RuntimeError, ValueError, TimeoutError) as error:
        return {'status': 'FAILED', 'error': type(error).__name__,
                'delivery': False, 'optimal_in_full_list': False, 'seconds': monotonic() - before}
    zone = ZoneInfo(request.scope.timezone)
    chosen = [(row['start'], row['end']) for row in checked['recommendations']]
    source_busy = [
        (datetime.combine(e.revision.content.date, time.fromisoformat(e.revision.content.start_time), zone),
         datetime.combine(e.revision.content.date, time.fromisoformat(e.revision.content.end_time), zone))
        for e in request.packet.events
    ]
    buffer = timedelta(minutes=payload['buffer_minutes'])
    unsafe = sum(any(max(datetime.fromisoformat(a), c - buffer) < min(datetime.fromisoformat(b), d + buffer)
                     for c, d in source_busy) for a, b in chosen)
    claim_count = next(row['value'] for row in checked['claims'] if row['type'] == 'normalized_session_count')
    return {
        'status': 'VALIDATED', 'delivery': bool(chosen), 'checked_output': checked,
        'optimal_in_full_list': bool(chosen) and all(pair in best_windows for pair in chosen),
        'source_overlap_count': unsafe,
        'reference_session_count_matches': claim_count == len(request.packet.events),
        'facts_copied_unchanged': digest(checked['claims']) == digest(payload['facts']),
        'seconds': monotonic() - before,
    }


def main():
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    frames, _, _ = spring_inputs()
    development = {row['page_id'] for row in read(DEVELOPMENT_CATALOG)['pages']
                   if row['partition'] == 'development'}
    gold_path = DEV / 'gold_manifest.json'
    by_page = defaultdict(list)
    for row in read(gold_path)['events']:
        if row['page_id'] not in development or row['status'] != 'MANUALLY_VERIFIED_REFERENCE':
            raise ValueError('NON_DEVELOPMENT_OR_UNVERIFIED_REFERENCE')
        by_page[row['page_id']].append(row)
    inventory = {row['page_id']: row for row in read(DEV / 'source_inventory.json')}
    if set(by_page) != set(inventory) or set(by_page) != {f.stem for f in frames}:
        raise ValueError('DEVELOPMENT_REFERENCE_SCOPE_CHANGED')

    requests = []
    for path in frames:
        frame = read(path)
        if frame['partition'] != 'development':
            raise ValueError('PROTECTED_PARTITION')
        request = make_request(frame, by_page[path.stem], inventory[path.stem])
        result = analyze(request, TeamReferenceAuthority(request, ref(gold_path)))
        if not result['completeness']['trusted_complete']:
            print(path.stem, 'incomplete', result['completeness']['reason_codes'], flush=True)
        requests.append((path.stem, request, result))
    model = read(MODEL_BINDING)
    for file in model['files']:
        if sha(Path(model['path']) / file['name']) != file['sha256']:
            raise ValueError('LOCAL_MODEL_BINDING_CHANGED')

    protocol = OUTPUT / 'rq4_window_protocol.json'
    save(protocol, {
        'scope': '20_D2_VERIFIED_DEVELOPMENT_PAGES_ONLY',
        'conditions': ['chronological_prefix', 'day_diversified'],
        'shared': 'Exact scoped D2 reference, existing arithmetic, candidate cap, model, prompt, post-check and fallback contract.',
        'sources': [ref(p) for p in (*frames, DEVELOPMENT_CATALOG, gold_path, DEV / 'source_inventory.json',
                                    MODEL_BINDING, Path(__file__),
                                    ROOT / 'backend/research/recommendation_candidates.py',
                                    ROOT / 'backend/analysis/batched_ranking.py',
                                    ROOT / 'backend/analysis/service.py',
                                    ROOT / 'backend/analysis/grounded.py')],
        'human_ratings': 0, 'formal_release': False,
    })
    provider = BatchedRankingProvider(model['path'])
    before = monotonic()
    provider.load()
    cold_seconds = monotonic() - before
    summary = []
    for page, request, result in requests:
        if not result['completeness']['trusted_complete']:
            summary.append({'page': page, 'eligible': False, 'reasons': result['completeness']['reason_codes']})
            continue
        prior = provider_input(request, result)
        next_payload = diversified_provider_input(request, result)
        if {k: v for k, v in prior.items() if k != 'allowed_windows'} != {
            k: v for k, v in next_payload.items() if k != 'allowed_windows'
        }:
            raise ValueError('PROVIDER_CONTEXT_CHANGED')
        all_windows = [{'window_id': f'W{index}', **row['window']} for index, row in enumerate(
            r for r in result['recommendations'] if r['type'] == 'OPTIONAL_STUDY_WINDOW')]
        options = [
            option for start in range(0, len(all_windows), 12)
            for option in ranked_options({**prior, 'allowed_windows': all_windows[start:start + 12]})
        ]
        minimum = min((w['scheduled_minutes'] for w in options), default=None)
        best = {(w['start'], w['end']) for w in options if w['scheduled_minutes'] == minimum}
        row = {'page': page, 'eligible': True, 'full_safe_list': len(all_windows),
               'analysis_cap_reached': result['window_status'] == 'OUTPUT_CAP_REACHED'}
        details = {}
        for label, payload in [('chronological_prefix', prior), ('day_diversified', next_payload)]:
            options = payload['allowed_windows']
            result_row = (run_condition(provider, request, payload, best) if options else
                          {'status': 'LOCAL_NO_WINDOW', 'delivery': False, 'optimal_in_full_list': False,
                           'source_overlap_count': 0, 'seconds': 0})
            details[label] = {'payload': payload, **result_row}
            row[label] = {
                **{k: v for k, v in result_row.items() if k != 'checked_output'},
                'shortlist_days': len({datetime.fromisoformat(w['start']).astimezone(
                    ZoneInfo(request.scope.timezone)).date() for w in options}),
                'global_best_present': any((w['start'], w['end']) in best for w in options),
            }
        save(DETAIL / f'{page}.json', details)
        summary.append(row)
        print(page, row['chronological_prefix']['status'], row['day_diversified']['status'], flush=True)
    save(OUTPUT / 'rq4_window_results.json', {
        'scope': 'DEVELOPMENT_ONLY', 'formal_release': False, 'protocol': ref(protocol),
        'cold_seconds': cold_seconds, 'human_ratings': 0, 'independent_claim_judgements': 0,
        'external_calls': 0, 'schedules': summary,
    })


if __name__ == '__main__':
    main()
