"""YOLOv10 layout detection + region merging."""

import cv2
import numpy as np

LAYOUT_LABELS = [
    "_background_", "text", "title", "figure", "figure caption",
    "table", "table caption", "header", "footer", "reference", "equation",
]

LAYOUT_ORDER = [
    "footer", "header", "reference", "figure caption",
    "table caption", "title", "table", "text", "figure", "equation",
]

GARBAGE_LAYOUTS = {"footer", "header", "reference"}

_MERGE_TYPES = {"text", "title", "figure caption", "table caption"}


def _nms(boxes, scores, iou_thr):
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]; keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]]); yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]]); yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0, xx2 - xx1) * np.maximum(0, yy2 - yy1)
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
        order = order[np.where(iou <= iou_thr)[0] + 1]
    return keep


def _merge_layout_regions(regions):
    changed = True
    while changed:
        changed = False
        regions.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
        i = 0
        while i < len(regions):
            a = regions[i]
            if a["type"] not in _MERGE_TYPES:
                i += 1
                continue
            fused = False
            for j in range(i + 1, len(regions)):
                b = regions[j]
                if b["type"] != a["type"]:
                    continue
                ax0, ay0, ax1, ay1 = a["bbox"]
                bx0, by0, bx1, by1 = b["bbox"]
                vert_gap     = by0 - ay1
                horiz_overlap = min(ax1, bx1) - max(ax0, bx0)
                thin = min(ay1 - ay0, by1 - by0) < 50
                if horiz_overlap > 0 and (vert_gap < 0 or (thin and vert_gap < 30)):
                    regions[i] = {
                        "type": a["type"],
                        "bbox": [min(ax0, bx0), min(ay0, by0),
                                 max(ax1, bx1), max(ay1, by1)],
                        "score": max(a["score"], b["score"]),
                    }
                    regions.pop(j)
                    changed = True
                    fused = True
                    break
            if not fused:
                i += 1
    return regions


def detect_layout(img_bgr, layout_session, thr=0.2):
    inp = layout_session.get_inputs()[0]
    s = inp.shape[2:4]
    hh = s[0] if isinstance(s[0], int) and s[0] > 0 else 640
    ww = s[1] if isinstance(s[1], int) and s[1] > 0 else 640
    h, w = img_bgr.shape[:2]

    r = min(hh / h, ww / w)
    nw, nh = int(round(w * r)), int(round(h * r))
    dw, dh = (ww - nw) / 2.0, (hh - nh) / 2.0

    img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    img = cv2.copyMakeBorder(img,
                             int(round(dh - 0.1)), int(round(dh + 0.1)),
                             int(round(dw - 0.1)), int(round(dw + 0.1)),
                             cv2.BORDER_CONSTANT, value=(114, 114, 114))
    img = (img / 255.0).transpose(2, 0, 1)[np.newaxis].astype(np.float32)

    raw = layout_session.run(None, {inp.name: img})[0]
    boxes = np.squeeze(raw)

    scores = boxes[:, 4]
    mask = scores > thr
    boxes, scores = boxes[mask], scores[mask]
    if len(boxes) == 0:
        return []

    class_ids = boxes[:, -1].astype(int)
    bboxes = boxes[:, :4].copy()
    bboxes[:, [0, 2]] -= dw
    bboxes[:, [1, 3]] -= dh
    sf = np.array([w / nw, h / nh, w / nw, h / nh], dtype=np.float32)
    bboxes = np.multiply(bboxes, sf)

    results = []
    for cls_id in np.unique(class_ids):
        idx = np.where(class_ids == cls_id)[0]
        keep = _nms(bboxes[idx], scores[idx], 0.45)
        for k in keep:
            i = idx[k]
            lbl = LAYOUT_LABELS[class_ids[i]] if class_ids[i] < len(LAYOUT_LABELS) else "text"
            results.append({
                "type": lbl.lower(),
                "bbox": [float(v) for v in bboxes[i].tolist()],
                "score": float(scores[i]),
            })
    return _merge_layout_regions(results)
