"""Exact, shared RQ2 development search on the existing finite decoder domains."""

from dataclasses import dataclass
from itertools import combinations
from math import prod
import time

from backend.models.event import CanonicalEvent, FieldState
from backend.reconstruction.adapter import canonical_event
from backend.reconstruction.constraints import feasible, timetable_findings, values
from backend.reconstruction.decoder import Budget, ExecutionAborted, SearchIncomplete, _options, components
from backend.reconstruction.models import EventGroup, FieldNode, Finding, Graph, Settings, digest
from backend.reconstruction.scoring import objective


MODES = ('constrained', 'unconstrained')
BOTH = 3


@dataclass(frozen=True, slots=True)
class Choice:
    selected: dict[str, FieldNode] | None
    findings: tuple[Finding, ...]
    tie: tuple[str, ...]
    scores: tuple[int, int]
    mask: int
    pair_signature: tuple


@dataclass(frozen=True)
class DecodedArm:
    events: tuple[CanonicalEvent, ...]
    findings: tuple[Finding, ...]
    groups: dict[str, str]
    objective_units: int
    assignments: tuple[tuple[EventGroup, Choice], ...]


@dataclass(frozen=True)
class MatchedResult:
    status: str
    graph_digest: str
    base_score_digest: str
    components: tuple[dict, ...]
    arms: dict[str, DecodedArm]
    elapsed_seconds: float


def _mask(findings):
    return sum(1 << arm for arm, mode in enumerate(MODES) if feasible(findings, mode))


def _pair_signature(selection):
    """Inputs to OWNERSHIP and C01 that can vary within one source group."""
    content = values(selection)
    occurrences = tuple(content.get(field) for field in (
        'date', 'day_of_week', 'start_time', 'end_time', 'end_day_offset',
    ))
    weeks = tuple(frozenset(content.get(field) or ()) for field in ('teaching_weeks', 'excluded_weeks'))
    units = frozenset(unit for node in selection.values() if not node.shared and node.state == FieldState.PRESENT
                      for unit in node.ownership_units)
    return occurrences, weeks, units


def _compile_domain(group, graph, settings, budget):
    choices, base_scores = [], []
    for selected, record, findings, tie in _options(group, graph, settings, budget):
        base_scores.append({'group_id': group.group_id, 'node_tuple': list(tie), 'score': record})
        if selected is None:
            mask, signature = BOTH, ()
        else:
            # The existing catalogue also detects conflicting ownership within a single event.
            local = timetable_findings([(group, selected)], graph)
            budget.charge(operations=len(selected) + len(local) + len(findings))
            mask = _mask([*findings, *local])
            signature = _pair_signature(selected)
        choices.append(Choice(selected, tuple(findings), tie,
                              tuple(objective(record, settings, mode) for mode in MODES), mask, signature))
    return choices, base_scores


def _compile_factors(groups, domains, graph, budget, metrics):
    """Store only pairs that can eliminate at least one locally feasible arm."""
    factors = {}
    for left, right in combinations(range(len(groups)), 2):
        cache = {}
        restricted = {}
        for a, first in enumerate(domains[left]):
            for b, second in enumerate(domains[right]):
                budget.charge()
                mask = first.mask & second.mask
                if not mask or first.selected is None or second.selected is None:
                    continue
                key = (first.pair_signature, second.pair_signature)
                if key not in cache:
                    # Group domains and context fix cohort, section and source fallback values.
                    findings = timetable_findings(
                        [(groups[left], first.selected), (groups[right], second.selected)], graph)
                    budget.charge(operations=len(first.selected) + len(second.selected) + len(findings))
                    cache[key] = _mask(findings)
                    metrics['catalogue_pair_evaluations'] += 1
                else:
                    metrics['pair_cache_hits'] += 1
                allowed = cache[key]
                if mask & ~allowed:
                    restricted[a, b] = allowed
        if restricted:
            factors[left, right] = restricted
    return factors


def _prefix_free(domain):
    ordered = sorted({choice.tie for choice in domain})
    return all(after[:len(before)] != before for before, after in zip(ordered, ordered[1:]))


def _independent_groups(domains, factors, prefix_free):
    # With prefix-free per-group keys, minimising the flattened tie key commutes
    # with solving disconnected groups in their original relative order.
    if not prefix_free:
        return [tuple(range(len(domains)))]
    edges = [set() for _ in domains]
    for left, right in factors:
        edges[left].add(right)
        edges[right].add(left)
    unseen = set(range(len(domains)))
    partitions = []
    while unseen:
        pending = [min(unseen)]
        visited = set()
        while pending:
            index = pending.pop()
            if index in unseen:
                unseen.remove(index)
                visited.add(index)
                pending.extend(edges[index] & unseen)
        partitions.append(tuple(sorted(visited)))
    return partitions


def _bounds(indices, domains, budget):
    # Ignore cross-group restrictions. This gives an optimistic remaining score
    # and, for that score, the smallest possible suffix key.
    result = [None] * len(indices) + [((0, ()), (0, ()))]
    for depth in range(len(indices) - 1, -1, -1):
        domain = domains[indices[depth]]
        tail = result[depth + 1]
        best = []
        for arm in range(len(MODES)):
            budget.charge(operations=len(domain))
            choice = min((c for c in domain if c.mask & (1 << arm)), key=lambda c: (-c.scores[arm], c.tie))
            score, tie = tail[arm]
            best.append((choice.scores[arm] + score, choice.tie + tie))
        result[depth] = tuple(best)
    return result


