# backend/api.py
from typing import List, Dict, Any, Optional, Generator
import time

from .core.db import Database
from .core.auth import AuthManager
from .core.parser import DocumentParser
from .core.rag import RAGManager
from .core.chat import ChatManager
from .core.models import model_manager


class Api:
    """
    API chính - Tất cả method trong class này sẽ tự động trở thành endpoint
    nhờ cơ chế auto-dispatching của sidecar.py (getattr(api, method))
    """

    def __init__(self):
        self.db = Database()
        self.auth = AuthManager()
        self.parser = DocumentParser()
        self.rag = RAGManager()
        self.chat_manager = ChatManager()
        self.model_manager = model_manager

    # ========================= AUTH =========================
    def login(self, email: str, password: str) -> Dict:
        """Đăng nhập người dùng"""
        user = self.auth.authenticate_user(email, password)
        if user:
            return {
                "success": True,
                "user": user,
                "message": f"Chào mừng {user['name']}!"
            }
        return {"success": False, "message": "Email hoặc mật khẩu không đúng"}

    # ========================= DOCUMENT PARSER =========================
    def parse_document(self, file_path: str, filename: str) -> Dict:
        """Parse file và trả về nội dung text"""
        start = time.time()
        text = self.parser.parse_file(file_path, filename)
        duration = round(time.time() - start, 2)

        return {
            "success": True,
            "filename": filename,
            "text": text,
            "processing_time": duration
        }

    # ========================= FILE MANAGEMENT =========================
    def save_uploaded_file(self, user_email: str, department: str, 
                          filename: str, parsed_text: str, file_size_kb: float,
                          conversation_id: Optional[int] = None) -> Dict:
        file_id = self.db.file_save(
            user_email=user_email,
            department=department,
            filename=filename,
            parsed_text=parsed_text,
            file_size_kb=file_size_kb,
            conversation_id=conversation_id
        )
        return {"success": True, "file_id": file_id, "filename": filename}

    def get_user_files(self, user_email: str) -> List[Dict]:
        return self.db.file_get_list(user_email)

    def get_file_text(self, file_id: int, user_email: str) -> Optional[str]:
        return self.db.file_get_text(file_id, user_email)

    # ========================= CHAT =========================
    def chat(self, 
             messages: List[Dict], 
             context: Optional[str] = None, 
             mode: str = "RAG",
             model_name: Optional[str] = None,
             temperature: float = 0.3) -> Generator[Dict, None, None]:
        """
        Endpoint chat chính - hỗ trợ streaming qua PROGRESS protocol
        """
        if model_name is None:
            model_name = self.model_manager.get_default_model()

        # Load LLM
        llm = self.model_manager.get_llm(
            model_name=model_name,
            temperature=temperature
        )
        self.chat_manager.set_llm(llm)

        # Load embeddings nếu dùng RAG
        if "RAG" in mode and context:
            embeddings = self.model_manager.get_embeddings()
            self.rag.set_embeddings(embeddings)

        # Stream response
        yield from self.chat_manager.stream_chat(
            messages=messages,
            context=context,
            mode=mode,
            model_name=model_name,
            temperature=temperature
        )

    # ========================= CONVERSATION =========================
    def create_conversation(self, user_email: str, department: str, 
                          title: str, files_used: list, mode: str) -> int:
        return self.db.conv_create(user_email, department, title, files_used, mode)

    def add_message(self, conv_id: int, role: str, content: str):
        self.db.conv_add_message(conv_id, role, content)

    def get_conversations(self, user_email: str) -> List[Dict]:
        return self.db.conv_get_list(user_email)

    def get_conversation_messages(self, conv_id: int) -> List[Dict]:
        return self.db.conv_get_messages(conv_id)

    def delete_conversation(self, conv_id: int):
        self.db.conv_delete(conv_id)

    # ========================= UTILS =========================
    def health(self) -> Dict:
        """Kiểm tra sức khỏe service"""
        return {
            "status": "ok",
            "timestamp": time.time(),
            "features": ["parser", "rag", "chat", "auth", "db"],
            "default_model": self.model_manager.get_default_model()
        }

    def list_models(self) -> List[str]:
        """Lấy danh sách model Ollama có sẵn"""
        return self.model_manager.list_available_models()

    def get_departments(self) -> Dict:
        """Trả về danh sách phòng ban"""
        from .core.auth import DEPARTMENTS
        return DEPARTMENTS