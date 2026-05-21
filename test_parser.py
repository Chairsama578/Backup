import sys
import os

# Add backend to path
sys.path.append(os.path.abspath('backend'))

from backend.core.parser import DocumentParser

parser = DocumentParser()
file_path = r'datatest/67qh.signed.pdf'
if os.path.exists(file_path):
    print(f"Parsing {file_path}...")
    try:
        text = parser.parse_file(file_path, '67qh.signed.pdf')
        print("--- START OF TEXT ---")
        print(text[:2000]) # First 2000 chars
        print("--- END OF TEXT ---")
        print(f"Total length: {len(text)}")
    except Exception as e:
        print(f"Error: {e}")
else:
    print(f"File {file_path} not found.")

file_path_2 = r'datatest/1_kts_2026_5_3_708431a_vi_baocaotaichinh_q3_2026.pdf'
if os.path.exists(file_path_2):
    print(f"\nParsing {file_path_2}...")
    try:
        text = parser.parse_file(file_path_2, '1_kts_2026_5_3_708431a_vi_baocaotaichinh_q3_2026.pdf')
        print("--- START OF TEXT ---")
        print(text[:2000]) # First 2000 chars
        print("--- END OF TEXT ---")
        print(f"Total length: {len(text)}")
    except Exception as e:
        print(f"Error: {e}")
