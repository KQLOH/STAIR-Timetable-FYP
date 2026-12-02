"""Operational grounded-provider orchestration; not the registered RQ4 experiment.

The provider selects structured facts/windows. Displayed wording is rendered
locally, so arbitrary provider prose cannot smuggle unsupported factual claims.
No source text, identity, credentials or course labels enter its input.
"""
import asyncio
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from typing import Literal

from pydantic import Field
from fastapi.concurrency import run_in_threadpool
from backend.models.evidence import ContractModel
from backend.analysis.service import analyze, SETTINGS
from backend.reconstruction.models import digest

PROMPT = ('p1a_grounded_recommendation_v1: Return only JSON with claims, recommendations, no_window. '
          'claims is a list of {fact_id,value}, copied exactly from supplied facts. '
          'recommendations is a list of {window_id,activity}, where activity is STUDY or PROJECT. '
          'Use only supplied non-overlapping windows and fact IDs. '
          'Set no_window true exactly when allowed_windows is empty. Do not add prose or other keys.')
PROMPT_DIGEST = digest(PROMPT)


class Claim(ContractModel):
    fact_id: str = Field(max_length=20)
    value: object


class Suggestion(ContractModel):
    window_id: str = Field(max_length=20)
    activity: Literal['STUDY', 'PROJECT']


class ProviderOutput(ContractModel):
    claims: tuple[Claim, ...] = Field(max_length=30)
    recommendations: tuple[Suggestion, ...] = Field(max_length=12)
    no_window: bool = Field(strict=True)


SAFE_FACTS = {'observed_scheduled_hours', 'normalized_session_count', 'hours_by_day',
              'day_event_distribution', 'tied_busiest_active_days', 'tied_lightest_active_days',
              'earliest_latest_observed', 'occupancy_intervals', 'total_scope_workload_hours'}


def provider_input(request, result):
    facts = [{'fact_id': 'F'+str(i), 'type': f['type'], 'value': deepcopy(f['value'])}
             for i, f in enumerate(result['facts']) if f['type'] in SAFE_FACTS and f['status'] == 'COMPUTED']
    windows = [{'window_id': 'W'+str(i), **r['window']} for i, r in enumerate(result['recommendations'])
               if r['type'] == 'OPTIONAL_STUDY_WINDOW'][:12]
    busy = next((f['value'] for f in result['facts'] if f['type'] == 'occupancy_intervals'), [])
    return {'prompt_key': 'p1a_grounded_recommendation_v1',
            'scope': {k: request.scope.model_dump(mode='json')[k] for k in ('start', 'end', 'timezone')},
            'facts': facts, 'busy_intervals': deepcopy(busy), 'allowed_windows': windows,
            'availability_intervals': [a.model_dump(mode='json') for a in request.availability],
            'buffer_minutes': SETTINGS['buffer_minutes'],
            'term_bounds': {'start': request.context.term.start.isoformat(), 'end': request.context.term.end.isoformat()}
                if request.context.term else None}


def validate_output(raw, payload):
    answer = ProviderOutput.model_validate(raw)
    facts = {f['fact_id']: f for f in payload['facts']}
    windows = {w['window_id']: w for w in payload['allowed_windows']}
    if answer.no_window != (not windows):
        raise ValueError('Unsupported no-window claim')
    ids = [c.fact_id for c in answer.claims]
    if len(set(ids)) != len(ids): raise ValueError('Duplicate claims')
    for claim in answer.claims:
        if claim.fact_id not in facts or digest(claim.value) != digest(facts[claim.fact_id]['value']):
            raise ValueError('Unsupported fact')
    chosen = [r.window_id for r in answer.recommendations]
    if len(set(chosen)) != len(chosen) or any(w not in windows for w in chosen):
        raise ValueError('Unsupported window')
    if windows and not chosen: raise ValueError('Feasible-window response omitted all recommendations')
    intervals = [(datetime.fromisoformat(windows[w]['start']), datetime.fromisoformat(windows[w]['end'])) for w in chosen]
    # Recheck actual temporal geometry, even when an ID is in the allowlist.
    # A stale/corrupt allowlist must not make a conflicting window valid.
    buffer_minutes = payload.get('buffer_minutes', SETTINGS['buffer_minutes'])
    if type(buffer_minutes) is not int or not 0 <= buffer_minutes <= 1440:
        raise ValueError('Invalid window buffer')
    def interval(value):
        start, end = (datetime.fromisoformat(value[k]) for k in ('start', 'end'))
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError('Invalid window interval')
        return start, end
    busy = [interval(w) for w in payload['busy_intervals']]
    available = [interval(w) for w in payload.get('availability_intervals', [])]
    # Availability may be broader than the attested analysis/term horizon.
    # Recheck the horizon even if a stale allowlist contains a valid window ID.
    scope = payload.get('scope')
    horizons = []
    if scope is not None:
        try:
            zone = ZoneInfo(scope['timezone'])
            for bounds in (scope, payload.get('term_bounds')):
                if bounds is None: continue
                first, last = (date.fromisoformat(bounds[k]) for k in ('start','end'))
                if last < first or last == date.max: raise ValueError('Invalid recommendation horizon')
                horizons.append((datetime.combine(first,time.min,zone),
                    datetime.combine(last+timedelta(days=1),time.min,zone)))
        except (KeyError,TypeError,ValueError) as exc:
            raise ValueError('Invalid recommendation horizon') from exc
    for start, end in intervals:
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError('Invalid selected interval')
        if any(max(start,a-timedelta(minutes=buffer_minutes)) < min(end,b+timedelta(minutes=buffer_minutes)) for a,b in busy):
            raise ValueError('Selected window conflicts with buffered classes')
        if 'availability_intervals' in payload and not any(a <= start and end <= b for a,b in available):
            raise ValueError('Selected window exceeds availability')
        if any(not (a <= start and end <= b) for a,b in horizons):
            raise ValueError('Selected window exceeds analysis or term horizon')
    if any(max(a, c) < min(b, d) for i, (a, b) in enumerate(intervals) for c, d in intervals[:i]):
        raise ValueError('Overlapping recommendations')
    return {'claims': [facts[c.fact_id] for c in answer.claims],
            'recommendations': [{**windows[r.window_id], 'activity': r.activity,
                'explanation': ('Optional study time' if r.activity == 'STUDY' else 'Optional project time')+
                    ' within your declared availability and outside the checked classes and buffer.'}
                for r in answer.recommendations], 'no_window': answer.no_window}


