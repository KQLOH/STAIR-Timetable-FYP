"""Synthetic conformance only: no approval, authorised data or test prediction."""
from datetime import datetime, timezone

import pytest

from backend.reconstruction.scoring import capped_routing_penalty
from backend.research.spring2026_evidence import bind_body_tokens
from backend.reconstruction.models import digest
from backend.research.spring2026_pre02 import assemble_candidate, documented_axes, score_final_states
from backend.research.spring2026_release import DEVELOPMENT_PAGES, verify_pre01, load_amendment
from backend.research.models import ResearchBundle
from backend.review.selection import DevelopmentInput, DevelopmentRow, TAU_GRID, select_development


def test_course_and_room_confidence_use_only_contributing_words():
    def token(text, line, x, confidence):
        return dict(text=text, line=line, tile_x=x, confidence=confidence)
    region = {'raw': 'Course Title\nR-1', 'course': 'Course Title', 'venue': 'R-1', 'bbox': (1, 2, 3, 4),
              'ocr_words': [token('R-1', [2], 0, .5), token('Title', [1], 5, .77), token('Course', [1], 0, .90)]}
    result = bind_body_tokens(region, 'a'*64)
    assert result['course_name']['confidence'] == .77
    assert result['location']['confidence'] == .5
    assert set(result['course_name']['token_ids']).isdisjoint(result['location']['token_ids'])
    region['ocr_words'][1]['confidence'] = None
    assert bind_body_tokens(region, 'a'*64)['course_name']['confidence'] is None
    region['course'] = 'Changed'
    with pytest.raises(ValueError, match='ownership'):
        bind_body_tokens(region, 'a'*64)


def test_capped_route_penalty_and_full_documented_axes():
    assert capped_routing_penalty({'soft_magnitudes': {'P01': 2500, 'P02': 5000}}) == .75
    assert capped_routing_penalty({'soft_magnitudes': {'P01': 7000, 'P02': 7000}}) == 1
    assert len(documented_axes()) == 8316


def test_observed_final_states_count_missing_events_and_no_action_mutation():
    target = {'event-a': 'a'*64}
    rows = [{'row_id': 'src-a', 'target': 'EVENT', 'initial_entries': {}, 'expected_entries': target},
            {'row_id': 'src-b', 'target': 'NO_ACTION', 'initial_entries': {}, 'expected_entries': {}}]
    observed = [{'row_id': 'src-a', 'initial_state_digest': digest({}), 'observed_entries': target, 'reconciliation': 'CONFIRMED'},
                {'row_id': 'src-b', 'initial_state_digest': digest({}), 'observed_entries': {}, 'reconciliation': 'CONFIRMED'}]
    capture = {'tau': .50, 'oracle_digest': 'exact-test-oracle', 'rows': observed}
    assert score_final_states({'rows': rows}, [capture], 'exact-test-oracle')[0]['rows'] == {'src-a': False, 'src-b': False}
    observed[0]['observed_entries'] = {}
    observed[1]['observed_entries'] = target
    assert score_final_states({'rows': rows}, [capture], 'exact-test-oracle')[0]['rows'] == {'src-a': True, 'src-b': True}
    observed[0]['initial_state_digest'] = digest(target)
    with pytest.raises(ValueError, match='initial state'):
        score_final_states({'rows': rows}, [capture], 'exact-test-oracle')


