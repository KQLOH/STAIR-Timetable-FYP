"""Synthetic opt-in grid normalization and shared-decoder tests."""
import unittest
from io import BytesIO
from PIL import Image,ImageDraw
from tests.test_s2a_ruled import fixture
from tests.s1_functional_audit import grid
from backend.layout.ruled import reconstruct_ruled
from backend.layout.ruled_axis import compare_axis_modes
from backend.reconstruction.models import digest


def axis_fixture(first='09:00-13:00',second='13:00-15:00',third_day=True):
    old=Image.open(BytesIO(grid()));image=Image.new('RGB',(1500,710),'white');image.paste(old,(0,0))
    d=ImageDraw.Draw(image)
    for x in [10,170,820,1490]:d.line((x,510,x,700),fill='black',width=3)
    d.line((10,700,1490,700),fill='black',width=3)
    rows=[(first,200,100),(second,850,100),('Monday',20,195),('CS101 Networks',210,180),
        ('Tuesday',20,380),('CS303 Databases',210,370)]
    if third_day:rows.extend([('Wednesday',20,560),('MA202 Calculus',850,550)])
    return fixture(image=image,rows=rows)


class RuledAxisTests(unittest.TestCase):
    def test_original_route_still_withholds_ambiguous_clock(self):
        p,s=axis_fixture();r=reconstruct_ruled(p,s)[0]['canonical_output']
        self.assertEqual(len(r['packet']['events']),1) # only Wednesday's explicit 13:00 interval
        self.assertNotIn('source_clock_axis_reports',r['layout'])

    def test_unique_axis_recovers_source_grounded_times(self):
        p,s=axis_fixture();r=compare_axis_modes(p,s)
        for mode in ['constrained','unconstrained']:
            c=r['runs'][mode]['canonical_output'];events=c['packet']['events']
            self.assertEqual(len(events),3)
            bycode={e['revision']['content']['course_code']:e['revision']['content'] for e in events}
            self.assertEqual(bycode['CS101']['start_time'],'09:00')
            self.assertEqual(bycode['MA202']['start_time'],'13:00')
            self.assertFalse(c['scorable']);self.assertFalse(c['complete_schedule_verified'])
        self.assertTrue(r['matching_checks_passed'])

    def test_graph_scores_and_search_traversal_identical(self):
        p,s=axis_fixture();r=compare_axis_modes(p,s)
        a,b=[r['runs'][m]['canonical_output'] for m in ['constrained','unconstrained']]
        for key in ['candidate_graph_digest','base_score_digest','graph']:self.assertEqual(a[key],b[key])
        self.assertEqual([(c['assignments_visited'],c['operations']) for c in a['components']],
                         [(c['assignments_visited'],c['operations']) for c in b['components']])

    def test_uncorroborated_weekdays_do_not_enable_inference(self):
        p,s=axis_fixture(third_day=False);r=compare_axis_modes(p,s)['runs']['constrained']['canonical_output']
        self.assertEqual(r['packet']['events'],[])
        self.assertTrue(all(x['result']['status']=='UNRESOLVED' for x in r['layout']['source_clock_axis_reports']))

    def test_multiple_clock_solutions_remain_unresolved(self):
        p,s=axis_fixture('09:00-10:00','10:00-11:00');r=compare_axis_modes(p,s)['runs']['constrained']['canonical_output']
        self.assertEqual(r['packet']['events'],[])
        self.assertEqual(r['layout']['source_clock_axis_reports'][0]['result']['reason'],'MULTIPLE_SAME_DAY_INTERPRETATIONS')

    def test_no_input_packet_mutation_or_reference_import(self):
        p,s=axis_fixture();before=digest({'packet':p.model_dump(mode='json'),'sidecar':s.model_dump(mode='json')})
        compare_axis_modes(p,s)
        self.assertEqual(before,digest({'packet':p.model_dump(mode='json'),'sidecar':s.model_dump(mode='json')}))


if __name__=='__main__':unittest.main()
