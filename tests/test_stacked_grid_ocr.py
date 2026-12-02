"""Synthetic ownership and resource boundaries; no reserve/reference input."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from PIL import Image

from backend.research.stacked_grid_ocr import crop_reader, coordinate_bands, compare


class StackedOCRTests(unittest.TestCase):
    def test_field_ownership_points_to_actual_raw_multiline_substring(self):
        from tests.s2b_fixtures import packet
        source,_=packet()
        readings={'status':'COMPLETED','axis':{'observations':[
            {'columns':[1,2],'bbox':[10,10,50,30], 'readings':[{'raw':'09:00'},{'raw':'10:00'}]}]},
            'day_crops':{1:{'raw':'Mo','bbox':[0,40,10,60]}},
            'regions':[{'raw':'Linear\nAlgebra\nR-7','course':'Linear Algebra','venue':'R-7',
                'day':1,'start':'09:00','end':'10:00','slots':[1,1],'bbox':[10,40,80,100]}]}
        output=compare(source,readings)['runs']['P1']['canonical_output']
        evidence={span['evidence_id']:span['raw_text'] for span in output['graph']['evidence']}
        for field in ['course_name','location']:
            nodes=[n for n in output['graph']['groups'][0]['domains'][field] if n['value'] is not None]
            self.assertEqual(len(nodes),1)
            node=nodes[0];span_id,start,end=node['ownership_units'][0].rsplit(':',2)
            self.assertEqual(evidence[span_id][int(start):int(end)],node['raw'])
        self.assertEqual(nodes[0]['raw'],'R-7')

    def test_invalid_grid_and_out_of_image_crops_are_rejected(self):
        image=Image.new('RGB',(100,100),'white')
        with self.assertRaises(ValueError):coordinate_bands(image,SimpleNamespace(grid={'status':'NO_SUPPORTED_GRID'}))
        with self.assertRaises(ValueError):crop_reader(image,[('bad',(-1,0,20,20))])

    def test_duplicate_and_excess_crops_are_rejected(self):
        image=Image.new('RGB',(100,100),'white')
        with self.assertRaises(ValueError):crop_reader(image,[('same',(0,0,10,10))]*2)
        with self.assertRaises(ValueError):crop_reader(image,[(i,(0,0,10,10)) for i in range(73)])

    def test_word_spanning_two_tiles_cannot_be_attached_by_centre_only(self):
        image=Image.new('RGB',(100,100),'white')
        data={'text':['own','spill'],'top':[30,20],'height':[4,20],'left':[20,20],
              'block_num':[1,1],'par_num':[1,1],'line_num':[1,1],'conf':[90,90]}
        with (patch('backend.research.stacked_grid_ocr.detect_runtime',return_value=SimpleNamespace(executable='synthetic')),
              patch('pytesseract.image_to_data',return_value=data)):
            result=crop_reader(image,[('cell',(0,0,40,40))])
        self.assertEqual([w['text'] for w in result['cell']],['own'])
