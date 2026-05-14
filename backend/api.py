# Mẫu trích xuất logic trong api.py
from parser import DocumentParser
from rag_store import RagStore
import database as db

class Api:
    def __init__(self):
        self.parser = DocumentParser()
        self.rag = RagStore()

    def process_local_file(self, user_email: str, department: str, file_path: str, use_ocr: bool):
        # 1. Trích xuất text trực tiếp từ đường dẫn máy tính
        filename = os.path.basename(file_path)
        file_size_kb = os.path.getsize(file_path) / 1024
        
        parsed_text = self.parser.extract_text(file_path, use_ocr)
        
        # 2. Lưu metadata vào DB (Lưu ý: Bạn có thể lưu path thay vì toàn bộ text nếu file quá lớn)
        file_id = db.file_save(user_email, department, filename, parsed_text, file_size_kb)
        
        return {"file_id": file_id, "status": "success"}

    def chat_rag(self, messages: list, conv_id: int):
        query = messages[-1]["content"]
        
        # 3. Kéo context từ thư viện Vector tĩnh
        context = self.rag.retrieve_context(collection_name=f"conv_{conv_id}", query=query)
        
        # 4. Đẩy vào LLM để stream kết quả...
        # ...