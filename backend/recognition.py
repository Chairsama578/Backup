"""VNCV VietOCR recognition — self-contained ONNX engine (no vncv package).

Long lines are split into two overlapping halves to keep per-crop word count
within the model's effective range (~8-12 words), trading 1-2 boundary words
for better overall diacritic accuracy.
"""

import math
import re

import cv2
import numpy as np
from PIL import Image

from backend import vocab

_REPEAT_RE = re.compile(r'(.{2,15}?)\1{2,}')

# Lines wider than this ratio (cw/ch) get split into two halves
_SPLIT_RATIO = 12.0
# Overlap between halves as fraction of crop width
_OVERLAP = 0.10


def _clean_repetition(text):
    return _REPEAT_RE.sub(r'\1', text)


# ── Minimal VNCV ONNX engine (avoids vncv package side-effects) ────────────────

class _EncoderDecoder:
    """Lightweight VietOCR inference using merged encoder + decoder ONNX models."""

    def __init__(self, encoder_path, decoder_path, image_max_width=2048):
        import onnxruntime as ort
        cpu = ['CPUExecutionProvider']
        self.enc = ort.InferenceSession(encoder_path, providers=cpu)
        self.dec = ort.InferenceSession(decoder_path, providers=cpu)
        self.h = 32
        self.min_w = 32
        self.max_w = image_max_width

    def _preprocess(self, image):
        img = image.convert('RGB')
        w, h = img.size
        new_w = int(self.h * float(w) / float(h))
        new_w = math.ceil(new_w / 10) * 10
        new_w = max(new_w, self.min_w)
        new_w = min(new_w, self.max_w)
        img = img.resize((new_w, self.h), Image.LANCZOS)
        arr = np.asarray(img, dtype=np.float32).transpose(2, 0, 1) / 255.0
        return arr[np.newaxis, ...]

    def predict(self, image):
        """Return (text, confidence) for a PIL image."""
        src = self._preprocess(image)

        # Encoder (CNN + TransformerEncoder merged)
        memory = self.enc.run(None, {'input': src})[0]

        # Greedy decode
        translated = [[vocab.SOS]]
        char_probs = [[1.0]]
        for _ in range(128):
            tgt = np.array(translated, dtype=np.int64)  # (T, B)
            output = self.dec.run(None, {'tgt_inp': tgt, 'memory': memory})[0]
            last = output[0, -1, :]  # (V,)
            probs = np.exp(last - np.max(last)) / np.sum(np.exp(last - np.max(last)))
            idx = int(np.argmax(probs))
            if idx == vocab.EOS:
                break
            translated.append([idx])
            char_probs.append([float(probs[idx])])

        ids = [t[0] for t in translated]
        conf = float(np.mean([c[0] for c in char_probs[1:]])) if len(char_probs) > 1 else 0.0
        return _clean_repetition(vocab.decode(ids)), conf


# ── Split / Merge ──────────────────────────────────────────────────────────────

def _split_crop(crop_bgr):
    h, w = crop_bgr.shape[:2]
    if w / h < _SPLIT_RATIO:
        return None
    mid = w // 2
    overlap = int(w * _OVERLAP)
    return crop_bgr[:, :mid + overlap], crop_bgr[:, mid - overlap:], overlap


def _merge_texts(left_text, right_text):
    left_words = left_text.split()
    right_words = right_text.split()
    if not left_words or not right_words:
        return left_text + right_text

    for n in range(min(3, len(left_words), len(right_words)), 0, -1):
        if left_words[-n:] == right_words[:n]:
            return ' '.join(left_words[:-n] + right_words)

    keep_left = max(3, len(left_words) * 80 // 100)
    keep_right = max(3, len(right_words) * 80 // 100)
    return ' '.join(left_words[:keep_left] + right_words[-keep_right:])


def _recognize_one(crop_pil, engine):
    bgr = cv2.cvtColor(np.array(crop_pil), cv2.COLOR_RGB2BGR)
    parts = _split_crop(bgr)

    if parts is None:
        return engine.predict(crop_pil)[0]

    left_bgr, right_bgr, _ = parts
    left_pil = Image.fromarray(cv2.cvtColor(left_bgr, cv2.COLOR_BGR2RGB))
    right_pil = Image.fromarray(cv2.cvtColor(right_bgr, cv2.COLOR_BGR2RGB))

    left_text, _ = engine.predict(left_pil)
    right_text, _ = engine.predict(right_pil)
    return _merge_texts(left_text, right_text)


# ── Public API ─────────────────────────────────────────────────────────────────

def get_rotate_crop(img_bgr, quad):
    pts = np.array(quad, dtype=np.float32)
    cw = int(max(np.linalg.norm(pts[0] - pts[1]), np.linalg.norm(pts[2] - pts[3])))
    ch = int(max(np.linalg.norm(pts[0] - pts[3]), np.linalg.norm(pts[1] - pts[2])))
    if cw < 1 or ch < 1:
        return None
    dst = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    M = cv2.getPerspectiveTransform(pts, dst)
    crop = cv2.warpPerspective(img_bgr, M, (cw, ch),
                               borderMode=cv2.BORDER_REPLICATE, flags=cv2.INTER_CUBIC)
    if ch > 0 and cw > 0 and ch / cw >= 1.5:
        crop = np.rot90(crop)
    return crop


def recognize_crops(crops, engine):
    texts = []
    total = len(crops)
    for i, crop in enumerate(crops):
        texts.append(_recognize_one(crop, engine))
        if (i + 1) % 5 == 0 or i == total - 1:
            print(f"  Recognized {i + 1}/{total} lines...")
    return texts
