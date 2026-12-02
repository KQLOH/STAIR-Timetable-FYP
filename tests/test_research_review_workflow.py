"""Invented review submissions verify integrity; never human evidence."""
import unittest
from tools.research_review_workflow import validate_export
from tools.research_resolution_analysis import precision


class ReviewWorkflowTests(unittest.TestCase):
    def fixture(self,kind='claims'):
        expected={'binding_id':'invented','role':'test','kind':kind,'items':[{'item_id':'u1','semantic_type':'critical_recommendation_window'}]}
        return expected,{'binding_id':'invented','role':'test','answers':[]}

    def test_blank_stays_incomplete(self):
        e,p=self.fixture();r=validate_export(p,e);self.assertEqual(r['filled'],0);self.assertEqual(r['missing_items'],['u1']);self.assertFalse(r['automatic_approval_created'])

    def test_wrong_version_and_duplicate_unit_rejected(self):
        e,p=self.fixture();p['binding_id']='other'
        with self.assertRaisesRegex(ValueError,'WRONG_SOURCE'):validate_export(p,e)
        p['binding_id']='invented';p['answers']=[{'item_id':'u1','value':''}]*2
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):validate_export(p,e)

    def test_negative_critical_judgement_cannot_avoid_critical_failure(self):
        e,p=self.fixture();p['answers']=[{'item_id':'u1','value':'CONTRADICTED','critical_failure':False,'note':'Invented mismatch'}]
        with self.assertRaisesRegex(ValueError,'IS_CRITICAL'):validate_export(p,e)

    def test_out_of_range_rating_rejected(self):
        e,p=self.fixture('ratings');p['answers']=[{'item_id':'u1','value':6}]
        with self.assertRaisesRegex(ValueError,'INVALID_ACTUAL_RATING'):validate_export(p,e)

    def test_invented_date_and_fixture_not_human_evidence(self):
        e,p=self.fixture();p['review_date']='not-a-date'
        with self.assertRaisesRegex(ValueError,'REVIEW_DATE'):validate_export(p,e)
        p['test_fixture']=True
        with self.assertRaisesRegex(ValueError,'TEST_FIXTURE'):validate_export(p,e)

    def test_precision_is_group_not_event_count(self):
        self.assertAlmostEqual(precision(20),.13910834066826516)
        self.assertGreater(precision(5),precision(20));self.assertGreater(precision(20),precision(65))
