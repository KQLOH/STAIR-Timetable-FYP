"""Recovery contract tests with invented text; no dataset labels or approvals."""
import unittest
from backend.reconstruction.models import development_settings,Graph,digest
from backend.reconstruction.candidates import build_graph
from backend.research.source_recovery import recover_frame
from test_m4_reconstruction import packet

class RecoveryTests(unittest.TestCase):
    def fixture(self):
        p=packet('CS101 Monday 09:00-10:00 course name: Physlcs')
        graph=build_graph(p,development_settings())
        group=graph.groups[0]
        fields=dict(group.domains);body=[]
        for node in fields['course_name']:
            body.append(node.model_copy(update={'value':'Physics','raw':'Physics'}) if node.state=='PRESENT' else node)
        fields['course_name']=tuple(body)
        native_group=group.model_copy(update={'group_id':'recovered-group','domains':fields})
        evidence=tuple(e.model_copy(update={'route':'native_pdf','raw_text':e.raw_text.replace('Physlcs','Physics')}) for e in graph.evidence)
        native=graph.model_copy(update={'groups':(native_group,),'evidence':evidence})
        frame={'sealed_stacked_graph':graph.model_dump(mode='json'),'authority_by_group':{group.group_id:{'source_session_id':'synthetic'}}}
        witness={'raw':'CS101 Monday 09:00-10:00 course name: Physics','page':1,'bbox':{'x0':0,'y0':0,'x1':100,'y1':30,'coordinate_space':'PIXELS'},'parser_agreement':True}
        return frame,native,{group.group_id:native_group.group_id},{group.group_id:witness}

    def test_recovery_retains_history_without_mutating_original_or_approval(self):
        frame,native,links,witness=self.fixture();before=digest(frame)
        result=recover_frame(frame,native,links,witness,source_pdf_sha256='a'*64)
        self.assertEqual(digest(frame),before)
        self.assertTrue(result['source_recovery']['history'][0]['recovered'])
        self.assertIsNotNone(result['source_recovery']['history'][0]['previous_group'])
        self.assertFalse(result['source_recovery']['old_approvals_transferred'])
        self.assertFalse(result['source_recovery']['history'][0]['calendar_authority'])

    def test_parser_disagreement_refuses_recovery(self):
        frame,native,links,witness=self.fixture();next(iter(witness.values()))['parser_agreement']=False
        result=recover_frame(frame,native,links,witness,source_pdf_sha256='a'*64)
        self.assertFalse(result['source_recovery']['history'][0]['recovered'])

    def test_native_value_not_in_source_is_rejected(self):
        frame,native,links,witness=self.fixture();next(iter(witness.values()))['raw']='No matching course'
        result=recover_frame(frame,native,links,witness,source_pdf_sha256='a'*64)
        self.assertFalse(result['source_recovery']['history'][0]['recovered'])

    def test_temporal_rewrite_cannot_hide_as_body_recovery(self):
        frame,native,links,witness=self.fixture();group=native.groups[0];fields=dict(group.domains)
        fields['start_time']=tuple(n.model_copy(update={'value':'08:00'}) if n.state=='PRESENT' else n for n in fields['start_time'])
        native=native.model_copy(update={'groups':(group.model_copy(update={'domains':fields}),)})
        result=recover_frame(frame,native,links,witness,source_pdf_sha256='a'*64)
        self.assertFalse(result['source_recovery']['history'][0]['recovered'])

    def test_source_capture_mismatch_is_rejected(self):
        frame,native,links,witness=self.fixture()
        native=native.model_copy(update={'source':native.source.model_copy(update={'content_sha256':'b'*64})})
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):
            recover_frame(frame,native,links,witness,source_pdf_sha256='a'*64)