def test_amended_assembly_preserves_threshold_specific_harm():
    from tests.test_registered_routing import configuration
    config = configuration().model_copy(update={'provider_id': 'spring2026-capped-m4-features-v1'})
    frame = {'example-page': '1'*64}
    scope = {'page_id': 'example-page'}
    predictions = [{'id': 'p1', 'scope': scope}]
    references = [{'id': 'r1', 'scope': scope}]
    controls = [{'ledger_id': 'p1', 'revision_digest': '2'*64, 'score': 1.0, 'gate_passed': True,
                 'hard_violation': False, 'unresolved_soft_issue': False, 'review_eligible': False}]
    states = [{'tau': tau, 'oracle_digest': 'oracle-test', 'rows': {'p1': index == 0, 'r1': False}}
              for index, tau in enumerate(TAU_GRID)]

    def fixture_matcher(pred, ref, mandatory, conditional):
        assert (pred, ref, mandatory, conditional) == (predictions, references, ('course_identity',), ())
        return {'exact_pairs': [('p1', 'r1')]}

    candidate, _ = assemble_candidate(config, page_scope=frame, reference_digest='3'*64, predictions=predictions,
        references=references, routing_rows=controls, final_state_by_tau=states, oracle_digest='oracle-test',
        evaluate=fixture_matcher, mandatory=('course_identity',), conditional=())
    data = DevelopmentInput(origin='SYNTHETIC', partition='development', pre01_artifact_digest='4'*64, candidates=(candidate,))
    result = select_development(data)
    first, second = result['candidate_vector'][0]['points'][:2]
    assert not first['feasible'] and first['harmful_final_states'] == 1
    assert second['feasible'] and second['harmful_final_states'] == 0
    assert second['selective_risk'] == 0 and second['coverage'] == 1


def test_legacy_development_encoding_unchanged_and_amended_thresholds_complete():
    row = {'ledger_id': 'test-row', 'source_sha256': '1'*64, 'revision_digest': '2'*64,
           'reference_digest': '3'*64, 'score': .8, 'gate_passed': True, 'exact_event_correct': False,
           'hard_violation': False, 'review_eligible': False}
    base = DevelopmentRow.model_validate(row)
    assert 'harmful_final_state_by_tau' not in base.model_dump(mode='json')
    amended = DevelopmentRow.model_validate({**row, 'harmful_final_state_by_tau': (False,) * len(TAU_GRID)})
    assert len(amended.model_dump(mode='json')['harmful_final_state_by_tau']) == 10
    with pytest.raises(ValueError):
        DevelopmentRow.model_validate({**row, 'harmful_final_state_by_tau': [True]})


def test_amendment_cannot_use_inexistent_approval_or_close_empty_gold(tmp_path):
    from backend.research.integrity import file_sha256
    import json
    communication = tmp_path/'synthetic_test_email.txt'
    communication.write_text('Invented test record for offline conformance only.', encoding='utf-8')
    record = {'supervisor': 'Invented fixture person', 'agreed_at': datetime.now(timezone.utc).isoformat(),
              'communication': 'synthetic fixture', 'scope': 'fixture', 'conditions': '',
              'evidence': {'path': communication.name, 'sha256': file_sha256(communication)}}
    amendment = tmp_path/'synthetic_test_amendment.json'
    partition = tmp_path/'synthetic_test_partition.json'
    partition.write_text(json.dumps({'pages': [{'page_number': page, 'dependency_group': f'fixture-{page}', 'partition': name}
                                              for name, pages in (('development', DEVELOPMENT_PAGES),
                                                                  ('validation', range(300, 329)), ('test', range(400, 465)))
                                              for page in pages]}), encoding='utf-8')
    amendment.write_text(json.dumps({'schema_version': 'spring2026-amendment-v1', 'development_only_closure': True,
        'split_seed': 20260901, 'audit_frame': 'reserve', 'negative_controls': 'pending',
        'approved_partition': {'path': partition.name, 'sha256': file_sha256(partition)},
        'decisions': {key: record for key in ('D1', 'D2', 'D5')}}), encoding='utf-8')
    with pytest.raises(ValueError, match='trusted digest'):
        load_amendment(amendment, tmp_path, '0'*64)
    bundle = ResearchBundle(origin='SYNTHETIC')
    _, report = verify_pre01(bundle, tmp_path, amendment, file_sha256(amendment), stage='development')
    assert report.status == 'NOT READY'
    assert 'GOLD_FREEZE_MISSING' in report.reason_codes
    assert 'INDEPENDENT_AUDIT_INCOMPLETE' not in report.reason_codes
    _, report = verify_pre01(bundle, tmp_path, amendment, file_sha256(amendment), stage='corpus')
    assert 'INDEPENDENT_AUDIT_INCOMPLETE' in report.reason_codes
    communication.write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='evidence changed'):
        load_amendment(amendment, tmp_path, file_sha256(amendment))


