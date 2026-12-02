"""Defence against corrupt allowlists and generator-dependent abstention."""
from copy import deepcopy
import unittest

from backend.analysis.grounded import GroundedAnalyser, provider_input, validate_output
from backend.analysis.models import Availability
from backend.analysis.service import analyze
from test_grounded_analysis import request, answer, FakeProvider
from test_m7_analysis import make, attest


class GroundedFeasibilityTests(unittest.TestCase):
    def setUp(self):
        q,a,_=request();self.payload=provider_input(q,analyze(q,a))

    def test_allowlisted_slot_still_rechecked_for_busy_overlap(self):
        payload=deepcopy(self.payload)
        payload['allowed_windows'][0].update(payload['busy_intervals'][0])
        with self.assertRaises(ValueError):validate_output(answer(payload),payload)

    def test_allowlisted_slot_outside_availability_is_rejected(self):
        payload=deepcopy(self.payload);payload['availability_intervals']=[]
        with self.assertRaises(ValueError):validate_output(answer(payload),payload)

    def test_naive_or_reversed_window_and_nonbool_abstention_are_rejected(self):
        for change in [{'start':'2026-01-05T08:00:00'}, {'end':'2026-01-04T07:00:00Z'}]:
            payload=deepcopy(self.payload);payload['allowed_windows'][0].update(change)
            with self.assertRaises(ValueError):validate_output(answer(payload),payload)
        raw=answer(self.payload);raw['no_window']='false'
        with self.assertRaises(ValueError):validate_output(raw,self.payload)


class DeterministicAbstentionTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_feasible_slot_does_not_call_or_require_generator(self):
        q=make().model_copy(update={'availability':(Availability(start='2026-01-05T09:00:00Z',end='2026-01-05T10:00:00Z'),)})
        q,a,_=attest(q)
        provider=FakeProvider(lambda _: (_ for _ in ()).throw(AssertionError('Must not call')))
        result=await GroundedAnalyser(provider).run(q,a)
        self.assertEqual(provider.calls,0)
        self.assertEqual(result['grounded']['reason'],'DETERMINISTIC_NO_WINDOW')
        self.assertTrue(result['grounded']['output']['no_window'])

