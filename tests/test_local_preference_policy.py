"""Constructed policy cases, independent of research pages and model weights."""
import json
import unittest

from backend.research.local_preference_policy import decide, safe_windows, workload_minutes


class PreferencePolicyTests(unittest.TestCase):
    def test_union_workload_does_not_double_count_overlaps(self):
        self.assertEqual(workload_minutes({0:[(600,660),(630,690),(600,660)]})[0],90)

    def test_wrong_preference_is_corrected_and_retains_proposal(self):
        busy={0:[(700,880)],1:[(700,760)]}
        result=decide({'W1':(0,540,600),'W2':(1,540,600)},busy,workload_minutes(busy),
            {'practice'},json.dumps({'window':'W1','action':'practice'}))
        self.assertEqual((result['window'],result['proposed_window'],result['corrected']),('W2','W1',True))

    def test_tie_break_is_independent_of_dictionary_order(self):
        options={'W2':(1,540,600),'W1':(0,540,600)}
        result=decide(options,{},[0]*7,{'practice'},'{"window":"W2","action":"practice"}')
        self.assertEqual(result['window'],'W1')

    def test_exact_buffer_boundary_passes_one_minute_inside_fails(self):
        self.assertEqual(set(safe_windows({'OK':(0,600,660),'BAD':(0,601,661)}, {0:[(675,735)]})),{'OK'})

    def test_duration_availability_and_types_are_checked(self):
        options={'short':(0,600,630),'outside':(0,540,600),'bool':(True,600,660),'OK':(0,600,660)}
        self.assertEqual(set(safe_windows(options,{},availability={0:[(600,720)]})),{'OK'})

    def test_empty_or_all_conflicting_options_abstain_without_using_model(self):
        for options,busy in [({},{}),({'W1':(0,600,660)},{0:[(620,680)]})]:
            result=decide(options,busy,workload_minutes(busy),{'practice'},'malformed-output')
            self.assertEqual(result['status'],'DETERMINISTIC_NO_WINDOW')
            self.assertFalse(result['model_output_used'])

    def test_corrupt_context_is_not_a_no_window_success(self):
        for busy,workload in [({0:[(660,600)]},[0]*7),({0:[(600,660)]},[0]*7),({'0':[]},[0]*7)]:
            result=decide({},busy,workload,{'practice'},None)
            self.assertEqual(result['status'],'INVALID_CONTEXT')

    def test_invalid_model_schema_and_conflicting_proposal_fail_closed(self):
        options={'W1':(0,540,600),'W2':(0,600,660)};busy={0:[(630,690)]}
        for raw in ['', '[]', '{"window":"W2","action":"practice"}',
                    '{"window":"W1","action":"practice","extra":"unsafe"}',
                    '{"window":null,"action":null}','{"window":"W1","action":"unsupported"}']:
            result=decide(options,busy,workload_minutes(busy),{'practice'},raw)
            self.assertEqual(result['status'],'INVALID_MODEL_OUTPUT')
            self.assertIsNone(result['window'])

    def test_invalid_buffer_cannot_disable_safety(self):
        with self.assertRaises(ValueError):safe_windows({}, {},minimum_buffer=-1)