def test_reported_agreement_keeps_exact_scope_without_supervisor_date(tmp_path):
    import json
    from backend.research.integrity import file_sha256
    from backend.research.spring2026_release import ReportedAgreement

    source = tmp_path / 'fixture.json'
    source.write_text(json.dumps({
        'schema_version': 'spring2026-project-owner-confirmation-v1', 'provenance': 'PROJECT_OWNER_REPORT',
        'reported_statement': 'Invented fixture confirmation.',
        'decisions': {key: {'status': 'AGREED', 'scope': 'invented exact scope', 'conditions': '',
                            'audit_frame': 'reserve'} for key in ('D1', 'D2', 'D5')},
    }), encoding='utf-8')
    evidence = {'path': source.name, 'sha256': file_sha256(source)}
    record = {'provenance': 'PROJECT_OWNER_REPORT', 'scope': 'invented exact scope',
              'conditions': '', 'evidence': evidence}
    amendment = tmp_path / 'amendment.json'
    body = {'schema_version': 'spring2026-amendment-v1', 'development_only_closure': False,
            'split_seed': 20260901, 'audit_frame': 'reserve', 'negative_controls': 'pending',
            'approved_partition': evidence, 'decisions': {key: record.copy() for key in ('D1', 'D2', 'D5')}}
    amendment.write_text(json.dumps(body), encoding='utf-8')
    loaded = load_amendment(amendment, tmp_path, file_sha256(amendment))
    assert isinstance(loaded.decisions['D2'], ReportedAgreement)
    assert not loaded.development_only_closure
    body['development_only_closure'] = True
    amendment.write_text(json.dumps(body), encoding='utf-8')
    with pytest.raises(ValueError, match='staged early closure'):
        load_amendment(amendment, tmp_path, file_sha256(amendment))
    del body['decisions']['D2']['scope']
    amendment.write_text(json.dumps(body), encoding='utf-8')
    with pytest.raises(ValueError, match='scope'):
        load_amendment(amendment, tmp_path, file_sha256(amendment))


def test_controlled_scope_resolves_disjoint_occurrences_and_retains_overlap():
    from datetime import date
    from types import SimpleNamespace
    from backend.models.event import EventContent
    from backend.reconstruction.models import Finding
    from backend.research.spring2026_controlled_occurrence import controlled_conflicts

    def event(key, day, start, end):
        return SimpleNamespace(candidate_id=key, revision=SimpleNamespace(content=EventContent(
            date=date(2026, 5, day), start_time=start, end_time=end, cohort_id='cohort',
            source_timezone='Asia/Karachi'), observations=()))

    left = event('left', 4, '09:00', '10:00')
    right = event('right', 4, '09:30', '10:30')
    other_day = event('other_day', 5, '09:30', '10:30')
    groups = {e.candidate_id:e.candidate_id for e in (left, right, other_day)}
    pairs = tuple(Finding(rule_id='C01',severity='HARD',passed=None,reason='Await scenario scope',
                          group_ids=('left', rival)) for rival in ('right','other_day'))
    resolved = controlled_conflicts((left, right, other_day), groups, pairs)
    assert [item.passed for item in resolved] == [False, True]
    assert controlled_conflicts((left, other_day), groups, pairs)[0] == pairs[0]


def test_calendar_replay_hash_compares_instants_across_utc_offsets():
    from datetime import datetime
    from backend.research.spring2026_execution import calendar_page, decode_page, grid_entry, payload_digest
    from tools.spring2026_execution_smoke import fixture

    frames, oracle, _, _, policy = fixture()
    settings, config = grid_entry((0, 0, 10000, 1000, 500, 500, 10000), policy)
    decoded = decode_page(frames[0], settings, config, {})
    entries, _ = calendar_page(decoded, (), 0.5)
    entry, = entries.values()
    payload = entry.payload
    occurrence, = payload.occurrences
    shifted = occurrence.model_copy(update={
        'start': datetime.fromisoformat('2026-01-05T14:00:00+05:00'),
        'end': datetime.fromisoformat('2026-01-05T15:00:00+05:00'),
    })
    assert payload_digest(payload.model_copy(update={'occurrences': (shifted,)})) == oracle['rows'][0]['expected_entries'][entry.entry_id]


