"""Execute the real PRE-02 loop on an invented fixture, never on reserve data."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import json
from collections import Counter
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models.evidence import SourceDocument, EvidenceSpan
from backend.models.event import CanonicalTimetable, stable_session_key
from backend.reconstruction.candidates import build_graph
from backend.reconstruction.models import Context, digest
from backend.research.integrity import file_sha256
from backend.research.spring2026_execution import grid_entry, run_checkpoint, run_configuration
from backend.research.spring2026_pre02 import assemble_candidate, documented_axes, score_final_states
from backend.research.workflow import REGISTERED_CONDITIONAL_FIELDS
from backend.review.selection import DevelopmentInput, REQUIRED_ARTIFACTS, select_development

FIELDS = {'course_identity': 'course_identity', 'day': 'day_of_week', 'date': 'date',
          'start_time': 'start_time', 'end_time': 'end_time', 'location': 'location', 'lecturer': 'lecturer'}
MANDATORY = tuple(key for key in FIELDS if key not in {'location', 'lecturer'})
CONDITIONAL = ('location', 'lecturer')


def fixture():
    scope = {'page_id': 'synthetic-1', 'timetable_id': 'syn-table'}
    text = 'SYN101 Monday 2026-01-05 09:00-10:00 Lecture Room: A1 Timezone: Etc/UTC'
    source = SourceDocument(source_document_id='synthetic:pre02-fixture', content_sha256=digest(text), route='text',
        media_type='text/plain', source_family_id='syn-family', timetable_id='syn-table', content_hash_basis='decoded_text_utf8')
    span = EvidenceSpan(evidence_id='s', source_document_id=source.source_document_id, route='text',
                        raw_text=text, page=1, confidence=1)
    authority = span.model_copy(update={'evidence_id': 'a', 'route': 'authority', 'confidence': None,
        'raw_text': 'Invented fixture authority: Etc/UTC, one dated session, no recurrence, section, lecturer or teaching weeks.'})
    packet = CanonicalTimetable(source=source, evidence=(span, authority))
    context = Context(timezone_authority_ids=('a',))
    policy = {'settings': {'route_support_tables': {'text': [(0, 0), (10000, 10000)]},
                           'provenance_min_support_units': 5000, 'typical_relation_min_units': 5000},
              'artifacts': {key: digest(['synthetic-fixture', key]) for key in REQUIRED_ARTIFACTS},
              'required_accept_fields': sorted(REGISTERED_CONDITIONAL_FIELDS | {'start_time', 'end_time', 'source_timezone'})}
    settings, _ = grid_entry((0, 0, 10000, 1000, 500, 500, 10000), policy)
    group, = build_graph(packet, settings, context).groups
    absent = {field: {'state': 'NOT_APPLICABLE' if field != 'lecturer' else 'SOURCE_ABSENT',
                      'evidence_ids': ['a'], 'justification': 'Explicitly stated in the invented source authority.'}
              for field in ('recurrence', 'teaching_weeks', 'excluded_weeks', 'lecturer', 'section')}
    frames = [{'scope': scope, 'packet': packet.model_dump(mode='json'), 'context': context.model_dump(mode='json'),
               'authority_by_group': {group.group_id: {'identity_evidence_ids': ['a'], 'source_session_id': 'syn-session',
                                                      'applicability': absent}}}]
    # Independent expected values are authored against the invented source text.
    stable = stable_session_key('syn-family', 'syn-table', 'syn-session')
    entry = 'local-' + digest({'target': 'test:pre02-memory', 'stable_key': stable})
    expected = {'schema_version': 'm6-local-v1', 'stable_key': stable, 'source_family_id': 'syn-family',
                'timetable_id': 'syn-table', 'source_session_id': 'syn-session', 'title': 'SYN101 · Lecture',
                'source_timezone': 'Etc/UTC', 'location': 'A1', 'course_code': 'SYN101', 'course_name': None,
                'session_type': 'Lecture', 'section': None, 'cohort_id': None, 'recurrence': None, 'lecturer': None,
                'location_detail': None, 'source_class_status': None, 'teaching_weeks': None, 'excluded_weeks': None,
                'occurrences': [{'source_local_date': '2026-01-05', 'start': '2026-01-05T09:00:00Z', 'end': '2026-01-05T10:00:00Z'}],
                'excluded_dates': []}
    oracle = {'initial_snapshots': {'synthetic-1': []}, 'rows': [
        {'row_id': 'expected-event', 'page_id': 'synthetic-1', 'stable_key': stable, 'target': 'EVENT',
         'initial_entries': {}, 'expected_entries': {entry: digest(expected)}},
        {'row_id': 'no-extra-events', 'page_id': 'synthetic-1', 'stable_key': None, 'target': 'NO_ACTION',
         'initial_entries': {}, 'expected_entries': {}}]}
    gold = {'course_identity': 'SYN101', 'day': 1, 'date': '2026-01-05', 'start_time': '09:00',
            'end_time': '10:00', 'location': 'A1', 'lecturer': None}
    references = [{'id': 'independent-synthetic-reference', 'scope': scope,
                   'fields': {key: {'state': 'PRESENT' if value is not None else 'SOURCE_ABSENT', 'value': value}
                              for key, value in gold.items()}}]
    return frames, oracle, references, {'synthetic-1': source.content_sha256}, policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matcher', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--full-grid', action='store_true')
    parser.add_argument('--parallel-check', action='store_true', help='Exercise the Windows spawn/checkpoint workers')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('strict_fyp_matcher', args.matcher)
    matcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(matcher)
    started = perf_counter()
    frames, oracle, references, page_scope, policy = fixture()
    oracle_sha = digest(oracle)
    scope = {row['row_id']: row['page_id'] for row in oracle['rows']}
    cases, raw_examples, transitions = [], [], Counter()
    axes = sorted(documented_axes()) if args.full_grid else [(0, 0, 10000, 1000, 500, 500, 10000),
                                                              (10000, 0, 0, 4000, 1500, 1500, 10000)]
    for index, axis in enumerate(axes):
        settings, configuration = grid_entry(axis, policy)
        raw = run_configuration(frames, oracle, settings, configuration, FIELDS, oracle_sha)
        states = score_final_states(oracle, raw['observed_calendar_by_tau'], oracle_sha)
        candidate, metrics = assemble_candidate(configuration, page_scope=page_scope, reference_digest=digest(references),
            predictions=raw['predictions'], references=references, routing_rows=raw['routing_rows'],
            final_state_by_tau=states, oracle_digest=oracle_sha, evaluate=matcher.evaluate,
            mandatory=MANDATORY, conditional=CONDITIONAL, calendar_row_scope=scope)
        cases.append(candidate)
        transitions.update(op for step in raw['observed_calendar_by_tau'] for op, count in step['operations'].items() for _ in range(count))
        if index in {0, len(axes)-1}:
            raw_examples.append({'axes': axis, 'raw': raw, 'metrics': metrics, 'observed_harm_by_threshold': states})
        if index and index % 1000 == 0:
            print(f'{index}/{len(axes)} synthetic configurations replayed', flush=True)
    selected = select_development(DevelopmentInput(origin='SYNTHETIC', partition='development',
        pre01_artifact_digest=digest('synthetic-only'), candidates=tuple(cases)))
    # Demonstrate a cold pass and an identical checkpoint read.
    settings, config = grid_entry(axes[0], policy)
    with TemporaryDirectory(prefix='stair-pre02-smoke-') as temporary:
        path = Path(temporary)
        first, cold = run_checkpoint(path, 'smoke-test', frames, oracle, settings, config, FIELDS, oracle_sha)
        resumed, warm = run_checkpoint(path, 'smoke-test', frames, oracle, settings, config, FIELDS, oracle_sha)
        assert not cold and warm and first == resumed
        if args.parallel_check:
            from tools.spring2026_evaluation import _execute_axis, _init_grid_worker
            with ProcessPoolExecutor(max_workers=2, initializer=_init_grid_worker,
                                     initargs=(path,'parallel-check',frames,oracle,FIELDS,oracle_sha,policy)) as pool:
                worker_results = list(pool.map(_execute_axis, (axes[0], axes[-1])))
            assert [raw for _, raw, _ in worker_results] == [example['raw'] for example in raw_examples]
    output = {'scope': 'SYNTHETIC SOFTWARE SMOKE ONLY', 'configurations_executed': len(cases),
        'threshold_points_executed': len(cases)*10, 'calendar_dispositions': transitions,
        'matcher_sha256': file_sha256(args.matcher), 'checkpoint_round_trip': True, 'parallel_check': args.parallel_check, 'selected': selected,
        'raw_examples': raw_examples, 'seconds': perf_counter()-started, 'formal_data_accessed': False}
    with args.out.open('x', encoding='utf-8') as file:
        json.dump(output, file, indent=2)
    print(json.dumps({key: output[key] for key in ('configurations_executed', 'threshold_points_executed', 'calendar_dispositions', 'seconds')}), flush=True)
    if selected['status'] != 'SELECTED_NON_THRESHOLD_CONFIGURATION' or not transitions['CREATE']:
        raise SystemExit('Smoke found an infeasible fixture. See raw results.')


if __name__ == '__main__':
    main()
