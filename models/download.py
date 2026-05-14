"""Download OCR models from HuggingFace hub.

Usage:
    python models/download.py

Network-blocked? Set the mirror first:
    set HF_ENDPOINT=https://hf-mirror.com
    python models/download.py
"""

import sys
from pathlib import Path

REPO_ID = "connorbuild/chatboxocrnoibo-models"
MODELS_DIR = Path(__file__).resolve().parent


def main():
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        sys.exit(
            "Missing huggingface-hub. Install it:\n"
            "  pip install huggingface-hub\n"
            "Then re-run: python models/download.py"
        )

    print(f"Downloading models from {REPO_ID}...")
    print(f"Target: {MODELS_DIR}")
    print("(skipping files that already exist)\n")

    snapshot_download(
        repo_id=REPO_ID,
        local_dir=str(MODELS_DIR),
        local_dir_use_symlinks=False,
        resume_download=True,
    )

    print("\nDone. Models ready.")


if __name__ == "__main__":
    main()
