"""Synthetic arithmetic only; these scores are never research observations."""
import unittest
from tools.research_final_human_analysis import rating_statistics


class RatingArithmeticTests(unittest.TestCase):
    def scores(self):
        return {f'M{k:02d}':{'AI':{'R1':5,'R2':3},'C1':{'R1':2,'R2':4}} for k in range(1,21)}

    def test_aggregate_within_schedule_then_median(self):
        r=rating_statistics(self.scores())
        self.assertEqual(r['absolute_AI_median'],4)
        self.assertEqual(r['paired_median'],1)
        self.assertEqual(r['CI95'],[1,1]);self.assertEqual(r['seed'],20260909)
        self.assertEqual(len(r['raw_rater_differences']),40)

    def test_missing_actual_rating_stays_missing(self):
        data=self.scores();data['M01']['AI'].pop('R2');r=rating_statistics(data)
        self.assertIsNone(r['paired_median']);self.assertIsNone(r['CI95'])

    def test_undefined_expected_agreement_is_not_faked(self):
        data={f'M{k:02d}':{'AI':{'R1':4,'R2':4},'C1':{'R1':4,'R2':4}} for k in range(1,21)}
        r=rating_statistics(data);self.assertIsNone(r['weighted_kappa']);self.assertEqual(r['raw_agreement'],1)

    def test_invalid_rating_fails(self):
        data=self.scores();data['M01']['AI']['R1']=6
        with self.assertRaisesRegex(ValueError,'INVALID_ACTUAL_RATING'):rating_statistics(data)
