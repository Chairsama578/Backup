import os
import fitz
import tempfile
import pandas as pd
from pymupdf4llm import to_markdown

class DocumentParser:
    def __init__(self):
        self.ocr_model = None

    def _lazy_load_ocr(self):
        if self.ocr_model is None:
            from paddleocr import PaddleOCR
            self.ocr_model = PaddleOCR(use_textline_orientation=True, lang='vi', enable_mkldnn=False)

    def extract_text(self, file_path: str, use_ocr: bool = False) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Không tìm thấy file tại: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == '.pdf':
            return self._parse_pdf(file_path, use_ocr)
        elif ext in ['.docx', '.doc']:
            return self._parse_docx(file_path)
        elif ext in ['.xlsx', '.xls', '.csv']:
            return self._parse_excel(file_path)
        elif ext == '.txt':
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            raise ValueError(f"Định dạng {ext} chưa được hỗ trợ.")

    def _parse_pdf(self, file_path: str, use_ocr: bool) -> str:
        if not use_ocr:
            return to_markdown(file_path)

        self._lazy_load_ocr()
        doc = fitz.open(file_path)
        full_text = []
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=150)
            
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_path = tmp.name
                
            try:
                pix.save(tmp_path)
                result = self.ocr_model.ocr(tmp_path, cls=True)
                if result and result[0]:
                    page_text = [line[1][0] for line in result[0]]
                    full_text.append(f"--- Trang {page_num + 1} ---\n" + "\n".join(page_text))
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                    
        doc.close()
        return "\n\n".join(full_text)

    def _parse_docx(self, file_path: str) -> str:
        import docx
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])

    def _parse_excel(self, file_path: str) -> str:
        df_dict = pd.read_excel(file_path, sheet_name=None)
        output = []
        for sheet_name, df in df_dict.items():
            output.append(f"--- Sheet: {sheet_name} ---")
            output.append(df.to_markdown(index=False))
        return "\n\n".join(output)