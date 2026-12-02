"""Offline startup probe: imports only, no account storage or network access."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if __name__ == '__main__':
    import uvicorn
    import backend.student.api
    import PIL.Image
    import pdfplumber
    import pytesseract
    import numpy
    from zoneinfo import ZoneInfo

    ZoneInfo('Asia/Kuala_Lumpur')
