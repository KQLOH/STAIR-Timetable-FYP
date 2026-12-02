"""Geometry regression, without source text or reference answers."""
import ctypes
import unittest
import pypdfium2 as pdfium
import pypdfium2.raw as raw
from backend.research.source_coordinates import pdf_bounds


class CoordinateTests(unittest.TestCase):
    def test_all_intrinsic_rotations_roundtrip(self):
        document = pdfium.PdfDocument.new()
        try:
            page = document.new_page(612, 792)
            for rotation in (0, 90, 180, 270):
                page.set_rotation(rotation)
                box = (120, 230, 430, 590)
                bounds = pdf_bounds(page, box, 2200, 1700)
                xs, ys = [], []
                for x in (bounds['left'], bounds['right']):
                    for y in (bounds['bottom'], bounds['top']):
                        dx, dy = ctypes.c_int(), ctypes.c_int()
                        self.assertTrue(raw.FPDF_PageToDevice(page, 0, 0, 2200, 1700, 0,
                                                            x, y, ctypes.byref(dx), ctypes.byref(dy)))
                        xs.append(dx.value); ys.append(dy.value)
                self.assertEqual((min(xs), min(ys), max(xs), max(ys)), box)
            page.close()
        finally:
            document.close()
