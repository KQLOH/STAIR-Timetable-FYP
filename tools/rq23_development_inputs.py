"""Reuse the sealed Spring 2026 development inputs for the targeted RQ2/RQ3 replays."""

from pathlib import Path

from backend.models.event import CanonicalTimetable
from backend.research.native_source import bind_native_routes, native_readings
from backend.research.spring2026_execution import grid_entry
from backend.research.stacked_grid_ocr import stacked_graph
from tools.research_phase2 import BASE, DEV, OLD, PRIVATE as PHASE2, ROOT, read, ref, save, sha


HISTORICAL = ROOT / 'outputs/Chapter56_Experiment_Handover'
PRIVATE = ROOT / 'data/private_review/RQ23_Targeted_20261201'
PUBLIC = ROOT / 'outputs/RQ23_Targeted_20261201'
SPRING_PDF = BASE.parent / 'original_comsats.pdf'
ADVANCED = ROOT / 'data/private_review/Advanced_Research_20261130/frames'
DEVELOPMENT_CATALOG = ROOT / 'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/pre01_corpus_bundle.json'
FROZEN_AXES = (0, 0, 10000, 1000, 500, 500, 10000)
DEVELOPMENT_TAU = .50


def spring_inputs():
    frames = sorted(BASE.glob('page_*.json'))
    if len(frames) != 20:
        raise ValueError('DEVELOPMENT_FRAME_SIZE_CHANGED')
    configurations = grid_entry(FROZEN_AXES, read(BASE / 'd5_runtime_cached_v2.json'))
    projection = read(DEV / 'reference_projection.json')
    return frames, configurations, projection


def native_graph(frame, page, settings, *, defer_clock=False):
    captured = read(OLD / page / 'fused_readings.json')
    tokens = read(PHASE2 / 'native_v2' / (page + '.json'))['shared_evidence']
    readings = native_readings(captured, tokens)
    graph = stacked_graph(
        CanonicalTimetable.model_validate(frame['packet']), readings, settings,
        source_field_segmentation=True, defer_clock=defer_clock,
    )
    return bind_native_routes(graph), readings, tokens


def spring_source_cases():
    checked = read(DEV / 'pre02_input.json')
    oracle_path = ROOT / checked['oracle']['path']
    if sha(oracle_path) != checked['oracle']['sha256']:
        raise ValueError('DEVELOPMENT_ORACLE_HASH_MISMATCH')
    oracle = read(oracle_path)
    cases_path = ROOT / oracle['source_cases']['path']
    if sha(cases_path) != oracle['source_cases']['sha256']:
        raise ValueError('DEVELOPMENT_SOURCE_CASE_HASH_MISMATCH')
    return read(cases_path)


def development_protocol(version, files, details):
    manifest_path = PUBLIC / (version + '_protocol.json')
    manifest = {
        'scope': 'EXPOSED_DEVELOPMENT_AND_CONFORMANCE_ONLY',
        'version': version, 'formal_release': False, 'criteria_changed': False,
        'inputs_and_execution_files': [ref(Path(path)) for path in sorted(set(files))],
        **details,
    }
    if manifest_path.exists():
        if read(manifest_path) != manifest:
            raise ValueError('FROZEN_DEVELOPMENT_PROTOCOL_CHANGED')
    else:
        save(manifest_path, manifest)
    return manifest_path
