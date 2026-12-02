"""Synthetic clock-axis tests, not observations from research participants."""
import unittest
from backend.layout.clock_axis import resolve_axis,readings


class AxisTests(unittest.TestCase):
    def resolve(self,ranges,**kw):return resolve_axis(ranges,same_day_axis_confirmed=True,**kw)

    def test_ambiguous_single_range_not_assumed_am(self):
        r=self.resolve([('9:00','11:00')]);self.assertEqual(r['status'],'UNRESOLVED')
        self.assertEqual(r['solution_count_capped_at_two'],2)

    def test_same_day_frame_is_required(self):
        self.assertEqual(resolve_axis([('13:00','14:00')])['reason'],'SAME_DAY_AXIS_NOT_ESTABLISHED')

    def test_full_monotone_day_axis_has_unique_noon_rollover(self):
        r=self.resolve([('8:30','10:00'),('10:00','11:30'),('11:30','1:00'),('1:00','2:30'),
            ('2:30','4:00'),('4:00','5:30'),('5:30','7:00'),('7:00','8:30')])
        self.assertEqual(r['status'],'RESOLVED_UNIQUE')
        self.assertEqual(r['intervals'][0],['08:30','10:00'])
        self.assertEqual(r['intervals'][2],['11:30','13:00'])
        self.assertEqual(r['intervals'][-1],['19:00','20:30'])

    def test_noon_rollover_with_confirmed_same_day_frame_is_unique(self):
        self.assertEqual(self.resolve([('11:30','1:00')])['intervals'],[['11:30','13:00']])

    def test_explicit_meridiem(self):
        self.assertEqual(self.resolve([('12:00 PM','1:00 PM')])['intervals'],[['12:00','13:00']])

    def test_explicit_twenty_four_hour(self):
        self.assertEqual(self.resolve([('09:00','11:00')],explicit_24=True)['intervals'],[['09:00','11:00']])

    def test_gap_is_not_filled(self):
        self.assertEqual(self.resolve([('13:00','14:00'),('15:00','16:00')])['status'],'UNRESOLVED')

    def test_overlap_is_not_repaired(self):
        self.assertEqual(self.resolve([('13:00','15:00'),('14:00','16:00')])['status'],'UNRESOLVED')

    def test_unreadable_and_invalid_minutes(self):
        for value in ['??:00','13:78','TBA','-1:00','25:00','12:00garbage']:
            self.assertEqual(self.resolve([(value,'14:00')])['status'],'UNRESOLVED')

    def test_overnight_is_not_inferred(self):
        self.assertEqual(self.resolve([('23:00','01:00')],explicit_24=True)['status'],'UNRESOLVED')

    def test_end_of_day_is_not_valid_start(self):
        self.assertEqual(readings('24:00'),())
        self.assertEqual(self.resolve([('23:00','24:00')])['intervals'],[['23:00','24:00']])

    def test_axis_cap_and_empty_input(self):
        self.assertEqual(self.resolve([])['status'],'UNRESOLVED')
        self.assertEqual(self.resolve([('13:00','14:00')]*33)['status'],'UNRESOLVED')

    def test_deterministic_and_bounded_ambiguity(self):
        ranges=[('01:00','01:01')]*32
        self.assertEqual(self.resolve(ranges),self.resolve(ranges))
        self.assertLess(self.resolve(ranges)['operations'],2000)


if __name__=='__main__':unittest.main()
