"""Paired development trial of shared printed clock-order support."""

from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.models.event import CanonicalTimetable
from backend.reconstruction.models import Settings, digest
from backend.research.clock_order_support import add_source_clock_relations
from backend.research.matched_search import decode_matched
from backend.research.spring2026_controlled_occurrence import contextualize_graph
from backend.research.spring2026_execution import project_event
from backend.research.spring2026_venue import bind_matcher
from tools.rq2_deferred_development import METHODS, aggregate, ffpr
from tools.rq2_search_closure import PRIVATE as CLOSURE_PRIVATE, _loss_trace, _summary_intervals
from tools.rq23_development_inputs import (
    DEVELOPMENT_CATALOG, DEV, OLD, PHASE2, PRIVATE, ROOT, native_graph, read, ref, save,
    spring_inputs,
)
from tools.spring2026_corrected_execution import matcher


OUTPUT = ROOT / 'outputs/RQ_Development_20261201'
DETAIL = ROOT / 'data/private_review/RQ_Development_20261201'


def evaluate_pair(graph, settings, scope, references, old, projection, scorer):
    result = decode_matched(graph, settings)
    unknown = {row['id'] for row in references if row['fields']['location']['state'] == 'UNKNOWN'}
    evaluate = bind_matcher(scorer, unknown) if unknown else scorer.evaluate
    summary = {
        'graph_digest': result.graph_digest, 'base_score_digest': result.base_score_digest,
        'search': result.components, 'mention_groups': len(graph.groups),
        'viable_reference_ids': old['viable_reference_ids'],
        'multi_clock_groups': old['multi_clock_groups'],
    }
    for method, mode in METHODS.items():
        arm = result.arms[mode]
        predictions = [project_event(event, scope, projection['gold_fields']) for event in arm.events]
        matches = evaluate(predictions, references, projection['mandatory'], projection['conditional'])
        traces = [[t for t in event.validation.traces if t.severity == 'HARD'] for event in arm.events]
        summary[method] = {
            'metrics': matches['exact_event'], 'exact_pairs': matches['exact_pairs'],
            'emitted': len(arm.events), 'ffpr': ffpr(predictions, references),
            'violating_events': sum(any(t.passed is False for t in row) for row in traces),
            'hard_rules': dict(Counter(t.code for row in traces for t in row if t.passed is False)),
            'unknown_hard_rules': dict(Counter(t.code for row in traces for t in row if t.passed is None)),
            'duplicates': sum(f.rule_id == 'DUPLICATE_DIAGNOSTIC' and f.passed is False for f in arm.findings),
        }
    summary['gross_loss_trace'] = (
        _loss_trace(graph, result, set(old['viable_reference_ids']), summary)
        if result.status == 'COMPLETE_FINITE_SEARCH' else None
    )
    return summary


def main():
    frames, (settings, _), projection = spring_inputs()
    revised_settings = Settings.model_validate({
        **settings.model_dump(),
        'base_weights': {'extraction': 0, 'relations': 500, 'completeness': 9500},
    })
    prior_domains = read(PRIVATE / 'rq2_page_traces.json')['deferred_domains']
    prior_results = read(CLOSURE_PRIVATE / 'rq2_shared_search_page_traces.json')
    prior = {row['page']: row for row in prior_domains}
    development = {row['page_id'] for row in read(DEVELOPMENT_CATALOG)['pages']
                   if row['partition'] == 'development'}
    if development != set(prior) or development != {path.stem for path in frames}:
        raise ValueError('UNEXPECTED_DEVELOPMENT_SCOPE')
    binding = OUTPUT / 'rq2_clock_protocol_v4.json'
    sources = [*frames, DEVELOPMENT_CATALOG, DEV / 'reference_projection.json',
               PRIVATE / 'rq2_page_traces.json', CLOSURE_PRIVATE / 'rq2_shared_search_page_traces.json']
    for frame in frames:
        sources += [OLD / frame.stem / 'fused_readings.json',
                    PHASE2 / 'native_v2' / (frame.stem + '.json')]
    for file in (
        __file__, ROOT / 'backend/research/clock_order_support.py',
        ROOT / 'backend/research/matched_search.py', ROOT / 'backend/reconstruction/scoring.py',
        ROOT / 'backend/reconstruction/constraints.py', ROOT / 'config/m4_constraint_registry.json',
    ):
        sources.append(Path(file))
    protocol = {
        'scope': 'EXPOSED_SPRING_DEVELOPMENT_ONLY',
        'comparison': 'One common source-clock feature with the smallest positive registered relation weight.',
        'method': 'Retain all observed candidates. Add clock/day relation evidence for values compatible with a possibly gapped same-day axis.',
        'registered_criteria_changed': False,
        'formal_release': False,
        'preflight_retry': 'Retain failed preflights. This version binds region and settings, and scores the changed objective without asserting conformance to the old output.',
        'settings': revised_settings.model_dump(mode='json'),
        'inputs': [ref(p) for p in sorted(set(sources))],
    }
    if binding.exists() and read(binding) != protocol:
        raise ValueError('DEVELOPMENT_PROTOCOL_CHANGED')
    if not binding.exists():
        save(binding, protocol)

    scorer = matcher()
    records = []
    for path in frames:
        page = path.stem
        frame = read(path)
        if frame['partition'] != 'development':
            raise ValueError('PROTECTED_PARTITION')
        plain, readings, _ = native_graph(frame, page, settings, defer_clock=True)
        old = prior[page]
        old_graph = contextualize_graph(plain, frame['controlled_occurrence'])
        if digest(old_graph.model_dump(mode='json')) != old['graph_digest']:
            raise ValueError('PRIOR_DEFERRED_INPUT_CHANGED')
        linked, support = add_source_clock_relations(
            plain, CanonicalTimetable.model_validate(frame['packet']), readings)
        linked = linked.model_copy(update={
            'settings_digest': digest(revised_settings.model_dump(mode='json'))})
        graph = contextualize_graph(linked, frame['controlled_occurrence'])
        if [g.domains for g in graph.groups] != [g.domains for g in old_graph.groups]:
            raise ValueError('CLOCK_RANKING_MUST_NOT_CHANGE_CANDIDATE_DOMAINS')
        references = [row for row in projection['rows'] if row['scope']['page_id'] == page]
        record = evaluate_pair(graph, revised_settings, frame['scope'], references, old, projection, scorer)
        records.append({'page': page, 'dependency_group': old['dependency_group'],
                        'source_supported_boundaries': len(support),
                        'ambiguous_supported_boundaries': sum(len(values) > 1 for values in support.values()),
                        **record})
        print(page, *(record[arm]['metrics']['tp'] for arm in ('P1', 'B3')), flush=True)

    result = aggregate(records, scorer)
    details = DETAIL / 'rq2_clock_page_results.json'
    save(details, records)
    save(OUTPUT / 'rq2_clock_results.json', {
        'scope': protocol['scope'], 'formal_release': False, 'protocol': ref(binding),
        'unchanged_candidate_domain_pages': len(records), 'page_records': ref(details),
        'prior_deferred': aggregate(prior_results, scorer),
        'shared_source_clock_support': result,
        'statistics': _summary_intervals(records, prior_results),
        'evidence_counts': dict(Counter(
            (f"{row['source_supported_boundaries']} supported, {row['ambiguous_supported_boundaries']} ambiguous")
            for row in records)),
    })


if __name__ == '__main__':
    main()
