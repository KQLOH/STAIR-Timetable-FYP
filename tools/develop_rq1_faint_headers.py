"""Paired development fallback for grid rejection on existing raster transforms."""

from collections import defaultdict
from functools import partial
from importlib import import_module
from pathlib import Path
import shutil
import sys
from types import ModuleType

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.baselines.template_v4 import TemplateBaseline
from backend.layout.clock_axis import resolve_axis
from backend.layout.ruled_models import RuledEvidence
from backend.models.event import CanonicalTimetable
from backend.reconstruction.decoder import decode
from backend.research import stacked_grid_ocr
from backend.research.faint_header_geometry import recover_stacked_grid
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.spring2026_execution import project_event
from backend.research.spring2026_venue import bind_matcher
from tools.rq23_development_inputs import ROOT, HISTORICAL, DEV, DEVELOPMENT_CATALOG, read, ref, save, sha, spring_inputs
from tools.spring2026_corrected_execution import matcher
from tools.spring2026_shared_atlas import acquire_tokens


OUT = ROOT / 'outputs/RQ_Development_20261201'
DETAIL = ROOT / 'data/private_review/RQ_Development_20261201/rq1'
PREVIOUS = ROOT / 'data/private_review/Development_Improvement_20261130'
STRONG = ROOT / 'outputs/Advanced_Research_Development_20261130/baseline_literal_page_results.json'
BASELINES = HISTORICAL / 'baseline_implementations'
METHODS = ('P1', 'B1', 'B2_original', 'B2_v5')
FIELD_MAPPING = {
    'course_identity': 'subject', 'weekday': 'day', 'start': 'start_time',
    'end': 'end_time', 'location': 'venue', 'session_type': 'class_type',
    'lecturer': 'lecturer', 'section': 'section', 'recurrence': 'recurrence',
    'teaching_weeks': 'teaching_weeks', 'excluded_weeks': 'excluded_weeks',
}


def project_baseline(predicted, scope):
    return [
        {'id': row['prediction_id'], 'scope': scope, 'invalid': row['status'] != 'EVENT',
         'fields': {name: row['fields'][field]['value'] for name, field in FIELD_MAPPING.items()
                    if row['fields'][field]['state'] == 'PRESENT'}}
        for row in predicted['records']
    ]


def recover(directory, frame, settings, projection, baselines):
    metadata = read(directory / 'raw_capture.json')
    page, = RuledEvidence.model_validate(metadata['sidecar']).pages
    packet = CanonicalTimetable.model_validate(metadata['packet'])
    with Image.open(directory / 'source_200dpi.png') as image, Image.open(directory / 'source_400dpi.png') as body:
        # Only source predicates trigger the fallback. The previous parser's
        # outcome and its intact image-based evidence are preserved.
        try:
            stacked_grid_ocr.coordinate_bands(image, page, robust=True)
        except ValueError as error:
            if not str(error).startswith('STACKED_UNSUPPORTED_GRID:'):
                raise
        else:
            return None, {'reason': 'ORIGINAL_GRID_MEASUREMENT_AVAILABLE'}
        recovered = recover_stacked_grid(image, page)
        if not recovered:
            return None, {'reason': 'NO_PIXEL_SUPPORTED_HEADER'}
        readings = stacked_grid_ocr.read_groups(image, recovered, body_image=body, robust=True)
    summary = {'reason': readings['status'], 'axis': readings['axis']['status'],
               'measured_header_columns': len(recovered.grid['xs']),
               'ruled_day_regions': len(recovered.grid['ys']) - 2,
               'pixel_threshold': recovered.grid['pixel_threshold']}
    if readings['status'] != 'COMPLETED':
        return None, summary

    folder = DETAIL / directory.parent.name / directory.name
    folder.mkdir(parents=True, exist_ok=False)
    for raster in ('source_200dpi.png', 'source_400dpi.png'):
        shutil.copyfile(directory / raster, folder / raster)
    save(folder / 'body_readings.json', readings)
    save(folder / 'fused_readings.json', readings)
    tokens = acquire_tokens(folder, stacked_grid_ocr, recovered, packet, robust=True)
    tokens['split'] = 'development'
    save(folder / 'shared_tokens.json', tokens)
    graph = stacked_grid_ocr.stacked_graph(packet, readings, settings,
                                           body_confidence=True, source_field_segmentation=True)
    graph = contextualize_graph(graph, frame['controlled_occurrence'])
    response = decode(graph, settings, 'constrained')['canonical_output']
    if response is None:
        return None, {**summary, 'reason': 'DECODER_ABORTED'}
    events = CanonicalTimetable.model_validate(response['packet']).events
    predictions = {'P1': [project_event(e, frame['scope'], projection['gold_fields']) for e in events]}
    for name, method in baselines.items():
        predictions[name] = project_baseline(method(tokens), frame['scope'])
    save(folder / 'predictions.json', predictions)
    return predictions, {**summary, 'shared_tokens': ref(folder / 'shared_tokens.json')}


def aggregate(rows, scorer):
    names = ['prior', 'faint_fallback']
    draws = np.random.Generator(np.random.PCG64(20260905)).integers(0, len(rows), (10000, len(rows)))
    answer, boot = defaultdict(dict), {}
    for name in names:
        for method in METHODS:
            counts = np.array([[row[name][method][field] for field in ('tp', 'fp', 'fn')] for row in rows])
            answer[name][method] = scorer.rates(*(int(n) for n in counts.sum(axis=0)))
            tp, fp, fn = counts[draws].sum(axis=1).T
            boot[name, method] = 2 * tp / (2 * tp + fp + fn)
    differences = {'P1_change': boot['faint_fallback', 'P1'] - boot['prior', 'P1']}
    for baseline in ('B1', 'B2_original', 'B2_v5'):
        differences['P1_minus_' + baseline] = boot['faint_fallback', 'P1'] - boot['faint_fallback', baseline]
    return {**answer, 'paired_95_percent_intervals': {
        key: np.quantile(values, [.025, .975]).tolist() for key, values in differences.items()
    }}


