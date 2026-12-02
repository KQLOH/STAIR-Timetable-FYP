"""Secure offline PRE-02 ledger assembly and Spring 2026 R000 verification."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
from importlib.metadata import distributions
from itertools import islice
import json
import os
from pathlib import Path
import sys

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.research.integrity import file_sha256, safe_path, source_for_page
from backend.research.models import ResearchBundle
from backend.research.spring2026_oracle import compile_oracle
from backend.research.spring2026_pre02 import assemble_candidate, assemble_grid, documented_axes, score_final_states
from backend.research.spring2026_release import AmendmentReceiptOnly, FileEvidence, Release, verify_pre01, verify_release
from backend.research.spring2026_venue import SESSION_IDS, bind_matcher
from backend.research.spring2026_execution import grid_entry, run_checkpoint
from backend.reconstruction.models import digest
from backend.reconstruction.models import Graph
from backend.review.operating_point import ValidationInput
from backend.review.selection import DevelopmentInput, FrozenConfiguration, select_development


_worker_inputs = None


class Pre01NotReady(ValueError):
    """Carry only the gate's public reason codes to stderr."""


def _init_grid_worker(checkpoints, key, frames, oracle, gold_fields, oracle_digest, policy):
    global _worker_inputs
    frames = [{**frame, '_frame_digest': digest(frame),
               'sealed_stacked_graph': Graph.model_validate(frame['sealed_stacked_graph'])}
              if isinstance(frame.get('sealed_stacked_graph'), dict) else frame for frame in frames]
    _worker_inputs = (checkpoints, key, frames, oracle, gold_fields, oracle_digest, policy)


def _execute_axis(axes):
    checkpoints, key, frames, oracle, gold_fields, oracle_digest, policy = _worker_inputs
    settings, configuration = grid_entry(axes, policy)
    raw, reused = run_checkpoint(checkpoints, key, frames, oracle, settings, configuration, gold_fields, oracle_digest)
    return configuration, raw, reused


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def checked(root, reference):
    evidence = FileEvidence.model_validate(reference)
    evidence.verify(root)
    return safe_path(root, evidence.path)


def save(path, obj):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def bind_oracle_references(root, amendment, oracle, gold, gold_events):
    if oracle['gold_sha256'] == gold.sha256:
        return oracle['reference_event_ids']
    if not amendment.unknown_development_venues:
        raise ValueError('Oracle must identify the exact frozen development Gold')
    policy = read(checked(root, amendment.unknown_development_venues.model_dump()))
    source_path = checked(root, policy['preserved_source_reference'])
    if oracle['gold_sha256'] != file_sha256(source_path):
        raise ValueError('The unchanged controlled oracle must bind its frozen source reference')
    source = {row['record_id']: row for row in read(source_path)['rows']}
    target = {event['source_session_id']: ref for ref, event in gold_events.items()}
    if len(target) != len(gold_events) or set(target) != {r['source_session_id'] for r in source.values()}:
        raise ValueError('The frozen Gold needs a bijection to the unchanged oracle source labels')
    for row in source.values():
        event = gold_events[target[row['source_session_id']]]
        content = event['label']['revision']['content']
        if any(content.get(field) != row[field] for field in ('course_name', 'location', 'session_type')):
            raise ValueError('Frozen Gold changed a source label used by the unchanged oracle')
    return {row: target[source[ref]['source_session_id']] if ref is not None else None
            for row, ref in oracle['reference_event_ids'].items()}


