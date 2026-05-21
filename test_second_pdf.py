import sys
import os
import fitz
import numpy as np

# Add backend to path
sys.path.append(os.path.abspath('backend'))

from backend.core.parser import DocumentParser

def test_single_page(file_path):
    print(f"\n--- Testing {file_path} Page 1 ---")
    parser = DocumentParser()
    doc = fitz.open(file_path)
    page = doc[0]
    
    # Simulate _parse_pdf logic for one page
    zoom = 2.5
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
    if pix.n == 4:
        from PIL import Image as _PIL
        img_array = np.array(_PIL.frombuffer("RGBA", (pix.w, pix.h), pix.samples, "raw", "RGBA", 0, 1).convert("RGB"))
    
    ocr_text = parser._ocr_image_array(img_array)
    print(f"OCR result length: {len(ocr_text)}")
    print(f"OCR result sample: {ocr_text[:500]}")
    doc.close()

test_single_page(r'datatest/1_kts_2026_5_3_708431a_vi_baocaotaichinh_q3_2026.pdf')