def main():
    frames, (settings, _), projection = spring_inputs()
    groups = {row['page_id']: row['dependency_group'] for row in read(DEVELOPMENT_CATALOG)['pages']
              if row['partition'] == 'development'}
    if set(groups) != {path.stem for path in frames} or len(set(groups.values())) != len(frames):
        raise ValueError('DEVELOPMENT_SCOPE_CHANGED')
    strong = {(row['variant'], row['page']): row for row in read(STRONG)}
    variants = ('blur', 'half')
    paths = [
        PREVIOUS / 'scored' / variant / (frame.stem + '.json') for frame in frames for variant in variants
    ]
    blocked = [path for path in paths if read(path)['status'].startswith('SOURCE_OCR_REJECTED')]
    inputs = [*frames, *paths, STRONG, DEVELOPMENT_CATALOG, DEV / 'reference_projection.json',
              Path(__file__), ROOT / 'backend/research/faint_header_geometry.py',
              ROOT / 'backend/baselines/template_v4.py', ROOT / 'backend/research/stacked_grid_ocr.py',
              ROOT / 'tools/spring2026_shared_atlas.py']
    for path in blocked:
        directory = PREVIOUS / path.parent.name / path.stem
        inputs.extend(directory / name for name in ('raw_capture.json', 'source_200dpi.png', 'source_400dpi.png'))
    original_trial = OUT / 'rq1_faint_header_results.json'
    captured = {}
    if original_trial.exists():
        captured = { (variant, row['page']): row
                     for variant, rows in read(original_trial)['page_results'].items() for row in rows }
        inputs.append(original_trial)
        inputs += [ROOT / row['fallback_trace']['shared_tokens']['path'] for row in captured.values()
                   if row['fallback_trace'] and 'shared_tokens' in row['fallback_trace']]
    protocol_path = OUT / 'rq1_faint_header_protocol_v2.json'
    save(protocol_path, {
        'scope': 'PAIRED_EXPOSED_DEVELOPMENT_STRESS_TEST',
        'variants': variants, 'bootstrap_seed': 20260905, 'replicates': 10000,
        'trigger': 'Previous source-only rejection plus current grid-measurement failure. Preserve all cohort rows.',
        'formal_release': False, 'baseline_definition_changed': False,
        'replay': 'Retain prior captured evidence. Recompute registered B2 with the bound historical resolve_axis callable.',
        'inputs': [ref(path) for path in sorted(set(inputs))],
    })

    package = ModuleType('baselines')
    package.__path__ = [str(BASELINES)]
    sys.modules['baselines'] = package
    baselines = {
        'B1': import_module('baselines.baseline_b1_v1').predict,
        'B2_original': partial(import_module('baselines.baseline_b2_axis_v2').predict,
                               clock_axis_resolver=resolve_axis),
        'B2_v5': TemplateBaseline(BASELINES, literal_header_pairs=True).predict,
    }
    scorer = matcher()
    results = defaultdict(list)
    for path in paths:
        variant, page = path.parent.name, path.stem
        frame = read(next(file for file in frames if file.stem == page))
        if frame['partition'] != 'development':
            raise ValueError('PROTECTED_PARTITION')
        old = read(path)
        evidence = ROOT / old['shared_evidence']['path']
        if sha(evidence) != old['shared_evidence']['sha256']:
            raise ValueError('HISTORICAL_SHARED_INPUT_CHANGED')
        references = [row for row in projection['rows'] if row['scope']['page_id'] == page]
        unknown = {row['id'] for row in references if row['fields']['location']['state'] == 'UNKNOWN'}
        compare = bind_matcher(scorer, unknown) if unknown else scorer.evaluate

        def score(predictions):
            return compare(predictions, references, projection['mandatory'], projection['conditional'])['exact_event']

        before = {method: score(old['predictions'][method]) for method in METHODS if method != 'B2_v5'}
        before['B2_v5'] = strong[variant, page]
        after = before
        detail = None
        if path in blocked:
            prior_capture = captured.get((variant, page))
            if prior_capture:
                detail = prior_capture['fallback_trace']
                if 'shared_tokens' in detail:
                    binding = detail['shared_tokens']
                    token_path = ROOT / binding['path']
                    if sha(token_path) != binding['sha256']:
                        raise ValueError('SHARED_RASTER_EVIDENCE_CHANGED')
                    new_b2 = project_baseline(baselines['B2_original'](read(token_path)), frame['scope'])
                    after = {**prior_capture['faint_fallback'], 'B2_original': score(new_b2)}
                    save(DETAIL / variant / page / 'registered_b2_corrected.json',
                         {'shared_tokens': binding, 'predictions': new_b2})
            else:
                directory = PREVIOUS / variant / page
                predictions, detail = recover(directory, frame, settings, projection, baselines)
                if predictions is not None:
                    after = {method: score(p) for method, p in predictions.items()}
            print(variant, page, detail['reason'], after['P1']['tp'], flush=True)
        results[variant].append({'page': page, 'dependency_group': groups[page], 'prior': before,
                                 'faint_fallback': after, 'fallback_trace': detail})
    save(OUT / 'rq1_faint_header_results_v2.json', {
        'scope': 'DEVELOPMENT_TRANSFORMS_ONLY', 'formal_release': False, 'protocol': ref(protocol_path),
        'summaries': {variant: aggregate(rows, scorer) for variant, rows in results.items()},
        'page_results': results,
    })


if __name__ == '__main__':
    main()