def test_controlled_scenario_never_replaces_source_observed_dates():
    from backend.models.event import CanonicalTimetable
    from backend.reconstruction.models import development_settings
    from backend.reconstruction.service import reconstruct
    from backend.research.spring2026_controlled_occurrence import bind_occurrence
    from tools.spring2026_execution_smoke import fixture

    frames, _, _, _, _ = fixture()
    frame = frames[0]
    packet = CanonicalTimetable.model_validate(frame['packet'])
    result = reconstruct(packet, 'constrained', settings=development_settings())
    event, = CanonicalTimetable.model_validate(result['canonical_output']['packet']).events
    assert event.revision.content.date is not None
    assert bind_occurrence(event, packet.evidence[0], ('2026-05-04',) * 7, 'Asia/Karachi') is event


def test_independent_oracle_matches_replay_and_rejects_missing_authority(tmp_path):
    import json
    from backend.research.integrity import file_sha256
    from backend.research.spring2026_execution import grid_entry, run_configuration
    from backend.research.spring2026_oracle import AUTHORITY_ROLES, VERSION, compile_oracle
    from backend.research.spring2026_release import FileEvidence
    from tools.spring2026_execution_smoke import FIELDS, fixture

    def write(name, content):
        path = tmp_path / name
        path.write_text(json.dumps(content), encoding='utf-8')
        return {'path': name, 'sha256': file_sha256(path)}

    frames, fixture_oracle, _, _, policy = fixture()
    key = fixture_oracle['rows'][0]['stable_key']
    payload = {'schema_version': 'm6-local-v1', 'stable_key': key, 'source_family_id': 'syn-family',
               'timetable_id': 'syn-table', 'source_session_id': 'syn-session', 'title': 'SYN101 · Lecture',
               'source_timezone': 'Etc/UTC', 'location': 'A1', 'course_code': 'SYN101', 'course_name': None,
               'session_type': 'Lecture', 'section': None, 'cohort_id': None, 'recurrence': None,
               'lecturer': None, 'location_detail': None, 'source_class_status': None, 'teaching_weeks': None,
               'excluded_weeks': None, 'excluded_dates': [], 'occurrences': [
                   {'source_local_date': '2026-01-05', 'start': '2026-01-05T09:00:00Z',
                    'end': '2026-01-05T10:00:00Z'}]}
    evidence = {role: write(role + '.json', {'invented_fixture': role}) for role in AUTHORITY_ROLES}
    page = {'page_id': 'synthetic-1', 'authority': {role: role for role in AUTHORITY_ROLES},
            'initial_snapshot': [], 'cases': [
                {'row_id': 'expected-event', 'stable_key': key, 'target': 'EVENT', 'expected_payload': payload,
                 'reference_event_id': 'independent-synthetic-reference', 'evidence_ids': ['independent_reference']}]}
    body = {'schema_version': VERSION, 'basis': 'INDEPENDENT_SOURCE_REFERENCE', 'gold_sha256': 'a' * 64,
            'evidence': evidence, 'pages': [page]}
    source = FileEvidence.model_validate(write('cases.json', body))
    oracle = compile_oracle(tmp_path, source)
    assert oracle['rows'][0] == fixture_oracle['rows'][0]
    settings, config = grid_entry((0, 0, 10000, 1000, 500, 500, 10000), policy)
    raw = run_configuration(frames, oracle, settings, config, FIELDS, source.sha256)
    outcome = score_final_states(oracle, raw['observed_calendar_by_tau'], source.sha256)
    assert len(outcome) == 10
    assert any(not row['rows']['expected-event'] for row in outcome)
    assert all(not row['rows']['synthetic-1:remainder'] for row in outcome)
    del page['authority']['class_exceptions']
    with pytest.raises(ValueError, match='authority'):
        compile_oracle(tmp_path, FileEvidence.model_validate(write('cases.json', body)))
