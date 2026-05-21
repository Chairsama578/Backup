import sys
import os
import fitz
import numpy as np
from PIL import Image
import easyocr

def test_easyocr_formats():
    reader = easyocr.Reader(['vi', 'en'], gpu=False)
    # Create a small dummy image with some text
    img = Image.new('RGB', (200, 100), color=(255, 255, 255))
    # We'll just use a real image from the PDF though
    
    file_path = r'datatest/67qh.signed.pdf'
    doc = fitz.open(file_path)
    page = doc[1]
    pix = page.get_pixmap()
    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
    if pix.n == 4:
        img_array = img_array[:,:,:3] # Drop alpha
    
    print("Testing paragraph=False")
    res_f = reader.readtext(img_array, paragraph=False)
    if res_f:
        print(f"Sample result (False): {res_f[0]}")
        print(f"Elements in tuple: {len(res_f[0])}")

    print("\nTesting paragraph=True")
    res_t = reader.readtext(img_array, paragraph=True)
    if res_t:
        print(f"Sample result (True): {res_t[0]}")
        print(f"Elements in tuple: {len(res_t[0])}")
    
    doc.close()

test_easyocr_formats()