def load_grid_inputs(args, specification, page_scope, gold, matcher_path):
    """Consume only the exact approved development frame before opening captures."""
    root = args.evidence_root
    frame_index = checked(root, specification['development_frame'])
    policy_path = checked(root, specification['d5_runtime'])
    rows = read(frame_index)['pages']
    if len(rows) != len(page_scope) or {row['page_id'] for row in rows} != set(page_scope):
        raise ValueError('Approved development frame must be used in full')
    policy = read(policy_path)
    if (policy['artifacts']['annotations'] != gold.sha256 or policy['artifacts']['evidence'] != file_sha256(frame_index)
            or policy['artifacts']['scoring'] != file_sha256(matcher_path)):
        raise ValueError('D5 runtime is not attached to the exact evidence/Gold/scorer')
    frames = []
    approved_scenario = None
    if 'controlled_scenario' in specification:
        scenario = read(checked(root, specification['controlled_scenario']))
        approved_scenario = {'week':scenario['assumed_week'],'timezone':scenario['assumed_timezone']}
    for row in rows:
        frame = read(checked(root, row['capture']))
        if (frame['partition'] != 'development' or frame['scope']['page_id'] != row['page_id']
                or frame['original_source_sha256'] != page_scope[row['page_id']]):
            raise ValueError('Provenance check failed on a development capture')
        if frame.get('controlled_occurrence') != approved_scenario:
            raise ValueError('Capture scenario differs from the frozen controlled input')
        frames.append(frame)
    return frame_index, policy_path, frames, policy


def execute_grid(args, specification, page_scope, gold, matcher_path, reference_path, reference_file, oracle_data, oracle_digest):
    frame_index, policy_path, frames, policy = load_grid_inputs(args, specification, page_scope, gold, matcher_path)
    checkpoints = args.checkpoint_dir
    checkpoints.mkdir(exist_ok=True)
    code = {path.relative_to(ROOT).as_posix(): file_sha256(path)
            for path in sorted((ROOT/'backend').rglob('*.py'))}
    code['config/m4-development.json'] = file_sha256(ROOT/'config/m4-development.json')
    dependencies = sorted((d.metadata.get('Name') or '', d.version) for d in distributions())
    key = digest([code, file_sha256(frame_index), file_sha256(policy_path), oracle_digest, file_sha256(reference_path),
                  file_sha256(args.amendment), sys.version, dependencies])
    workers = policy.get('execution_workers', 1)
    if type(workers) is not int or not 1 <= workers <= (os.cpu_count() or 1):
        raise ValueError('Frozen execution worker count is invalid for this host')
    arguments = (checkpoints, key, frames, oracle_data, reference_file['gold_fields'], oracle_digest, policy)
    axes = sorted(documented_axes())
    calendar_scope = {row['row_id']: row['page_id'] for row in oracle_data['rows']}

    def ordered(results):
        for index, (config, raw, reused) in enumerate(results, 1):
            if index == 1 or index % 100 == 0 or index == len(axes):
                print(f'{index}/{len(axes)} configurations; latest checkpoint {"reused" if reused else "executed"}', flush=True)
            yield config, raw, digest(raw), calendar_scope

    if workers == 1:
        _init_grid_worker(*arguments)
        yield from ordered(map(_execute_axis, axes))
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_grid_worker, initargs=arguments) as pool:
            def bounded_results():
                pending_axes = iter(axes)
                while batch := list(islice(pending_axes, workers * 2)):
                    yield from pool.map(_execute_axis, batch, chunksize=1)
            yield from ordered(bounded_results())


