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

    parser = DocumentParser()
    # Mocking _parse_pdf to see the actual return before parse_file processes it
    try:
        raw_pdf_text = parser._parse_pdf(file_path, os.path.basename(file_path))
        print(f"Raw _parse_pdf output length: {len(raw_pdf_text)}")
        print(f"Raw _parse_pdf output start: {raw_pdf_text[:500]}")
    except Exception as e:
        print(f"Crashed in _parse_pdf: {e}")

    text = parser.parse_file(file_path, os.path.basename(file_path))
    print(f"Parser output length: {len(text)}")
    print(f"Parser output starts with: {text[:200]}")

diagnose_pdf(r'datatest/67qh.signed.pdf')
