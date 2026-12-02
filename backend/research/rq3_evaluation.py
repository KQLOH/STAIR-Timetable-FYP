"""Frozen R003 policy ledger and reconciliation for the isolated research sandbox."""

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from backend.calendar.access import CalendarAccess
from backend.calendar.mapping import map_event
from backend.calendar.models import CalendarError, CalendarPayload
from backend.calendar.sandbox import LocalSandbox, UNRESOLVED
from backend.models.event import CanonicalEvent
from backend.reconstruction.models import digest
from backend.research.spring2026_execution import payload_digest
from backend.review.auth import TrustedHostAuthority
from backend.review.selection import REVIEW_FLOOR, TAU_GRID


@dataclass(frozen=True)
class ReferenceTarget:
    oracle_id: str
    stable_key: str
    kind: str
    expected_digest: str | None

    def __post_init__(self):
        if self.kind not in {'EVENT', 'NO_ACTION'} or (self.kind == 'EVENT') != bool(self.expected_digest):
            raise ValueError('INVALID_REFERENCE_TARGET')
        if not self.oracle_id or not self.stable_key:
            raise ValueError('MISSING_REFERENCE_IDENTITY')


@dataclass(frozen=True)
class LedgerRow:
    row_id: str
    group_id: str
    target: ReferenceTarget
    event: CanonicalEvent | None
    proposal: CalendarPayload | None
    representation_refusal: str | None
    reconstruction_status: str
    score: float | None = None
    gate_passed: bool = False
    unresolved_soft_issue: bool = False
    review_eligible: bool = False
    hard_violation: bool = False
    error: int = field(init=False)

    def __post_init__(self):
        if self.target.kind == 'NO_ACTION':
            wrong = self.event is not None
        else:
            wrong = self.proposal is None or payload_digest(self.proposal) != self.target.expected_digest
        object.__setattr__(self, 'error', int(wrong))

    def route(self, tau):
        if not self.event or not self.gate_passed or self.hard_violation or self.score is None:
            return 'ABSTAIN'
        if not self.unresolved_soft_issue and self.score >= tau:
            return 'ACCEPT'
        return 'REVIEW' if self.review_eligible and self.score >= REVIEW_FLOOR else 'ABSTAIN'


def build_ledger(decoded, page_id, targets_by_group, *, excluded_groups=()):
    """Bind targets by pre-policy group lineage. Missing source groups remain separate misses."""
    pre = decoded['predecision']
    groups = set(pre['group_ids'])
    excluded = set(excluded_groups)
    if len(groups) != len(pre['group_ids']) or excluded - groups:
        raise ValueError('INVALID_FROZEN_GROUPS')
    if set(targets_by_group) != groups - excluded:
        raise ValueError('GROUP_ORACLE_BINDING_INCOMPLETE')
    targets = tuple(targets_by_group.values())
    if len({t.oracle_id for t in targets}) != len(targets) or len({t.stable_key for t in targets}) != len(targets):
        raise ValueError('GROUP_ORACLE_BINDING_NOT_ONE_TO_ONE')
    candidates = pre['candidate_groups']
    routing = {r['ledger_id']: r for r in decoded['routing']}
    if len(routing) != len(decoded['routing']) or set(routing) != {e.candidate_id for e in decoded['events']}:
        raise ValueError('INVALID_ROUTING_BINDING')
    by_group = {candidates[event.candidate_id]: event for event in decoded['events']}
    if len(by_group) != len(routing):
        raise ValueError('MULTIPLE_PROPOSALS_FOR_ONE_GROUP')
    if set(by_group) - groups:
        raise ValueError('PROPOSAL_OUTSIDE_LEDGER')

    rows = []
    for group_id, target in targets_by_group.items():
        event = by_group.get(group_id)
        refusal = None
        proposal = None
        status = pre['group_status'].get(group_id, decoded['status'])
        if event is None:
            refusal = 'SEARCH_INCOMPLETE' if status in {'SEARCH_INCOMPLETE', 'EXECUTION_ABORTED'} else 'NO_PROPOSED_EVENT'
        elif status in {'SEARCH_INCOMPLETE', 'EXECUTION_ABORTED'}:
            refusal = 'SEARCH_INCOMPLETE'
        else:
            try:
                proposal = map_event(decoded['bundle'], event)
            except CalendarError as error:
                refusal = error.code
        route = routing[event.candidate_id] if event else {}
        rows.append(LedgerRow(
            row_id=digest([page_id, group_id]), group_id=group_id, target=target, event=event,
            proposal=proposal, representation_refusal=refusal, reconstruction_status=status,
            score=route.get('score'), gate_passed=route.get('gate_passed', False),
            unresolved_soft_issue=route.get('unresolved_soft_issue', False),
            review_eligible=route.get('review_eligible', False),
            hard_violation=route.get('hard_violation', False),
        ))
    return tuple(sorted(rows, key=lambda row: row.row_id))


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


