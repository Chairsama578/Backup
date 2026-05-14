"""PP-OCRv5 DBNet text-line detection."""

import cv2
import numpy as np
from shapely.geometry import Polygon
import pyclipper

_DET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 3)
_DET_STD  = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 3)


def _resize(img, limit=960):
    h, w = img.shape[:2]
    ratio = float(limit) / max(h, w) if max(h, w) > limit else 1.0
    nh = max(int(round(h * ratio / 32) * 32), 32)
    nw = max(int(round(w * ratio / 32) * 32), 32)
    return cv2.resize(img, (nw, nh)), np.array([h, w, nh / h, nw / w], dtype=np.float32)


def _preprocess(img_bgr):
    img_r, shape = _resize(img_bgr.astype(np.float32))
    img_r = (img_r / 255.0 - _DET_MEAN) / _DET_STD
    tensor = img_r.transpose(2, 0, 1)[np.newaxis].astype(np.float32)
    return tensor, shape[np.newaxis]


def _order_pts(pts):
    pts = np.array(pts, dtype=np.float32)
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    tmp = np.delete(pts, [np.argmin(s), np.argmax(s)], axis=0)
    diff = np.diff(tmp, axis=1)
    rect[1] = tmp[np.argmin(diff)]
    rect[3] = tmp[np.argmax(diff)]
    return rect


class DBPostProcess:
    def __init__(self, thresh=0.3, box_thresh=0.5, max_candidates=1000, unclip_ratio=2.0):
        self.thresh = thresh
        self.box_thresh = box_thresh
        self.max_candidates = max_candidates
        self.unclip_ratio = unclip_ratio
        self.min_size = 3

    def _mini_boxes(self, contour):
        bb = cv2.minAreaRect(contour)
        pts = sorted(cv2.boxPoints(bb).tolist(), key=lambda x: x[0])
        i1, i4 = (0, 1) if pts[1][1] > pts[0][1] else (1, 0)
        i2, i3 = (2, 3) if pts[3][1] > pts[2][1] else (3, 2)
        return [pts[i1], pts[i2], pts[i3], pts[i4]], min(bb[1])

    def _score(self, bitmap, box):
        h, w = bitmap.shape[:2]
        b = box.copy()
        xmin = np.clip(int(np.floor(b[:, 0].min())), 0, w - 1)
        xmax = np.clip(int(np.ceil(b[:, 0].max())),  0, w - 1)
        ymin = np.clip(int(np.floor(b[:, 1].min())), 0, h - 1)
        ymax = np.clip(int(np.ceil(b[:, 1].max())),  0, h - 1)
        mask = np.zeros((ymax - ymin + 1, xmax - xmin + 1), dtype=np.uint8)
        b[:, 0] -= xmin; b[:, 1] -= ymin
        cv2.fillPoly(mask, b.reshape(1, -1, 2).astype(np.int32), 1)
        return cv2.mean(bitmap[ymin:ymax + 1, xmin:xmax + 1], mask)[0]

    def _unclip(self, box):
        poly = Polygon(box)
        d = poly.area * self.unclip_ratio / poly.length
        ofs = pyclipper.PyclipperOffset()
        ofs.AddPath(box, pyclipper.JT_ROUND, pyclipper.ET_CLOSEDPOLYGON)
        return np.array(ofs.Execute(d))

    def __call__(self, pred, shape_list):
        if pred.ndim == 4:
            pred = pred[:, 0, :, :]
        seg = pred > self.thresh
        results = []
        for i in range(pred.shape[0]):
            src_h, src_w = int(shape_list[i][0]), int(shape_list[i][1])
            ph, pw = pred.shape[1], pred.shape[2]
            mask = seg[i].astype(np.uint8)
            contours, _ = cv2.findContours(mask * 255, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            boxes = []
            for cnt in contours[:self.max_candidates]:
                pts, sside = self._mini_boxes(cnt)
                if sside < self.min_size:
                    continue
                pts_arr = np.array(pts, dtype=np.float32)
                if self._score(pred[i], pts_arr) < self.box_thresh:
                    continue
                expanded = self._unclip(pts_arr)
                if len(expanded) != 1:
                    continue
                exp_pts, sside2 = self._mini_boxes(expanded.reshape(-1, 1, 2))
                if sside2 < self.min_size + 2:
                    continue
                box = np.array(exp_pts, dtype=np.float32)
                box[:, 0] = np.clip(np.round(box[:, 0] / pw * src_w), 0, src_w)
                box[:, 1] = np.clip(np.round(box[:, 1] / ph * src_h), 0, src_h)
                boxes.append(box.astype(np.int32))
            results.append(boxes)
        return results


def detect_text_lines(img_bgr, det_session):
    tensor, shape_list = _preprocess(img_bgr)
    out = det_session.run(None, {det_session.get_inputs()[0].name: tensor})[0]
    boxes_list = DBPostProcess()(out, shape_list)
    result = []
    for box in boxes_list[0]:
        pts = _order_pts(box.astype(np.float32))
        w = int(np.linalg.norm(pts[0] - pts[1]))
        h = int(np.linalg.norm(pts[0] - pts[3]))
        if w > 3 and h > 3:
            result.append(pts.astype(np.int32))
    return result
