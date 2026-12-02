"""Targeted hybrid contracts and matched-attribution validity; invented inputs."""
import unittest
from copy import deepcopy
from backend.analysis.hybrid_preference import rule_intent, optimise, deliver
from backend.research.safety_attribution import matched_headroom


def payload():
    return {'scope': {'start': '2026-05-04', 'end': '2026-05-05', 'timezone': 'Asia/Kuala_Lumpur'},
            'facts': [], 'busy_intervals': [{'start': '2026-05-04T09:00:00+08:00', 'end': '2026-05-04T10:00:00+08:00'},
                                          {'start': '2026-05-04T14:00:00+08:00', 'end': '2026-05-04T15:00:00+08:00'}],
            'availability_intervals': [{'start': '2026-05-04T08:00:00+08:00', 'end': '2026-05-04T18:00:00+08:00'},
                                       {'start': '2026-05-05T08:00:00+08:00', 'end': '2026-05-05T18:00:00+08:00'}],
            'allowed_windows': [{'window_id': 'W0', 'start': '2026-05-04T11:00:00+08:00', 'end': '2026-05-04T12:00:00+08:00'},
                                {'window_id': 'W1', 'start': '2026-05-05T08:00:00+08:00', 'end': '2026-05-05T09:00:00+08:00'},
                                {'window_id': 'W2', 'start': '2026-05-05T16:00:00+08:00', 'end': '2026-05-05T17:00:00+08:00'}],
            'buffer_minutes': 10, 'term_bounds': None}


class HybridTests(unittest.TestCase):
    def test_exact_objectives_have_distinct_source_supported_choices(self):
        p=payload()
        for intent,expected in [('EARLY','W1'),('LATE','W2'),('BETWEEN','W0'),('LIGHTEST_EARLY','W1'),('LIGHTEST_LATE','W2')]:
            self.assertEqual(optimise(p,intent)['raw']['recommendations'][0]['window_id'],expected)

    def test_inference_does_not_confirm_itself(self):
        self.assertEqual(deliver(payload(),{'intent':'LATE'})['status'],'PREFERENCE_CONFIRMATION_REQUIRED')
        self.assertEqual(deliver(payload(),{'intent':'LATE'},confirmed_intent='EARLY')['status'],'PREFERENCE_CONFIRMATION_REQUIRED')
        self.assertEqual(deliver(payload(),{'intent':'LATE'},confirmed_intent='LATE')['status'],'VALIDATED')
        self.assertFalse(deliver(payload(),{'intent':'LATE'},confirmed_intent='LATE')['calendar_authority'])

    def test_unknown_requires_clarification(self):
        self.assertEqual(deliver(payload(),{'intent':'UNKNOWN'},confirmed_intent='UNKNOWN')['status'],'CLARIFICATION_REQUIRED')
        with self.assertRaisesRegex(ValueError,'CLARIFICATION'):
            optimise(payload(),'UNKNOWN')

    def test_policy_never_bypasses_buffer_or_allowlist_validation(self):
        p=payload();p['allowed_windows'][0]['start']='2026-05-04T10:05:00+08:00'
        with self.assertRaisesRegex(ValueError,'buffered'):
            optimise(p,'BETWEEN')

    def test_corrupt_empty_allowlist_is_not_accepted_as_no_window(self):
        p=payload();p['allowed_windows']=[]
        with self.assertRaisesRegex(ValueError,'FEASIBLE_SOURCE_SLOT'):
            optimise(p,'EARLY')
        p['availability_intervals']=[]
        self.assertTrue(optimise(p,'EARLY')['raw']['no_window'])

    def test_comparator_handles_negation_and_unsupported_inputs(self):
        self.assertEqual(rule_intent('Avoid mornings; choose later.'),'LATE')
        self.assertEqual(rule_intent('Study between my classes.'),'BETWEEN')
        self.assertEqual(rule_intent('Choose a library near my friend.'),'UNKNOWN')
        self.assertEqual(rule_intent('Both morning and evening please.'),'UNKNOWN')

    def test_inputs_immutable(self):
        p=payload();before=deepcopy(p);optimise(p,'LIGHTEST_EARLY');self.assertEqual(p,before)


class AttributionTests(unittest.TestCase):
    def test_no_floor_headroom_is_not_superiority(self):
        groups=[{'rows':[{'row_id':'r1','harmful':False}]}]
        result=matched_headroom(groups,groups)
        self.assertTrue(result['floor_limited']);self.assertFalse(result['strict_improvement_observed'])

    def test_unmatched_oracle_rows_fail(self):
        with self.assertRaisesRegex(ValueError,'UNMATCHED'):
            matched_headroom([{'rows':[{'row_id':'a','harmful':False}]}],[{'rows':[{'row_id':'b','harmful':False}]}])
