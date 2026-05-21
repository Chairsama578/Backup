"""Download all required ONNX models for ChatBoxOCRNoiBo."""

import os
import ssl
import certifi
from huggingface_hub import hf_hub_download

# Fix SSL for some environments
os.environ['SSL_CERT_FILE'] = certifi.where()
ssl._create_default_https_context = ssl._create_unverified_context

# Directories
DEEPDOC_DIR = './models/deepdoc'
VNCV_DIR = './models/vncv'

os.makedirs(DEEPDOC_DIR, exist_ok=True)
os.makedirs(VNCV_DIR, exist_ok=True)

def download_model(repo, filename, local_dir):
    print(f"Downloading {filename} from {repo}...")
    try:
        path = hf_hub_download(
            repo_id=repo,
            filename=filename,
            local_dir=local_dir,
        )
        print(f"✅ Saved to {path}")
    except Exception as e:
        print(f"❌ Failed to download {filename}: {e}")

# 1. DeepDoc Models (Detection & Layout)
download_model("InfiniFlow/deepdoc", "det.onnx", DEEPDOC_DIR)
download_model("InfiniFlow/deepdoc", "layout.laws.onnx", DEEPDOC_DIR)

# 2. Recognition Models (VietOCR VNCV version)
# We use the protonx-models repository as they match the architecture in ocr_engine.py
download_model("protonx-models/vietocr-vn-vncv", "model_encoder.onnx", VNCV_DIR)
download_model("protonx-models/vietocr-vn-vncv", "model_decoder.onnx", VNCV_DIR)

print("\nAll models ready.")