def matched_volume(rows, tau):
    """Use all rows, with exact integer comparisons and policy-independent ordering."""
    rows = tuple(sorted(rows, key=lambda row: row.row_id))
    row_ids = tuple(row.row_id for row in rows)
    if len(set(row_ids)) != len(rows):
        raise ValueError('DUPLICATE_LEDGER_ROWS')
    errors = np.array([row.error for row in rows], dtype=np.uint8)
    n = len(rows)
    total = int(errors.sum())

    def point(threshold):
        routes = [row.route(threshold) for row in rows]
        accepted = [i for i, route in enumerate(routes) if route == 'ACCEPT']
        wrong, k = int(errors[accepted].sum()), len(accepted)
        return {'tau': threshold, 'accepted': k, 'incorrect_accepted': wrong,
                'accepted_hard_violations': sum(rows[i].hard_violation for i in accepted),
                'coverage': _rate(k, n), 'risk': _rate(wrong, k),
                'routing': dict(Counter(routes))}

    selected = point(tau)
    k, wrong = selected['accepted'], selected['incorrect_accepted']
    generator = np.random.Generator(np.random.PCG64(20260907))
    rankings = np.array([generator.permutation(n) for _ in range(1000)], dtype=np.uint32)
    comparator = errors[rankings[:, :k]].sum(axis=1) if k else None
    result = {
        'common_rows': n, 'total_incorrect': total, 'expected_equal_volume_risk': _rate(total, n),
        'operating_point': selected, 'curve': [point(threshold) for threshold in TAU_GRID],
        'below_expected_risk': bool(k and wrong * n < total * k),
        'strict_mc_wins': int((comparator > wrong).sum()) if k else None,
        'mc_risk_quantiles': np.quantile(comparator / k, [.025, .5, .975]).tolist() if k else None,
        'draws': len(rankings), 'seed': 20260907,
    }
    return result, row_ids, rankings


class _FixtureAuthority:
    """The local sandbox authorises the exact frozen experimental packet only."""

    def __init__(self, bundle):
        self.expected = digest(bundle.model_dump(mode='json'))

    def authorizes(self, bundle):
        return digest(bundle.model_dump(mode='json')) == self.expected


def _states(entries, keys):
    return {entry.entry_id: entry for entry in entries if entry.managed and entry.payload.stable_key in keys}


def _assess_state(row, before, after, operation, outcome, reconciled):
    unresolved = ((outcome is not None and reconciled is None)
                  or (reconciled is not None and reconciled.status in UNRESOLVED))
    key = row.target.stable_key
    rows_after = _states(after.entries, {key})
    keyed_operation = operation and operation.stable_key
    changed_other = bool(outcome and keyed_operation and keyed_operation != key
                         and _states(before.entries, {keyed_operation}) != _states(after.entries, {keyed_operation}))
    if row.target.kind == 'EVENT':
        correct = len(rows_after) == 1 and payload_digest(next(iter(rows_after.values())).payload) == row.target.expected_digest
    else:
        correct = rows_after == _states(before.entries, {key})
    harmful = unresolved or changed_other or not correct
    return bool(harmful), bool(unresolved), digest(
        {entry_id: payload_digest(entry.payload) for entry_id, entry in rows_after.items()})


