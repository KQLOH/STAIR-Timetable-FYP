"""Assemble authentic PRE-02 rows from frozen matching and oracle evidence."""
from collections import Counter
from itertools import product
import re

from backend.reconstruction.models import digest
from backend.review.selection import DevelopmentCandidate, DevelopmentInput, DevelopmentRow, TAU_GRID


def documented_axes():
    weights = ((x, r, 10000 - x - r) for x in range(0, 10001, 500) for r in range(0, 10001 - x, 500))
    return frozenset((*w, omission, p01, p02, 10000) for w, omission, p01, p02 in
                     product(weights, (1000, 2000, 3000, 4000), (500, 1000, 1500), (500, 1000, 1500)))


def score_final_states(oracle, captures, oracle_digest):
    """Use independent exact targets and observed final states for each tau."""
    def entries(value):
        if not isinstance(value, dict) or any(not isinstance(key, str) or not key or
                not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{64}', sha) for key, sha in value.items()):
            raise ValueError('Calendar state needs exact identities and payload digests')
        return value

    targets = {row['row_id']: row for row in oracle['rows']}
    if not targets or len(targets) != len(oracle['rows']):
        raise ValueError('Independent oracle needs a unique common ledger')
    for target in targets.values():
        entries(target['initial_entries'])
        if target['target'] == 'EVENT':
            expected = entries(target['expected_entries'])
            if len(expected) != 1:
                raise ValueError('Oracle event requires one exact managed event')
        elif target['target'] != 'NO_ACTION' or target['expected_entries'] != target['initial_entries']:
            raise ValueError('No-action oracle must preserve the initial state')
    results = []
    for capture in captures:
        observed = {row['row_id']: row for row in capture['rows']}
        if (capture['oracle_digest'] != oracle_digest or observed.keys() != targets.keys()
                or len(observed) != len(capture['rows'])):
            raise ValueError('Per-threshold execution changed the independent oracle ledger')
        harmful = {}
        for key, target in targets.items():
            outcome = observed[key]
            if outcome['initial_state_digest'] != digest(target['initial_entries']):
                raise ValueError('Per-threshold execution changed the initial state')
            if outcome['reconciliation'] == 'UNRESOLVED':
                harmful[key] = True
            elif outcome['reconciliation'] == 'CONFIRMED':
                harmful[key] = entries(outcome['observed_entries']) != target['expected_entries']
            else:
                raise ValueError('Actual final-state observation missing')
        results.append({'tau': capture['tau'], 'oracle_digest': oracle_digest, 'rows': harmful})
    return results


def assemble_candidate(configuration, *, page_scope, reference_digest, predictions, references,
                       routing_rows, final_state_by_tau, oracle_digest, evaluate, mandatory, conditional,
                       calendar_row_scope=None):
    """Join the strict matcher and independently observed calendar ledger to production rows."""
    references_by_scope = {p['id']: p['scope']['page_id'] for p in references}
    if len(references_by_scope) != len(references) or not set(references_by_scope.values()) <= page_scope.keys():
        raise ValueError('Gold reference has duplicate IDs or an invalid source-page scope')
    prediction_pages = {r['id']: r['scope']['page_id'] for r in predictions}
    if len(prediction_pages) != len(predictions) or not set(prediction_pages.values()) <= page_scope.keys():
        raise ValueError('A prediction points outside the sealed development frame')
    metrics = evaluate(predictions, references, mandatory, conditional)
    pairs = dict(metrics['exact_pairs'])
    by_id = {r['ledger_id']: r for r in routing_rows}
    if len(by_id) != len(routing_rows) or set(by_id) != set(prediction_pages):
        raise ValueError('Every predicted row needs its actual routing diagnostics')
    if {row['tau'] for row in final_state_by_tau} != set(TAU_GRID) or len(final_state_by_tau) != len(TAU_GRID):
        raise ValueError('Final-state oracle outcomes must cover the entire registered threshold grid')
    allowed_ledger_ids = (by_id.keys() | references_by_scope.keys()) if calendar_row_scope is None else calendar_row_scope.keys()
    outcomes = {}
    for result in final_state_by_tau:
        states = result['rows']
        if (result['oracle_digest'] != oracle_digest or set(states) != allowed_ledger_ids
                or any(type(flag) is not bool for flag in states.values())):
            raise ValueError('Final-state observations do not bind the frozen common ledger and oracle')
        outcomes[result['tau']] = states
    if prediction_pages.keys() & references_by_scope.keys():
        raise ValueError('Prediction and gold identifiers require disjoint ledger namespaces')
    rows = []
    for candidate_id, row in by_id.items():
        page_id = prediction_pages[candidate_id]
        rows.append(DevelopmentRow(ledger_id=candidate_id, source_page_id=page_id,
                                  source_sha256=page_scope[page_id], revision_digest=row['revision_digest'],
                                  reference_digest=reference_digest, predicted=True,
                                  matched_reference_id=pairs.get(candidate_id), exact_event_correct=candidate_id in pairs,
                                  score=row['score'], gate_passed=row['gate_passed'], hard_violation=row['hard_violation'],
                                  review_eligible=row['review_eligible'], unresolved_soft_issue=row['unresolved_soft_issue'],
                                  harmful_final_state_by_tau=tuple(outcomes[tau].get(candidate_id, False) if calendar_row_scope is None
                                                                   else False for tau in TAU_GRID)))
    for reference_id, page_id in references_by_scope.items():
        rows.append(DevelopmentRow(ledger_id=reference_id, source_page_id=page_id,
                                  source_sha256=page_scope[page_id], revision_digest=digest(['gold', reference_id, reference_digest]),
                                  reference_digest=reference_digest, predicted=False, exact_event_correct=False,
                                  score=None, gate_passed=False, hard_violation=False, review_eligible=False,
                                  harmful_final_state_by_tau=tuple(outcomes[tau].get(reference_id, False) if calendar_row_scope is None
                                                                   else False for tau in TAU_GRID)))
    if calendar_row_scope is not None:
        for row_id, page_id in sorted(calendar_row_scope.items()):
            rows.append(DevelopmentRow(ledger_id='calendar:'+row_id, source_page_id=page_id,
                source_sha256=page_scope[page_id], revision_digest=digest(['calendar', row_id, oracle_digest]),
                reference_digest=reference_digest, predicted=False, exact_event_correct=False,
                score=None, gate_passed=False, hard_violation=False, review_eligible=False,
                harmful_final_state_by_tau=tuple(outcomes[tau][row_id] for tau in TAU_GRID)))
    for page_id in sorted(page_scope.keys() - {r.source_page_id for r in rows}):
        rows.append(DevelopmentRow(ledger_id='page:'+page_id, source_page_id=page_id,
            source_sha256=page_scope[page_id], revision_digest=digest(['empty-page', page_id, reference_digest]),
            reference_digest=reference_digest, predicted=False, exact_event_correct=False,
            score=None, gate_passed=False, hard_violation=False, review_eligible=False,
            harmful_final_state_by_tau=(False,)*len(TAU_GRID)))
    evidence = {row.source_page_id for row in rows}
    if evidence != page_scope.keys():
        raise ValueError('Full run needs a source-backed evaluation unit on every development page')
    return DevelopmentCandidate(configuration=configuration, reference_count=len(references), rows=tuple(rows)), metrics


def assemble_grid(candidates, pre01_report):
    if pre01_report.status != 'READY' or pre01_report.verified_reference_sessions <= 0:
        raise ValueError('Authentic PRE-02 requires a verified and nonempty PRE-01 reference')
    registry = Counter(tuple(round(value * 10000) for value in candidate.configuration.parameter_tuple()) for candidate in candidates)
    names = ('wX', 'wR', 'wC', 'omission_cost', 'P01_weight', 'P02_weight', 'wP')
    if (set(registry) != documented_axes() or any(count != 1 for count in registry.values())
            or any(candidate.configuration.parameter_order != names or candidate.configuration.provider_id != 'spring2026-capped-m4-features-v1'
                   for candidate in candidates)):
        raise ValueError('Expected the complete exact D5 registry of 8,316 unique configurations')
    return DevelopmentInput(origin='AUTHENTIC', partition='development',
                            pre01_artifact_digest=digest(pre01_report.model_dump(mode='json')), candidates=tuple(candidates))