def pre02(args):
    root = args.evidence_root
    model = ResearchBundle.model_validate(read(args.bundle))
    amendment, report = verify_pre01(model, root, args.amendment, args.trusted_amendment_sha256, stage=args.pre01_stage)
    if report.status != 'READY':
        raise Pre01NotReady('PRE-01 gate blocked decoding: ' + ', '.join(report.reason_codes))
    specification = read(args.input)
    gold = next(a for a in model.gold_freeze.artifacts if a.kind == 'gold_manifest')
    gold_path = safe_path(root, gold.relative_path)
    oracle = checked(root, specification['oracle'])
    oracle_data = read(oracle)
    oracle_digest = file_sha256(oracle)
    if amendment.unknown_development_venues:
        venue_policy = read(checked(root, amendment.unknown_development_venues.model_dump()))
        preserved_oracle = checked(root, venue_policy['preserved_oracle'])
        if oracle_digest != file_sha256(preserved_oracle):
            raise ValueError('The venue exception cannot change the preserved calendar oracle')
    matcher_path = checked(root, specification['matcher'])
    if file_sha256(matcher_path) != args.trusted_matcher_sha256:
        raise ValueError('Executable matcher must match the separately frozen code digest')
    spec = importlib.util.spec_from_file_location('frozen_chapter56_matcher', matcher_path)
    matcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(matcher)
    reference_path = checked(root, specification['reference_projection'])
    reference_file = read(reference_path)
    page_scope = {p.page_id: source_for_page(model.sources, p).original_sha256 for p in model.pages
                  if p.partition == 'development'}
    gold_events = {event['reference_event_id']: event for event in read(gold_path)['events']
                   if event['page_id'] in page_scope}
    if (oracle_data != compile_oracle(root, FileEvidence.model_validate(oracle_data['source_cases']))
            or oracle_data['initial_snapshots'].keys() != page_scope.keys()):
        raise ValueError('Independent oracle must reproduce from source evidence and match frozen development Gold')
    oracle_refs = bind_oracle_references(root, amendment, oracle_data, gold, gold_events)
    bound_refs = [ref for ref in oracle_refs.values() if ref is not None]
    if len(bound_refs) != len(gold_events) or set(bound_refs) != set(gold_events):
        raise ValueError('Independent oracle must cover each frozen development reference exactly once')
    if any(gold_events[oracle_refs[row['row_id']]]['page_id'] != row['page_id']
           for row in oracle_data['rows'] if oracle_refs.get(row['row_id']) is not None):
        raise ValueError('Independent oracle changed frozen reference page ownership')
    if reference_file['gold_sha256'] != gold.sha256 or {r['id'] for r in reference_file['rows']} != set(gold_events):
        raise ValueError('Strict reference projection does not cover the frozen development Gold')
    references = reference_file['rows']
    masked = set()
    for reference in references:
        event = gold_events[reference['id']]
        if reference['scope']['page_id'] != event['page_id'] or reference['source_session_id'] != event['source_session_id']:
            raise ValueError('Strict reference projection changed verified source ownership')
        revision = event['label']['revision']
        observations = {o['field_name']: o for o in revision['observations']}
        for key, field in reference['fields'].items():
            source_field = reference_file['gold_fields'][key]
            if source_field == 'course_identity':
                value = revision['content'].get('course_code') or revision['content'].get('course_name')
                state = 'PRESENT' if value else None
            else:
                value = revision['content'].get(source_field)
                state = observations[source_field]['state']
            if state == 'NOT_APPLICABLE':
                state = 'SOURCE_ABSENT'
            if (amendment.unknown_development_venues and source_field == 'location'
                    and event['source_session_id'] in SESSION_IDS.values() and state == 'UNRESOLVED' and value is None):
                state = 'UNKNOWN'
                masked.add(reference['id'])
            if field != {'state': state, 'value': value}:
                raise ValueError('Strict field projection differs from the frozen adjudicated value/state')
    evaluate = matcher.evaluate
    if amendment.unknown_development_venues:
        venue_fields = [key for key, field in reference_file['gold_fields'].items() if field == 'location']
        if len(venue_fields) != 1 or len(masked) != 2:
            raise ValueError('The frozen projection must cover both development venue exceptions exactly')
        evaluate = bind_matcher(matcher, masked, venue_fields[0])
    if args.exact_invariant_reuse:
        from backend.research.spring2026_grid_reuse import exact_invariant_grid
        _, _, original_frames, policy = load_grid_inputs(args, specification, page_scope, gold, matcher_path)
        frames = [{**frame, '_frame_digest':digest(frame),
                   'sealed_stacked_graph':Graph.model_validate(frame['sealed_stacked_graph'])}
                  if 'sealed_stacked_graph' in frame else frame for frame in original_frames]
        status = exact_invariant_grid(out=args.out, frames=frames, oracle=oracle_data, oracle_digest=oracle_digest,
            policy=policy, references=references, evaluate=evaluate, mandatory=reference_file['mandatory'],
            conditional=reference_file['conditional'], fields=reference_file['gold_fields'],
            page_scope=page_scope, reference_digest=gold.sha256, report=report, save=save)
        if status is not None:
            return status
        print('Exact reuse conditions were not met; running the full checkpointed decoder path.',flush=True)
    def existing_exports():
        for entry in specification['executions']:
            raw_path = checked(root, entry)
            raw = read(raw_path)
            config = FrozenConfiguration.model_validate(raw['configuration'])
            if (config.artifacts['annotations'] != gold.sha256 or config.artifacts['scoring'] != file_sha256(matcher_path)
                    or raw['configuration_digest'] != config.checksum() or raw['reference_projection_sha256'] != file_sha256(reference_path)):
                raise ValueError('Candidate execution lacks the exact matcher, configuration or Gold lineage')
            yield config, raw, file_sha256(raw_path), None
    cases, stats = [], []
    if args.checkpoint_dir:
        results = execute_grid(args, specification, page_scope, gold, matcher_path, reference_path, reference_file,
                               oracle_data, oracle_digest)
    else:
        results = existing_exports()
    for config, raw, checksum, calendar_scope in results:
        final_states = score_final_states(oracle_data, raw['observed_calendar_by_tau'], oracle_digest)
        candidate, metrics = assemble_candidate(config, page_scope=page_scope, reference_digest=gold.sha256,
            predictions=raw['predictions'], references=references, routing_rows=raw['routing_rows'],
            final_state_by_tau=final_states, oracle_digest=oracle_digest,
            evaluate=evaluate, mandatory=reference_file['mandatory'], conditional=reference_file['conditional'],
            calendar_row_scope=calendar_scope)
        cases.append(candidate)
        stats.append({'configuration_digest': config.checksum(), 'input_digest': checksum,
                      'event_metrics': metrics['exact_event'], 'field_metrics': metrics['field_metrics'],
                      'failure_pages': raw.get('failures', [])})
    data = assemble_grid(cases, report)
    selection = select_development(data)
    out = args.out
    out.mkdir()
    save(out/'development_input.json', data.model_dump(mode='json'))
    save(out/'pre02_selection.json', selection)
    save(out/'configuration_evaluation.json', stats)
    return selection['status']


