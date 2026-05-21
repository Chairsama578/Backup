import sys
import os
import fitz
import numpy as np
from PIL import Image
import easyocr

# Add backend to path
sys.path.append(os.path.abspath('backend'))

def test_ocr_on_pdf(file_path, page_num):
    print(f"Testing OCR on {file_path} page {page_num}")
    doc = fitz.open(file_path)
    page = doc[page_num]
    
    # Try multiple zooms
    for zoom in [1.0, 2.0, 3.0]:
        print(f"\n--- Zoom {zoom} ---")
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombuffer("RGB", (pix.w, pix.h), pix.samples, "raw", "RGB", 0, 1)
        img_array = np.array(img)
        
        reader = easyocr.Reader(['vi', 'en'], gpu=False)
        results = reader.readtext(img_array, detail=1)
        
        print(f"Found {len(results)} text blocks")
        for i, (bbox, text, conf) in enumerate(results[:10]):
            print(f"  [{i}] {conf:.2f}: {text}")
            
    doc.close()

test_ocr_on_pdf(r'datatest/67qh.signed.pdf', 1) # Page 2 (0-indexed)