def sandbox_arm(directory, bundle, rows, initial_entries, tau, *, forced, forced_refused_context=()):
    """Execute the same approved local sequence for either arm and read the final state."""
    if directory.exists():
        raise ValueError('EXPERIMENT_REQUIRES_FRESH_SANDBOX')
    sandbox_id = 'test:rq3-targeted-development'
    host = TrustedHostAuthority()
    actor, _ = host.issue('source-reference-experiment-script', {'read'})
    access = CalendarAccess(host)
    access.enrol(actor, sandbox_id, {'read', 'preview', 'approve', 'execute', 'reconcile'})
    store = LocalSandbox(directory, sandbox_id, access, test_only=True, candidate_order=True)
    if initial_entries:
        with store.journal.locked():
            state, _ = store.journal.load()
            state['entries'] = {entry.entry_id: entry.model_dump(mode='json') for entry in initial_entries}
            store.journal.append(state, 'SOURCE_REFERENCE_INITIAL_SNAPSHOT', actor.actor_id)
    before = store.snapshot(actor)
    intents = tuple(row for row in rows if forced or row.route(tau) == 'ACCEPT')
    events = tuple(row.event for row in intents if row.event is not None)
    if forced:
        if any(event.identity.stable_key for event in forced_refused_context):
            raise ValueError('OUT_OF_LEDGER_CONTEXT_REQUIRES_UNRESOLVED_IDENTITY')
        events += tuple(forced_refused_context)
    proposal_bundle = bundle.model_copy(update={'packet': bundle.packet.model_copy(update={'events': events})})
    store.fixtures = _FixtureAuthority(proposal_bundle)
    plan = store.preview(proposal_bundle, actor)
    context_ids = {event.candidate_id for event in forced_refused_context}
    if any(op.candidate_id in context_ids
           and op.action != 'BLOCKED' for op in plan.operations):
        raise ValueError('UNBOUND_CONTEXT_WAS_NOT_REFUSED')
    approval = None
    refusal = None
    outcomes = reconciled = ()
    try:
        approval = store.approve(plan.preview_digest, actor)
    except CalendarError as error:
        refusal = error.code
    if approval:
        outcomes = store.execute(approval.approval_id, actor)
        reconciled = store.reconcile(approval.approval_id, actor)
    after = store.snapshot(actor)
    repeat = ()
    if any(op.action in {'CREATE', 'UPDATE'} and item.status == 'CONFIRMED'
           for item in reconciled for op in plan.operations if op.operation_key == item.operation_key):
        repeat = store.execute(approval.approval_id, actor)
        if store.snapshot(actor).checksum() != after.checksum():
            raise ValueError('IDEMPOTENCE_CHANGED_PRIMARY_SNAPSHOT')
    operations = {op.candidate_id: op for op in plan.operations if op.candidate_id}
    issued = {item.operation_key: item for item in outcomes}
    final = {item.operation_key: item for item in reconciled}
    intent_ids = {row.row_id for row in intents}
    ledger = []
    for row in rows:
        operation = operations.get(row.event.candidate_id) if row.event else None
        submission = issued.get(operation.operation_key) if operation else None
        observed = final.get(operation.operation_key) if operation else None
        harmful, unresolved, observed_digest = _assess_state(row, before, after, operation, submission, observed)
        mutation = bool(operation and operation.action in {'CREATE', 'UPDATE'}
                        and observed and observed.status == 'CONFIRMED')
        intended = row.row_id in intent_ids
        ledger.append({
            'row_id': row.row_id, 'oracle_id': row.target.oracle_id, 'reference_target': row.target.kind,
            'reference_digest': row.target.expected_digest, 'error': row.error,
            'route': 'FORCED' if forced else row.route(tau), 'intent': intended,
            'representation_refusal': row.representation_refusal,
            'operation': operation.action if operation else None,
            'adapter_reasons': operation.reason_codes if operation else (),
            'issued': bool(submission), 'successful_mutation': mutation,
            'unsafe_mutation': bool(mutation and (row.error or harmful)),
            'reconciliation': observed.status if observed else ('UNRESOLVED' if unresolved else 'SNAPSHOT_CONFIRMED'),
            'observed_digest': observed_digest, 'harmful': harmful,
        })
    reference_keys = {row.target.stable_key for row in rows}
    other_keys = {entry.payload.stable_key for entry in (*before.entries, *after.entries)} - reference_keys
    mutations = sum(row['successful_mutation'] for row in ledger)
    unsafe = sum(row['unsafe_mutation'] for row in ledger)
    return {
        'ledger': ledger, 'snapshot_before': before.checksum(), 'snapshot_after': after.checksum(),
        'target_digest': digest([(row.row_id, row.target.__dict__) for row in rows]),
        'approval': bool(approval), 'approval_refusal': refusal, 'harmful': sum(row['harmful'] for row in ledger),
        'issued_requests': len(issued), 'mutations': mutations, 'unsafe_mutations': unsafe,
        'UMR': _rate(unsafe, mutations), 'repeat_count': len(repeat),
        'idempotent': all(item.duplicate_submission for item in repeat) if repeat else None,
        'unbound_forced_context_refusals': sum(op.candidate_id in context_ids for op in plan.operations),
        'background_state_changed': _states(before.entries, other_keys) != _states(after.entries, other_keys),
    }
