"""Synthetic mechanism and safety tests; no institutional or research approvals."""
import unittest
from backend.research.deferred_axis import compare_axis
from backend.research.group_risk_control import upper_failure_bound,select_group_threshold
from backend.research.native_source import cell_text
from backend.analysis.batched_ranking import BatchedRankingProvider

class Phase2Tests(unittest.TestCase):
    def test_native_crosscheck_detects_without_edit_or_authority(self):
        from types import SimpleNamespace
        from backend.research.source_crosscheck import crosscheck
        content={'course_name':'Physlcs'}
        group=SimpleNamespace(domains={'course_name':[SimpleNamespace(state='PRESENT',value='Physics')]})
        result=crosscheck(content,group)
        self.assertFalse(result['additional_gate_passed'])
        self.assertFalse(result['calendar_authority'])
        self.assertEqual(content,{'course_name':'Physlcs'})

    def test_ambiguous_native_text_is_not_promoted(self):
        from types import SimpleNamespace
        from backend.research.source_crosscheck import crosscheck
        group=SimpleNamespace(domains={'location':[SimpleNamespace(state='UNRESOLVED',value=None)]})
        self.assertFalse(crosscheck({'location':'Room1'},group)['additional_gate_passed'])

    def test_deferred_full_constructor_has_shared_body_and_no_calendar_authority(self):
        from types import SimpleNamespace
        from backend.research.deferred_reconstruction import construct
        node=lambda value:SimpleNamespace(state='PRESENT',value=value)
        group=SimpleNamespace(domains={'course_name':[node('Physics')],'day_of_week':[node(1)],
                                      'start_time':[node('11:00')],'end_time':[node('14:00')]})
        result=construct(group,{'slots':[1,3]},[('11:00','12:00'),('12:00','1:00'),('1:00','2:00')],same_day_axis_confirmed=True)
        for body in result['candidates'].values():self.assertEqual(body['course_name'],'Physics')
        self.assertEqual(result['candidates']['joint']['end_time'],'14:00')
        self.assertNotEqual(result['candidates']['independent']['end_time'],'14:00')
        self.assertFalse(result['calendar_authority'])

    def test_joint_axis_preserves_ambiguity_without_a_source_anchor(self):
        r=compare_axis([('8:00','9:00')],same_day_axis_confirmed=True)
        self.assertEqual(r['joint']['status'],'UNRESOLVED')
        self.assertEqual(r['joint']['solution_count_capped_at_two'],2)
        self.assertFalse(r['calendar_authority'])

    def test_no_default_meridiem_and_joint_noon_crossing(self):
        r=compare_axis([('11:00','12:00'),('12:00','1:00'),('1:00','2:00')],same_day_axis_confirmed=True)
        self.assertEqual(r['joint']['intervals'],[['11:00','12:00'],['12:00','13:00'],['13:00','14:00']])
        self.assertNotEqual(r['independent'],r['joint']['intervals'])
        self.assertNotEqual(r['interval_only'],r['joint']['intervals'])

    def test_clock_source_absence_not_guessed(self):
        self.assertEqual(compare_axis([('bad','9:00')],same_day_axis_confirmed=True)['joint']['reason'],'CLOCK_UNREADABLE')
        self.assertEqual(compare_axis([('8:00','9:00')])['joint']['reason'],'SAME_DAY_AXIS_NOT_ESTABLISHED')

    def test_risk_bound_and_insufficient_groups(self):
        self.assertAlmostEqual(upper_failure_bound(0,20),1-.05**(1/20))
        self.assertGreater(upper_failure_bound(1,20),upper_failure_bound(0,20))
        r=select_group_threshold([{'group':str(i),'correct':True,'score':1.} for i in range(20)], [.5,.6],independent_calibration=True)
        self.assertIsNone(r['selected'])
        self.assertGreater(r['best_case_zero_error_groups_required'],20)

    def test_exposed_scores_cannot_gain_certificate(self):
        r=select_group_threshold([{'group':str(i),'correct':True,'score':1.} for i in range(300)], [.5])
        self.assertTrue(r['table'][0]['numerically_feasible'])
        self.assertIsNone(r['selected'])

    def test_group_error_aggregation_and_invalid_counts(self):
        r=select_group_threshold([{'group':'a','correct':False,'score':1.}, {'group':'a','correct':True,'score':1.}], [.5])
        self.assertEqual(r['table'][0]['failed_groups'],1)
        for args in ((-1,2),(3,2),(1,2,0)):
            with self.assertRaises(ValueError):upper_failure_bound(*args)

    def test_native_cell_text_uses_geometry_not_reference(self):
        words=[{'text':'Physics','bbox':[2,2,20,6]},{'text':'D-1','bbox':[2,10,8,14]},
               {'text':'OUTSIDE','bbox':[50,2,70,6]}]
        self.assertEqual(cell_text(words,[0,0,30,20]),'Physics\nD-1')

    def test_matched_hybrid_keeps_ocr_headers_and_native_body(self):
        from backend.research.native_source import native_body_tokens
        class Page:
            width=100;height=100
            def extract_words(self,**kwargs):
                return [{'text':'NATIVE_HEADER','x0':1,'x1':20,'top':1,'bottom':10},
                        {'text':'NATIVE_BODY','x0':11,'x1':40,'top':31,'bottom':40}]
            def extract_text(self):return 'NATIVE_HEADER NATIVE_BODY'
        shared={'page_id':'synthetic','width':100,'height':100,'tokens':[
            {'token_id':'h','text':'OCR_HEADER','bbox':[1,1,20,10],'confidence':.7},
            {'token_id':'b','text':'OCR_BODY','bbox':[11,31,40,40],'confidence':.6}]}
        result=native_body_tokens(Page(),shared,{'regions':[{'bbox':[10,30,50,60]}]})
        self.assertEqual([w['text'] for w in result['tokens']],['OCR_HEADER','NATIVE_BODY'])
        self.assertEqual(result['tokens'][0]['confidence'],.7)
        self.assertIsNone(result['tokens'][1]['confidence'])

    def test_model_readiness_requires_actual_prewarm(self):
        p=BatchedRankingProvider('.')
        self.assertFalse(p.ready())
        with self.assertRaisesRegex(RuntimeError,'NOT_WARMED'):
            p.complete_sync({'allowed_windows':[{'window_id':'synthetic'}]})

    def test_native_route_binding_excludes_header_evidence(self):
        from test_m4_reconstruction import packet,SINGLE
        from backend.reconstruction.candidates import build_graph
        from backend.reconstruction.models import development_settings
        from backend.research.native_source import bind_native_routes
        graph=build_graph(packet(SINGLE),development_settings())
        bound=bind_native_routes(graph)
        ids={e.evidence_id:e for e in bound.evidence}
        for group in bound.groups:
            for node in group.domains['course_name']:
                if node.state=='PRESENT':
                    self.assertIsNone(node.confidence)
                    self.assertTrue(all(ids[e].route=='native_pdf' for e in node.evidence_ids))
