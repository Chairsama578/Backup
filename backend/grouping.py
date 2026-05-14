"""DeepDoc-style layout-to-paragraph grouping.

Assigns each text line to a layout region, drops garbage/skip types,
then returns one paragraph per layout region.
"""

import re
from collections import Counter, defaultdict
from functools import cmp_to_key

import numpy as np

from backend.layout import LAYOUT_ORDER, GARBAGE_LAYOUTS

_GARBAGE_PATT = [
    r"^•+$",
    r"^[0-9]{1,2} / ?[0-9]{1,2}$",
    r"^[0-9]{1,2} of [0-9]{1,2}$",
    r"^http://[^ ]{12,}",
    r"\(cid *: *[0-9]+ *\)",
]


def _is_garbage(text):
    return any(re.search(p, text) for p in _GARBAGE_PATT)


def _overlapped_area(a, b, ratio=True):
    if b["x0"] > a["x1"] or b["x1"] < a["x0"]:
        return 0
    if b["bottom"] < a["top"] or b["top"] > a["bottom"]:
        return 0
    x0_ = max(b["x0"], a["x0"]); x1_ = min(b["x1"], a["x1"])
    t_  = max(b["top"], a["top"]); b_  = min(b["bottom"], a["bottom"])
    ov  = (b_ - t_) * (x1_ - x0_) if (a["x1"] - a["x0"]) and (a["bottom"] - a["top"]) else 0
    if ov > 0 and ratio:
        ov /= (a["x1"] - a["x0"]) * (a["bottom"] - a["top"])
    return ov


def _find_overlapped(box, boxes, thr=0.3):
    best_i, best_ov, best_ov2 = None, thr, 0
    for i, b in enumerate(boxes):
        ov  = _overlapped_area(box, b)
        ov2 = _overlapped_area(b, box)
        if (ov, ov2) <= (best_ov, best_ov2):
            continue
        best_i, best_ov, best_ov2 = i, ov, ov2
    return best_i


def group_with_layout(line_data, layout_regions):
    # Convert lines to DeepDoc box format
    lines = []
    for polygon, text in line_data:
        xs = [p[0] for p in polygon]; ys = [p[1] for p in polygon]
        lines.append({
            "polygon": polygon, "text": text,
            "x0": float(min(xs)), "x1": float(max(xs)),
            "top": float(min(ys)), "bottom": float(max(ys)),
            "layout_type": None, "layoutno": None,
        })

    if not layout_regions:
        lines.sort(key=lambda l: (l["top"], l["x0"]))
        return [{"box": l["polygon"], "text": l["text"]} for l in lines if l["text"].strip()]

    # Convert layout regions to DeepDoc format
    lts = []
    for idx, r in enumerate(layout_regions):
        x0, y0, x1, y1 = r["bbox"]
        lts.append({
            "type": r["type"], "score": r["score"],
            "x0": float(x0), "x1": float(x1),
            "top": float(y0), "bottom": float(y1),
            "idx": idx, "visited": False,
        })

    # Sort Y-firstly
    if lts:
        mean_h = np.mean([lt["bottom"] - lt["top"] for lt in lts]) / 2

        def _lt_cmp(a, b):
            diff = a["top"] - b["top"]
            return diff if abs(diff) >= mean_h else a["x0"] - b["x0"]

        lts = sorted(lts, key=cmp_to_key(_lt_cmp))

    # Assign lines to layout regions in priority order
    garbages = {}

    def _find_layout(ty):
        lts_ = [lt for lt in lts if lt["type"] == ty]
        i = 0
        while i < len(lines):
            if lines[i]["layout_type"]:
                i += 1
                continue
            if _is_garbage(lines[i]["text"]):
                lines.pop(i)
                continue
            ii = _find_overlapped(lines[i], lts_, thr=0.4)
            if ii is None:
                lines[i]["layout_type"] = ""
                i += 1
                continue
            lts_[ii]["visited"] = True
            if ty in GARBAGE_LAYOUTS:
                garbages.setdefault(ty, []).append(lines[i]["text"])
                lines.pop(i)
                continue
            lines[i]["layoutno"] = lts_[ii]["idx"]
            lines[i]["layout_type"] = "figure" if ty == "equation" else ty
            i += 1

    for ty in LAYOUT_ORDER:
        _find_layout(ty)

    # Drop recurring garbage text (headers/footers on multiple pages)
    garbage_set = set()
    for texts in garbages.values():
        for g, c in Counter(texts).items():
            if c > 1:
                garbage_set.add(g)

    # Group lines by layoutno
    groups = defaultdict(list)
    unassigned = []
    for line in lines:
        if line["text"].strip() in garbage_set:
            continue
        if line["layoutno"] is None:
            unassigned.append(line)
            continue
        groups[line["layoutno"]].append(line)

    lt_by_idx = {lt["idx"]: lt for lt in lts}
    sorted_keys = sorted(groups.keys(), key=lambda idx: lts.index(lt_by_idx[idx]))

    paragraphs = []
    for idx in sorted_keys:
        grp = sorted(groups[idx], key=lambda l: (l["top"], l["x0"]))
        lt = lt_by_idx[idx]
        box = [[lt["x0"], lt["top"]], [lt["x1"], lt["top"]],
               [lt["x1"], lt["bottom"]], [lt["x0"], lt["bottom"]]]
        paragraphs.append({"box": box, "text": "\n".join(l["text"] for l in grp)})

    # Unassigned lines (no matching layout region) — include as paragraphs
    if unassigned:
        unassigned.sort(key=lambda l: (l["top"], l["x0"]))
        gap_threshold = 10
        cur = [unassigned[0]]
        for l in unassigned[1:]:
            if l["top"] - cur[-1]["bottom"] > gap_threshold:
                b = cur[0]
                paragraphs.append({"box": [[b["x0"], b["top"]], [b["x1"], b["top"]],
                                           [b["x1"], b["bottom"]], [b["x0"], b["bottom"]]],
                                   "text": "\n".join(li["text"] for li in cur)})
                cur = [l]
            else:
                cur.append(l)
        if cur:
            b = cur[0]
            paragraphs.append({"box": [[b["x0"], b["top"]], [b["x1"], b["top"]],
                                       [b["x1"], b["bottom"]], [b["x0"], b["bottom"]]],
                               "text": "\n".join(li["text"] for li in cur)})

    # Sort all paragraphs by vertical position (top-to-bottom)
    paragraphs.sort(key=lambda p: p["box"][0][1])

    return paragraphs