def r000(args):
    data = read(args.input)
    root = args.evidence_root
    load = lambda key: read(checked(root, data[key]))
    verified = verify_release(Release.model_validate(load('release')), amendment_path=args.amendment,
        trusted_digest=args.trusted_amendment_sha256, evidence_root=root,
        corpus_bundle=ResearchBundle.model_validate(read(args.bundle)),
        development_bundle=ResearchBundle.model_validate(load('development_bundle')),
        development=DevelopmentInput.model_validate(load('development_input')), pre02=load('pre02'),
        validation=ValidationInput.model_validate(load('validation_input')), pre03=load('pre03'))
    save(args.out, verified)
    return verified['status']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('pre02', 'r000'))
    parser.add_argument('--evidence-root', type=Path, required=True)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--amendment', type=Path, required=True)
    parser.add_argument('--trusted-amendment-sha256', required=True)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--pre01-stage', choices=('development', 'corpus'), default='development')
    parser.add_argument('--trusted-matcher-sha256', help='Independently frozen evaluator code digest (PRE-02)')
    parser.add_argument('--checkpoint-dir', type=Path, help='Execute production replay and resume the full PRE-02 grid here')
    parser.add_argument('--exact-invariant-reuse', action='store_true',
                        help='Reuse only proven identical decisions, with full replays to cross-check')
    args = parser.parse_args()
    try:
        print((pre02 if args.stage == 'pre02' else r000)(args))
    except (AmendmentReceiptOnly, Pre01NotReady) as error:
        parser.exit(2, f'{args.stage.upper()}: {error}\n')
    except ValidationError as error:
        findings = error.errors(include_url=False, include_context=False, include_input=False)
        fields = ', '.join('/'.join(map(str, item['loc'])) + ' (' + item['type'] + ')' for item in findings[:12])
        remainder = f'; {len(findings) - 12} more' if len(findings) > 12 else ''
        parser.exit(2, f'{args.stage.upper()}: Input schema validation failed: {fields}{remainder}.\n')
    except (OSError, KeyError, ValueError, TypeError, StopIteration):
        parser.exit(2, 'Spring 2026 input is unavailable, invalid or fails the release contract.\n')


if __name__ == '__main__':
    main()
