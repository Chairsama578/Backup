import sys
import os
import fitz
import numpy as np

# Add backend to path
sys.path.append(os.path.abspath('backend'))

from backend.core.parser import DocumentParser

def diagnose_pdf(file_path):
    print(f"\n--- Diagnosing {file_path} ---")
    if not os.path.exists(file_path):
        print("File not found.")
        return

    doc = fitz.open(file_path)
    print(f"Number of pages: {len(doc)}")
    
    for i, page in enumerate(doc):
        text = page.get_text().strip()
        print(f"Page {i+1} text length (fitz): {len(text)}")
        if len(text) > 0:
            print(f"Page {i+1} sample text: {text[:100]}...")
        
        # Check for images/XObjects which might be the signature or the scanned content
        img_list = page.get_images(full=True)
        print(f"Page {i+1} images count: {len(img_list)}")
        
    doc.close()

    parser = DocumentParser()
    text = parser.parse_file(file_path, os.path.basename(file_path))
    print(f"Parser output length: {len(text)}")
    print(f"Parser output starts with: {text[:200]}")

diagnose_pdf(r'datatest/67qh.signed.pdf')
diagnose_pdf(r'datatest/1_kts_2026_5_3_708431a_vi_baocaotaichinh_q3_2026.pdf')