class GroundedAnalyser:
    def __init__(self, provider=None): self.provider = provider

    async def run(self, request, authority=None, *, allow_provider=False):
        # Registered research inputs continue through their separate frozen protocol.
        if request.profile == 'registered': raise ValueError('REGISTERED_ANALYSIS_CONFIGURATION_NOT_READY')
        result = await run_in_threadpool(analyze, request, authority)
        # A fallback must be facts-only, not development recommendations disguised as C1.
        delivered = deepcopy(result)
        delivered['recommendations'] = []
        delivered['recommendation_status'] = 'FACTS_ONLY'
        delivered['grounded'] = {'status': 'NOT_EXECUTED', 'reason': None, 'external_calls': 0, 'provider_calls': 0,
                                'research_status': 'OPERATIONAL_NOT_REGISTERED_P1A', 'output': None}
        state = delivered['grounded']
        if not result['completeness']['trusted_complete']:
            state['reason'] = 'INDEPENDENT_COMPLETE_SCHEDULE_REQUIRED'
            return delivered
        if result['window_status'] == 'NOT_ASSESSED':
            state['reason'] = 'EXPLICIT_VALID_AVAILABILITY_REQUIRED'
            return delivered
        payload = provider_input(request, result)
        if not payload['allowed_windows']:
            # A proven empty feasible set is decided locally, without asking a
            # generator to invent a slot. No external consent or model is needed.
            state.update(status='VALIDATED', reason='DETERMINISTIC_NO_WINDOW',
                         output={'claims': [], 'recommendations': [], 'no_window': True})
            return delivered
        if not allow_provider:
            state['reason'] = 'EXPLICIT_PROVIDER_CONSENT_REQUIRED'
            return delivered
        if self.provider is None or not self.provider.ready():
            state['reason'] = 'APPROVED_PROVIDER_CONFIGURATION_REQUIRED'
            return delivered
        # Unknown providers retain the conservative external classification.
        # Explicit local implementations still require the same user consent.
        provider_external=getattr(self.provider,'execution_location',None)!='LOCAL'
        state.update(status='FALLBACK', reason='PROVIDER_OR_POSTCHECK_FAILED', external_calls=int(provider_external), provider_calls=1,
                     input_digest=digest(payload), prompt_digest=PROMPT_DIGEST)
        delivered['external_calls'] = provider_external
        delivered['provider_calls'] = 1
        try:
            # One attempt, total deadline. Provider transport also has an I/O timeout.
            raw = await asyncio.wait_for(self.provider.complete(deepcopy(payload)), timeout=30)
            checked = validate_output(raw, payload)
            if authority is None or not authority.assess(request)[0]:
                fresh = await run_in_threadpool(analyze, request, authority)
                fresh['recommendations'] = []
                fresh['recommendation_status'] = 'FACTS_ONLY'
                state['reason'] = 'COMPLETENESS_REVOKED_DURING_GENERATION'
                fresh.update(grounded=state, external_calls=provider_external, provider_calls=1)
                return fresh
            state.update(status='VALIDATED', reason=None, output=checked)
            delivered['recommendations'] = checked['recommendations']
            delivered['recommendation_status'] = 'VALIDATED_OPERATIONAL_GROUNDED_OUTPUT'
        except Exception:
            # Never return exception text: providers can echo secrets/source values.
            pass
        delivered['external_calls'] = provider_external
        return delivered
