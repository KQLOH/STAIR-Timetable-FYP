"""Synthetic acquisition contract tests; no actual provider or gold records."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from backend.research.shared_grid_ocr import acquire,recognize_sparse,CONFIG
from backend.services.ocr_runtime import OCRRuntime
from backend.services.extraction_adapter import adapt_extraction
from backend.layout.ruled import validate_binding


def columns():
    return {'text':['Mo','9:00','-','13:00'],'left':[10,110,150,170],
        'top':[120,70,74,70],'width':[35,35,8,45],'height':[25,18,2,18],
        'block_num':[1,2,2,2],'par_num':[1,1,1,1],'line_num':[1,1,1,1],
        'conf':[-1,90,80,95]}


class SharedOCRTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'SYNTHETIC.png'
        Image.new('RGB',(500,300),'white').save(self.path)
    def tearDown(self):self.tmp.cleanup()

    def acquire(self,data=None):
        with patch('backend.research.shared_grid_ocr.recognize_sparse',return_value=(data or columns(),{'config':'SYNTHETIC_NOT_OCR'})) as called:
            result=acquire(self.path);self.assertEqual(called.call_count,1);return result

    def test_one_call_and_same_unchanged_words(self):
        raw,sidecar,data=self.acquire()
        self.assertEqual([w.text for w in sidecar.pages[0].words],columns()['text'])
        validate_binding(adapt_extraction(raw),sidecar)
        self.assertEqual(data,columns())

    def test_unknown_confidence_not_replaced(self):
        _,s,_=self.acquire();self.assertIsNone(s.pages[0].words[0].confidence)
        self.assertEqual(s.pages[0].words[1].confidence,.9)

    def test_no_inferred_events_or_weekday_substitution(self):
        raw,s,_=self.acquire();packet=adapt_extraction(raw)
        self.assertEqual(packet.events,())
        self.assertIn('Mo',raw.pages[0].text)
        self.assertNotIn('Monday',raw.pages[0].text)

    def test_word_coordinate_and_column_defects_rejected(self):
        bad=columns();bad['left'][0]=501
        with self.assertRaisesRegex(ValueError,'BOX_INVALID'):self.acquire(bad)
        bad=columns();bad['text'].append('DEFECT')
        with self.assertRaisesRegex(ValueError,'LENGTH_MISMATCH'):self.acquire(bad)

    def test_recognizer_uses_declared_sparse_config_and_restores_executable(self):
        import pytesseract
        old=pytesseract.pytesseract.tesseract_cmd
        runtime=OCRRuntime('SYNTHETIC_EXECUTABLE','SYNTHETIC_VERSION','SYNTHETIC_WRAPPER',('eng',))
        with patch('backend.research.shared_grid_ocr.detect_runtime',return_value=runtime),patch.object(pytesseract,'image_to_data',return_value=columns()) as called:
            _,meta=recognize_sparse(Image.new('RGB',(10,10)))
        self.assertEqual(called.call_args.kwargs['config'],'--psm 11')
        self.assertEqual(meta['config'],'--psm 11')
        self.assertEqual(runtime.config,'--psm 6')
        self.assertEqual(pytesseract.pytesseract.tesseract_cmd,old)

    def test_acquisition_does_not_change_source_bytes(self):
        before=self.path.read_bytes();self.acquire();self.assertEqual(self.path.read_bytes(),before)


if __name__=='__main__':unittest.main()
