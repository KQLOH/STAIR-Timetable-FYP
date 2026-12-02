"""Convert measured raster cells through PDFium's actual page transform."""
import ctypes
import pypdfium2.raw as pdfium


def pdf_bounds(page, box, width, height):
    """Account for intrinsic PDF rotation and crop origin, without text inference."""
    if width <= 0 or height <= 0:
        raise ValueError('INVALID_RASTER_SIZE')
    points = []
    for dx, dy in ((box[0], box[1]), (box[0], box[3]),
                   (box[2], box[1]), (box[2], box[3])):
        x, y = ctypes.c_double(), ctypes.c_double()
        if not pdfium.FPDF_DeviceToPage(page, 0, 0, int(width), int(height), 0,
                                       round(dx), round(dy), ctypes.byref(x), ctypes.byref(y)):
            raise ValueError('PDF_PAGE_TRANSFORM_FAILED')
        points.append((x.value, y.value))
    return dict(left=min(p[0] for p in points), right=max(p[0] for p in points),
                bottom=min(p[1] for p in points), top=max(p[1] for p in points))
