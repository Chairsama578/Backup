"""OCR pipeline orchestrator — ties detection, layout, recognition, and grouping."""

import base64
import io
import os
import sys
from pathlib import Path

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
import fitz
import onnxruntime
from PIL import Image

from backend.detection import detect_text_lines
from backend.layout import detect_layout
from backend.recognition import get_rotate_crop, recognize_crops
from backend.grouping import group_with_layout

PAGE_SEPARATOR = "\n\n--- Trang mới ---\n\n"


def _progress(stage):
    """Emit a progress signal to the Electron UI via stderr."""
    import sys
    sys.stderr.write(f"PROGRESS:{stage}\n")
    sys.stderr.flush()


def _models_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "models"
    return Path(__file__).resolve().parent.parent / "models"


# ── Stamp masking ─────────────────────────────────────────────────────────────

def _mask_colored_ink(img_array):
    hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
    colored = ((hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 60)).astype(np.uint8)
    if colored.sum() == 0:
        return img_array
    h = img_array.shape[0]
    dil = max(8, h // 80)
    kernel = np.ones((dil, dil), np.uint8)
    mask = cv2.dilate(colored, kernel, iterations=1)
    out = img_array.copy()
    out[mask > 0] = 255
    return out


# ── Helpers ───────────────────────────────────────────────────────────────────

def _image_to_data_url(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


def pdf_to_images(pdf_path):
    doc = fitz.open(pdf_path)
    return [Image.open(io.BytesIO(page.get_pixmap(dpi=150).tobytes("png"))) for page in doc]


# ── Model loading ─────────────────────────────────────────────────────────────

def load_models():
    _progress("loading")
    models = _models_dir()
    cpu = ['CPUExecutionProvider']

    print("Loading PP-OCRv5 detection model...")
    det_session = onnxruntime.InferenceSession(
        str(models / "deepdoc" / "det.onnx"), providers=cpu)

    print("Loading layout detection model...")
    layout_session = onnxruntime.InferenceSession(
        str(models / "deepdoc" / "layout.laws.onnx"), providers=cpu)

    from backend.recognition import _EncoderDecoder
    print("Loading VNCV VietOCR recognition models...")
    vncv_dir = models / "vncv"
    recognizer = _EncoderDecoder(
        encoder_path=str(vncv_dir / "model_encoder.onnx"),
        decoder_path=str(vncv_dir / "model_decoder.onnx"),
    )
    print("Models ready.")
    return det_session, layout_session, recognizer


def _get_colored_mask(img_array):
    """Return a binary mask of colored-ink regions (before white-fill)."""
    hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
    colored = ((hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 60)).astype(np.uint8)
    if colored.sum() == 0:
        return np.zeros(img_array.shape[:2], dtype=np.uint8)
    dil = max(8, img_array.shape[0] // 80)
    kernel = np.ones((dil, dil), np.uint8)
    return cv2.dilate(colored, kernel, iterations=1)


def _merge_box_sets(boxes_a, boxes_b, dist_threshold=10):
    """Merge two sets of boxes, deduplicating by center proximity."""
    if not boxes_a:
        return list(boxes_b) if boxes_b else []
    if not boxes_b:
        return list(boxes_a)

    def _center(box):
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        return (sum(xs) / 4, sum(ys) / 4)

    merged = list(boxes_a)
    centers = [_center(b) for b in merged]

    for box in boxes_b:
        bc = _center(box)
        if all(((bc[0] - c[0]) ** 2 + (bc[1] - c[1]) ** 2) ** 0.5 > dist_threshold
               for c in centers):
            merged.append(box)
            centers.append(bc)

    return merged


def _box_overlap_ratio(box, mask):
    """Fraction of a quadrilateral's bounding rect that overlaps the mask."""
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    x0, y0 = max(0, int(min(xs))), max(0, int(min(ys)))
    x1, y1 = min(mask.shape[1], int(max(xs))), min(mask.shape[0], int(max(ys)))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    roi = mask[y0:y1, x0:x1]
    if roi.size == 0:
        return 0.0
    return float(roi.sum()) / roi.size


# ── Core OCR ──────────────────────────────────────────────────────────────────

def ocr_image(image, det_session, layout_session, recognizer):
    img_rgb = np.array(image.convert("RGB"))
    img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)

    _progress("detect")
    # Detect on original image — catches text near stamps
    boxes = detect_text_lines(img_bgr, det_session)

    # Also detect on masked image — avoids stamp-edge false positives
    img_masked = _mask_colored_ink(img_rgb)
    img_masked_bgr = cv2.cvtColor(img_masked, cv2.COLOR_RGB2BGR)
    boxes_masked = detect_text_lines(img_masked_bgr, det_session)

    # Union both detection passes
    boxes = _merge_box_sets(boxes, boxes_masked)

    if not boxes:
        return []

    # Filter out boxes that are predominantly stamp artifacts
    colored_mask = _get_colored_mask(img_rgb)
    boxes = [b for b in boxes if _box_overlap_ratio(b, colored_mask) < 0.5]

    _progress("layout")
    layout_regions = detect_layout(img_masked_bgr, layout_session) if layout_session else []

    crops, valid_boxes = [], []
    for quad in boxes:
        crop_bgr = get_rotate_crop(img_masked_bgr, quad)
        if crop_bgr is None or crop_bgr.size == 0:
            continue
        crops.append(Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)))
        valid_boxes.append([[int(p[0]), int(p[1])] for p in quad])

    if not crops:
        return []

    _progress("recognize")
    texts = recognize_crops(crops, recognizer)
    line_data = [(box, text) for box, text in zip(valid_boxes, texts) if text.strip()]

    _progress("correct")
    result = group_with_layout(line_data, layout_regions)
    return result


def ocr_file(file_path, detector, layout, recognizer):
    ext = Path(file_path).suffix.lower()

    if ext in (".png", ".jpg", ".jpeg"):
        image = Image.open(file_path).convert("RGB")
        paragraphs = ocr_image(image, detector, layout, recognizer)
        _progress("done")
        return {
            "text": "\n\n".join(p["text"] for p in paragraphs),
            "pages": [{"size": list(image.size), "image": None, "paragraphs": paragraphs}],
        }

    if ext == ".pdf":
        images = pdf_to_images(file_path)
        if not images:
            return {"text": "", "pages": []}
        pages = []
        for i, img in enumerate(images):
            print(f"  Processing page {i + 1}/{len(images)}...")
            paragraphs = ocr_image(img, detector, layout, recognizer)
            pages.append({
                "size": list(img.size),
                "image": _image_to_data_url(img),
                "paragraphs": paragraphs,
            })
        full_text = PAGE_SEPARATOR.join(
            "\n\n".join(p["text"] for p in page["paragraphs"]) for page in pages)
        _progress("done")
        return {"text": full_text, "pages": pages}

    raise ValueError(f"Unsupported file type: {file_path}")


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python backend/ocr_engine.py <path_to_file>")
        sys.exit(1)

    det, layout, recognizer = load_models()
    result = ocr_file(sys.argv[1], det, layout, recognizer)
    print("\n" + "=" * 50)
    print("EXTRACTED TEXT:")
    print("=" * 50)
    print(result["text"])
    total_paragraphs = sum(len(p["paragraphs"]) for p in result["pages"])
    print(f"\n[{len(result['pages'])} page(s), {total_paragraphs} paragraph(s) total]")
