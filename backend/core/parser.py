# backend/core/parser.py
import os
import io
import re
import base64
import tempfile
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
import numpy as np
from PIL import Image

# Optional dependencies
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    import torch
    import torch.nn as nn
    import torchvision.transforms as T
    from torchvision import models as tv_models
    from huggingface_hub import hf_hub_download
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

try:
    from pymupdf4llm import to_markdown
except ImportError:
    to_markdown = None

# =============================================================
# CONFIG
# =============================================================
TABLE_CHUNK_ROWS = 50

_SCAN_PLACEHOLDERS = (
    "[Trang scan — chưa cài EasyOCR",
    "[Trang scan — easyocr chưa cài",
    "[Trang scan — không đọc được",
    "[Không đọc được text]",
    "[Lỗi] Không đọc được nội dung PDF",
    "[ERROR PDF",
)


class DocumentParser:
    """Xử lý toàn bộ việc parse tài liệu: PDF, Word, Excel, PPTX, Image, OCR..."""

    def __init__(self):
        self._ocr_reader = None
        self._table_detector = None
        self._text_corrector = None

    # ====================== LAZY LOAD MODELS ======================
    def _get_ocr_reader(self):
        if self._ocr_reader is None and EASYOCR_AVAILABLE:
            try:
                self._ocr_reader = easyocr.Reader(['vi', 'en'], gpu=False)
            except Exception:
                self._ocr_reader = None
        return self._ocr_reader

    def _get_table_detector(self):
        if self._table_detector is None and TORCH_AVAILABLE:
            try:
                mp = hf_hub_download(
                    repo_id="protonx-models/protonx-table-detector",
                    filename="model/table_detector.pth",
                    local_dir="/tmp/protonx_td"
                )
                m = tv_models.mobilenet_v2(weights=None)
                m.classifier[1] = nn.Linear(m.classifier[1].in_features, 2)
                m.load_state_dict(torch.load(mp, map_location="cpu"))
                m.eval()
                self._table_detector = m
            except Exception:
                self._table_detector = None
        return self._table_detector

    def _get_text_corrector(self):
        if self._text_corrector is None and TRANSFORMERS_AVAILABLE:
            try:
                tok = AutoTokenizer.from_pretrained("protonx-models/protonx-legal-tc")
                mdl = AutoModelForSeq2SeqLM.from_pretrained("protonx-models/protonx-legal-tc")
                mdl.eval()
                self._text_corrector = (tok, mdl)
            except Exception:
                self._text_corrector = (None, None)
        return self._text_corrector

    # ====================== HELPERS ======================
    def _text_is_empty_or_scan(self, text: str) -> bool:
        stripped = text.strip()
        if not stripped:
            return True
        real_lines = []
        for line in stripped.splitlines():
            ls = line.strip()
            if not ls:
                continue
            if ls.startswith("=== Trang") and ls.endswith("==="):
                continue
            if any(ls.startswith(p) for p in _SCAN_PLACEHOLDERS):
                continue
            real_lines.append(ls)
        return len(real_lines) == 0

    def _has_table_protonx(self, img_array) -> bool:
        m = self._get_table_detector()
        if m is None:
            return True
        try:
            from PIL import Image as _PIL
            img = _PIL.fromarray(img_array) if isinstance(img_array, np.ndarray) else img_array
            t = T.Compose([T.Resize((224, 224)), T.ToTensor()])(img.convert("RGB")).unsqueeze(0)
            with torch.no_grad():
                _, pred = torch.max(m(t), 1)
            return pred.item() == 1
        except Exception:
            return True

    def _correct_text_protonx(self, text: str) -> str:
        tok, mdl = self._get_text_corrector()
        if tok is None or not text.strip():
            return text
        try:
            import re
            MAX = 120
            sentences = re.split(r'(?<=[.!?\n])\s*', text)
            out = []
            for s in sentences:
                if not s.strip():
                    out.append(s)
                    continue
                inp = tok(s, return_tensors="pt", truncation=True, max_length=MAX)
                with torch.no_grad():
                    gen = mdl.generate(**inp, num_beams=5, max_new_tokens=MAX, early_stopping=True)
                out.append(tok.decode(gen[0], skip_special_tokens=True))
            return " ".join(out)
        except Exception:
            return text

    # ====================== MAIN ENTRY POINT ======================
    def parse_file(self, path: str, filename: str) -> str:
        """Parse bất kỳ file nào → trả về text"""
        name_lower = filename.lower().strip()

        try:
            if name_lower.endswith(".pdf"):
                text = self._parse_pdf(path, filename)
            elif name_lower.endswith(".docx"):
                text = self._parse_docx(path, filename)
            elif name_lower.endswith((".xlsx", ".xls")):
                text = self._parse_excel(path, filename)
            elif name_lower.endswith(".csv"):
                text = self._parse_csv(path, filename)
            elif name_lower.endswith(".pptx"):
                text = self._parse_pptx(path, filename)
            elif name_lower.endswith((".jpg", ".jpeg", ".png")):
                text = self._parse_image(path, filename)
            else:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    text = f.read()

            # Special handling for unreadable scanned PDF — try OCR
            if name_lower.endswith(".pdf") and self._text_is_empty_or_scan(text):
                ocr_text = self._ocr_pdf_fallback(path, filename)
                if ocr_text and not self._text_is_empty_or_scan(ocr_text):
                    return ocr_text
                return (
                    f"[SCAN_PDF_UNREADABLE] File '{filename}' là PDF scan (ảnh) "
                    f"nhưng không đọc được text. Vui lòng kiểm tra EasyOCR hoặc Vision API."
                )
            return text

        except Exception as e:
            return f"[ERROR {filename}]: {str(e)}"

    # ====================== PARSE FUNCTIONS ======================
    # (Toàn bộ logic gốc của bạn được giữ nguyên)

    def _parse_excel(self, path: str, name: str) -> str:
        import openpyxl
        import datetime

        _EXCEL_EPOCH = datetime.date(1899, 12, 30)
        _SERIAL_MIN = 1
        _SERIAL_MAX = 2958465

        def _is_excel_serial(val):
            return isinstance(val, (int, float)) and _SERIAL_MIN <= val <= _SERIAL_MAX

        def _serial_to_date(val):
            return (_EXCEL_EPOCH + datetime.timedelta(days=int(val))).strftime("%Y-%m-%d")

        try:
            wb = openpyxl.load_workbook(path, data_only=True)
            all_sheets = []

            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                date_cols = set()
                all_rows_raw = list(ws.iter_rows(values_only=False))

                for row in all_rows_raw:
                    for c_idx, cell in enumerate(row):
                        if isinstance(cell.value, (datetime.datetime, datetime.date)):
                            date_cols.add(c_idx)
                        elif isinstance(cell.value, (int, float)):
                            fmt = cell.number_format or ""
                            if any(t in fmt.lower() for t in ("yy", "dd", "mm", "hh", "ss")) and _is_excel_serial(cell.value):
                                date_cols.add(c_idx)

                def _cell_str(cell, c_idx):
                    val = cell.value
                    if val is None: return ""
                    if isinstance(val, datetime.datetime):
                        return val.strftime("%Y-%m-%d %H:%M") if (val.hour or val.minute) else val.strftime("%Y-%m-%d")
                    if isinstance(val, datetime.date):
                        return val.strftime("%Y-%m-%d")
                    if isinstance(val, (int, float)) and c_idx in date_cols and _is_excel_serial(val):
                        try:
                            return _serial_to_date(val)
                        except:
                            pass
                    if isinstance(val, (int, float)):
                        return str(int(val)) if isinstance(val, float) and val == int(val) else str(val)
                    return str(val)

                all_sheets.append(f"=== Sheet: {sheet_name} ===")
                rows_out = []
                for row in all_rows_raw:
                    if all(c.value is None for c in row):
                        continue
                    cells = [_cell_str(c, idx) for idx, c in enumerate(row)]
                    rows_out.append("| " + " | ".join(cells) + " |")
                all_sheets.append("\n".join(rows_out))

            return "\n\n".join(all_sheets)

        except Exception as e:
            # Fallback pandas
            try:
                import pandas as pd
                dfs = pd.read_excel(path, dtype=str, header=None, sheet_name=None)
                parts = []
                for sname, df in dfs.items():
                    df = df.fillna("")
                    parts.append(f"=== Sheet: {sname} ===")
                    for _, row in df.iterrows():
                        if row.eq("").all(): continue
                        rows_out = "| " + " | ".join(str(v).strip() for v in row) + " |"
                        parts.append(rows_out)
                return "\n\n".join(parts)
            except Exception as e2:
                return f"[Lỗi Excel: {e} | fallback: {e2}]"

    def _parse_csv(self, path: str, name: str) -> str:
        import pandas as pd
        encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
        for enc in encodings:
            try:
                df = pd.read_csv(path, dtype=str, header=None, encoding=enc)
                df = df.fillna("")
                rows_out = []
                for _, row in df.iterrows():
                    if row.eq("").all(): continue
                    rows_out.append("| " + " | ".join(str(v).strip() for v in row) + " |")
                return "\n".join(rows_out)
            except UnicodeDecodeError:
                continue
            except Exception as e:
                return f"[Lỗi CSV: {e}]"
        return "[Lỗi CSV: Không đọc được encoding]"

    def _parse_docx(self, path: str, name: str) -> str:
        try:
            import docx
            doc = docx.Document(path)
            parts = []

            for child in doc.element.body:
                tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag

                if tag == "p":
                    para = docx.text.paragraph.Paragraph(child, doc)
                    text_full = para.text
                    if not text_full.strip(): continue
                    style = para.style.name if para.style else ""
                    if style.startswith("Heading"):
                        level = style.replace("Heading", "").strip()
                        prefix = "#" * (int(level) if level.isdigit() else 1) + " "
                        parts.append(prefix + text_full.rstrip())
                    else:
                        parts.append(text_full.rstrip())

                elif tag == "tbl":
                    tbl = docx.table.Table(child, doc)
                    rows = []
                    max_cols = max((len(row.cells) for row in tbl.rows), default=0)
                    for r_idx, row in enumerate(tbl.rows):
                        cells = [c.text.replace("\n", " ") for c in row.cells]
                        while len(cells) < max_cols:
                            cells.append("")
                        rows.append("| " + " | ".join(cells) + " |")
                        if r_idx == 0:
                            rows.append("|" + "|".join(["---"] * max_cols) + "|")
                    if rows:
                        parts.append("\n".join(rows))

            return "\n\n".join(parts) if parts else "[Tài liệu trống]"

        except Exception as e:
            return f"[Lỗi DOCX {name}]: {e}"

    def _parse_pptx(self, path: str, name: str) -> str:
        try:
            from pptx import Presentation
            prs = Presentation(path)
            slides = []

            for i, slide in enumerate(prs.slides):
                parts = [f"=== Slide {i+1} ==="]

                def shape_sort_key(s):
                    try:
                        return (s.top or 0, s.left or 0)
                    except:
                        return (0, 0)

                for shape in sorted(slide.shapes, key=shape_sort_key):
                    if shape.has_table:
                        tbl = shape.table
                        rows = []
                        max_cols = max((len(row.cells) for row in tbl.rows), default=0)
                        for r_idx, row in enumerate(tbl.rows):
                            cells = [cell.text.replace("\n", " ") for cell in row.cells]
                            while len(cells) < max_cols: cells.append("")
                            rows.append("| " + " | ".join(cells) + " |")
                            if r_idx == 0:
                                rows.append("|" + "|".join(["---"] * max_cols) + "|")
                        if rows:
                            parts.append("[Bảng]\n" + "\n".join(rows))
                        continue

                    if not shape.has_text_frame: continue

                    lines = ["".join(run.text for run in para.runs).strip() 
                            for para in shape.text_frame.paragraphs if "".join(run.text for run in para.runs).strip()]

                    if not lines: continue
                    shape_name = (shape.name or "").lower()
                    is_title = "title" in shape_name or (hasattr(shape, "placeholder_format") and shape.placeholder_format and shape.placeholder_format.idx == 0)

                    if is_title:
                        parts.append("## " + " ".join(lines))
                    else:
                        parts.append("\n".join(lines))

                if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                    notes = slide.notes_slide.notes_text_frame.text.strip()
                    if notes:
                        parts.append(f"[Ghi chú]\n{notes}")

                slides.append("\n\n".join(parts))

            return "\n\n".join(slides) if slides else "[File PPTX không có nội dung]"

        except Exception as e:
            return f"[Lỗi PPTX {name}]: {e}"

    def _parse_pdf(self, path: str, name: str) -> str:
        """Parse PDF using PyMuPDF (fitz) - Extracts text and handles layout simply."""
        try:
            doc = fitz.open(path)
            full_text = []
            for i, page in enumerate(doc):
                text = page.get_text("text").strip()
                if text:
                    full_text.append(f"=== Trang {i+1} ===\n{text}")
                else:
                    full_text.append(f"=== Trang {i+1} ===\n[Trang scan hoặc không có text]")
            
            result = "\n\n".join(full_text)
            return result if result.strip() else "[Tài liệu PDF trống hoặc không đọc được text]"
        except Exception as e:
            return f"[ERROR PDF {name}]: {e}"

    def _ocr_pdf_fallback(self, path: str, name: str) -> str:
        """Attempt OCR on scanned PDF pages. Returns empty string on failure."""
        if not EASYOCR_AVAILABLE:
            return ""
        try:
            doc = fitz.open(path)
            pages_text = []
            MAX_PAGES = 5  # Limit OCR to first 5 pages for performance
            for i, page in enumerate(doc):
                if i >= MAX_PAGES:
                    pages_text.append(f"\n...(còn {len(doc) - MAX_PAGES} trang chua OCR)")
                    break
                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                img_array = np.array(img)
                page_text = self._ocr_image_array(img_array)
                if page_text.strip():
                    pages_text.append(f"=== Trang {i+1} ===\n{page_text}")
            return "\n\n".join(pages_text) if pages_text else ""
        except Exception:
            return ""

    def _parse_image(self, path: str, name: str) -> str:
        if not EASYOCR_AVAILABLE:
            return "[Lỗi] Chưa cài easyocr"
        try:
            reader = self._get_ocr_reader()
            if reader is None:
                return "[Lỗi] Không khởi tạo được OCR reader"

            MAX_SIDE = 1600
            img = Image.open(path).convert("RGB")
            w, h = img.size
            if max(w, h) > MAX_SIDE:
                ratio = MAX_SIDE / max(w, h)
                img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85)
            buf.seek(0)
            img_array = np.array(Image.open(buf))

            result = self._ocr_image_array(img_array)
            OCR_MAX = 8000
            return result[:OCR_MAX] + "\n...(cắt bớt)" if len(result) > OCR_MAX else result

        except Exception as e:
            return f"[ERROR OCR {name}]: {e}"

    def _ocr_image_array(self, img_array) -> str:
        reader = self._get_ocr_reader()
        if reader is None:
            return "[Lỗi] OCR reader chưa sẵn sàng"

        has_table = self._has_table_protonx(img_array)

        if has_table:
            results = reader.readtext(img_array, detail=1, paragraph=False)
        else:
            results = reader.readtext(img_array, detail=1, paragraph=True)

        if not results:
            return ""

        results = [(b, t, c) for b, t, c in results if c >= 0.30]
        if not results:
            return ""

        if not has_table:
            raw = "\n".join(t for _, t, _ in results if t.strip())
            return self._correct_text_protonx(raw)

        # --- Table OCR: cluster by rows and columns ---
        return self._ocr_table_from_results(results)

    def _ocr_table_from_results(self, results) -> str:
        """Cluster EasyOCR results into rows/columns, output pipe-delimited table."""
        import numpy as np

        # results is list of (bbox, text, confidence)
        # bbox is [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]

        if not results:
            return ""

        # Collect row candidates by Y-center
        y_centers = []
        for bbox, text, conf in results:
            ys = [p[1] for p in bbox]
            y_center = (min(ys) + max(ys)) / 2
            y_centers.append(y_center)

        if not y_centers:
            return ""

        # Cluster Y centers
        y_arr = np.array(y_centers)
        y_sorted = np.sort(y_arr)
        gaps = np.diff(y_sorted)
        if len(gaps) > 0:
            threshold = np.median(gaps) * 2.5
        else:
            threshold = 20

        # Assign row IDs
        row_ids = np.zeros(len(results), dtype=int)
        sorted_indices = np.argsort(y_arr)
        current_row = 0
        prev_y = y_arr[sorted_indices[0]]
        for idx in sorted_indices:
            if y_arr[idx] - prev_y > max(threshold, 8):
                current_row += 1
            row_ids[idx] = current_row
            prev_y = y_arr[idx]

        # Group by row, sort by X within row
        rows = {}
        for i, (bbox, text, conf) in enumerate(results):
            r = int(row_ids[i])
            xs = [p[0] for p in bbox]
            x_center = (min(xs) + max(xs)) / 2
            if r not in rows:
                rows[r] = []
            rows[r].append((x_center, text.strip()))

        # Determine number of columns from the row with most cells
        max_cols = max(len(cells) for cells in rows.values()) if rows else 0
        if max_cols == 0:
            return ""

        # Build table rows
        lines = []
        for r in sorted(rows.keys()):
            cells = sorted(rows[r], key=lambda x: x[0])
            # Distribute cells across max_cols positions
            if len(cells) < max_cols:
                xs = [c[0] for c in cells]
                col_width = (max(xs) - min(xs)) / max(1, max_cols - 1) if len(xs) > 1 else 100
                x_min = min(xs)
                row_dict = {}
                for x, text in cells:
                    col_idx = int(round((x - x_min) / max(col_width, 1)))
                    col_idx = max(0, min(col_idx, max_cols - 1))
                    if col_idx in row_dict:
                        row_dict[col_idx] += " " + text
                    else:
                        row_dict[col_idx] = text
                cell_list = [row_dict.get(i, "") for i in range(max_cols)]
            else:
                cell_list = [t for _, t in cells[:max_cols]]

            lines.append("| " + " | ".join(cell_list) + " |")

        return "\n".join(lines)