def _solve_partition(indices, domains, factors, prefix_free, budget, metrics):
    bounds = _bounds(indices, domains, budget)
    incoming = {right: [(left, factor) for (left, end), factor in factors.items() if end == right]
                for right in indices}
    incumbent = [None, None]
    path = {}

    def visit(depth, mask, scores, tie):
        for arm, best in enumerate(incumbent):
            if best is not None and mask & (1 << arm):
                budget.charge()
                suffix_score, suffix_tie = bounds[depth][arm]
                upper = scores[arm] + suffix_score
                best_score, best_tie, _ = best
                if upper < best_score or upper == best_score and prefix_free and tie + suffix_tie >= best_tie:
                    mask &= ~(1 << arm)
        if not mask:
            metrics['bound_prunes'] += 1
            return
        if depth == len(indices):
            metrics['complete_prefixes'] += 1
            for arm, best in enumerate(incumbent):
                if mask & (1 << arm) and (best is None or (-scores[arm], tie) < (-best[0], best[1])):
                    incumbent[arm] = (scores[arm], tie, dict(path))
            return
        index = indices[depth]
        for chosen, choice in enumerate(domains[index]):
            budget.charge(assignments=1)
            metrics['search_branch_attempts'] += 1
            allowed = mask & choice.mask
            for previous, factor in incoming[index]:
                if not allowed:
                    break
                budget.charge()
                allowed &= factor.get((path[previous], chosen), BOTH)
            if not allowed:
                metrics['constraint_prunes'] += 1
                continue
            path[index] = chosen
            visit(depth + 1, allowed, tuple(a + b for a, b in zip(scores, choice.scores, strict=True)),
                  tie + choice.tie)
            del path[index]

    visit(0, BOTH, (0, 0), ())
    if any(value is None for value in incumbent):
        raise SearchIncomplete('NO_FEASIBLE_ASSIGNMENT')
    return [result[2] for result in incumbent]


def decode_matched(graph: Graph, settings: Settings, *, clock=time.monotonic):
    """Search the unchanged candidate domains once with two independent objectives."""
    if digest(settings.model_dump(mode='json')) != graph.settings_digest:
        raise ValueError('Candidate graph and decoder settings differ')
    graph_digest = digest(graph.model_dump(mode='json'))
    started = clock()
    selected = [[], []]
    base_scores, ledger = [], []
    try:
        for groups in components(graph):
            budget = Budget(settings, clock, started)
            metrics = dict.fromkeys(('catalogue_pair_evaluations', 'pair_cache_hits', 'search_branch_attempts',
                                     'constraint_prunes', 'bound_prunes', 'complete_prefixes'), 0)
            entry = {'group_ids': [group.group_id for group in groups], 'reason': None}
            try:
                compiled = [_compile_domain(group, graph, settings, budget) for group in groups]
                domains = [domain for domain, _ in compiled]
                for _, scores in compiled:
                    base_scores.extend(scores)
                entry['legacy_cartesian_leaves'] = prod(len(domain) for domain in domains)
                entry['domain_sizes'] = [len(domain) for domain in domains]
                prefix_free = all(_prefix_free(domain) for domain in domains)
                factors = _compile_factors(groups, domains, graph, budget, metrics)
                partitions = _independent_groups(domains, factors, prefix_free)
                budget.charge(operations=len(groups) + 2 * len(factors))
                entry['factor_edges'] = len(factors)
                entry['independent_group_sizes'] = [len(part) for part in partitions]
                if any(len(part) > settings.max_component_groups for part in partitions):
                    raise SearchIncomplete('COMPONENT_GROUP_CAP')
                winners = [_solve_partition(part, domains, factors, prefix_free, budget, metrics)
                           for part in partitions]
                for arm in range(len(MODES)):
                    chosen = {index: option for winner in winners for index, option in winner[arm].items()}
                    selected[arm].extend((groups[index], domains[index][chosen[index]])
                                         for index in range(len(groups)))
                entry['status'] = 'OPTIMAL_IN_RETAINED_DOMAIN'
            except SearchIncomplete as exc:
                # Both arms withhold this coarse component, even if one has an incumbent.
                entry.update(status='SEARCH_INCOMPLETE', reason=str(exc))
            ledger.append({**entry, **metrics, 'assignments_visited': budget.assignments, 'operations': budget.operations})
    except ExecutionAborted:
        return MatchedResult('EXECUTION_ABORTED', graph_digest, digest(base_scores), tuple(ledger), {}, clock() - started)

    arms = {}
    for arm, mode in enumerate(MODES):
        chosen = [(group, option) for group, option in selected[arm] if option.selected is not None]
        findings = [finding for _, option in chosen for finding in option.findings]
        findings.extend(timetable_findings([(group, option.selected) for group, option in chosen], graph))
        distinct = {digest(finding.model_dump(mode='json')): finding for finding in findings}
        ordered = tuple(distinct[key] for key in sorted(distinct))
        bound = [(group, canonical_event(group, option.selected, graph, mode, ordered))
                 for group, option in sorted(chosen, key=lambda pair: pair[0].group_id)]
        arms[mode] = DecodedArm(tuple(event for _, event in bound), ordered,
                                {event.candidate_id: group.group_id for group, event in bound},
                                sum(option.scores[arm] for _, option in selected[arm]), tuple(selected[arm]))
    status = ('SEARCH_INCOMPLETE' if any(row['status'] == 'SEARCH_INCOMPLETE' for row in ledger)
              else 'COMPLETE_FINITE_SEARCH')
    return MatchedResult(status, graph_digest, digest(base_scores), tuple(ledger), arms, clock() - started)
