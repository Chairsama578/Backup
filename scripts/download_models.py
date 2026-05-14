"""Download ONNX models for offline Vietnamese OCR."""

import os
import ssl
import certifi
from huggingface_hub import hf_hub_download

os.environ['SSL_CERT_FILE'] = certifi.where()
ssl._create_default_https_context = ssl._create_unverified_context

os.makedirs('./models/deepdoc', exist_ok=True)
os.makedirs('./models/vietocr', exist_ok=True)

# PP-OCRv5 detection + YOLOv10 layout from InfiniFlow/DeepDoc
print("Downloading PP-OCRv5 detection model (ONNX)...")
hf_hub_download(
    repo_id="InfiniFlow/deepdoc",
    filename="det.onnx",
    local_dir="./models/deepdoc",
)
print("Downloading layout detection model (ONNX)...")
hf_hub_download(
    repo_id="InfiniFlow/deepdoc",
    filename="layout.laws.onnx",
    local_dir="./models/deepdoc",
)
print("DeepDoc models done.")

# VietOCR recognition models (3 ONNX files)
# These must be converted from vgg_seq2seq.pth using ConvertVietOcr2Onnx.
VIETOCR_FILES = ["cnn.onnx", "encoder.onnx", "decoder.onnx"]
missing = [f for f in VIETOCR_FILES if not os.path.exists(f"./models/vietocr/{f}")]

if missing:
    print(f"\nVietOCR ONNX models missing: {missing}")
    print("To generate them:")
    print("  1. Clone https://github.com/buiquangmanhhp1999/ConvertVietOcr2Onnx")
    print("  2. Place your vgg_seq2seq.pth weights in its weight/ folder")
    print("  3. Run the Converter.ipynb notebook")
    print("  4. Copy cnn.onnx, encoder.onnx, decoder.onnx to ./models/vietocr/")
else:
    print("\nVietOCR ONNX models already present.")

print("\nModel setup complete.")
