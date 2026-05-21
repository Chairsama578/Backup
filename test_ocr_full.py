import sys
import os

# Add the project root to sys.path
sys.path.append(os.path.abspath(os.getcwd()))

from backend.ocr_engine import load_models, ocr_file

def test_ocr():
    print("Loading models...")
    try:
        det, layout, recognizer = load_models()
        print("Models loaded successfully.")
    except Exception as e:
        print(f"Error loading models: {e}")
        return

    test_file = "datatest/921048755-LUAT-DOANH-NGHIE-P-HO-P-NHA-T-2025.pdf"
    if not os.path.exists(test_file):
        print(f"Test file not found: {test_file}")
        return

    print(f"Running OCR on {test_file}...")
    try:
        result = ocr_file(test_file, det, layout, recognizer)
        print("\nOCR Results:")
        print("=" * 50)
        print(result["text"][:1000] + "...") # Show first 1000 chars
        print("=" * 50)
        print(f"Total pages processed: {len(result['pages'])}")
    except Exception as e:
        print(f"Error during OCR: {e}")

if __name__ == "__main__":
    test_ocr()
