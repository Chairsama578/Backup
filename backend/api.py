"""Python API — OCR + Chat + Auth + DB. All methods auto-dispatched by sidecar."""

import json
from pathlib import Path
from typing import Dict, List, Optional
import sys

from docx import Document

from backend.ocr_engine import load_models, ocr_file
from backend.core.db import Database
from backend.core.auth import AuthManager, DEPARTMENTS
from backend.core.parser import DocumentParser
# Lazy imports: RAGManager, ChatManager, models require langchain/chromadb
# which may not be installed. They're loaded on first chat() call.

ALLOWED_EXTS = {'.pdf', '.png', '.jpg', '.jpeg'}


class Api:
    def __init__(self):
        # Our OCR (lazy-loaded)
        self._detector   = None
        self._layout     = None
        self._recognizer = None

        # Always-on services (no heavy deps)
        self.db = Database()
        self.auth = AuthManager()
        self.parser = DocumentParser()

        # Chat/RAG — lazy-loaded on first chat() call
        self._rag = None
        self._chat_manager = None

    # ── Lazy OCR model loading ───────────────────────────────────────────────

    def _ensure_models(self):
        if self._detector is None:
            self._detector, self._layout, self._recognizer = load_models()

    # ── OCR (our pipeline — PP-OCRv5 + VNCV) ────────────────────────────────

    def ocr(self, file_path: str) -> dict:
        ext = Path(file_path).suffix.lower()
        if ext not in ALLOWED_EXTS:
            return {'error': f'Unsupported format: {ext}'}
        try:
            self._ensure_models()
            return ocr_file(file_path, self._detector, self._layout, self._recognizer)
        except Exception as e:
            return {'error': str(e)}

    # ── Office document parser (theirs — DOCX, XLSX, PPTX, CSV) ─────────────

    def parse_document(self, file_path: str, filename: str) -> dict:
        try:
            text = self.parser.parse_file(file_path, filename)
            return {"success": True, "filename": filename, "text": text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ── DOCX export ─────────────────────────────────────────────────────────

    def export_docx(self, pages_json: str, save_path: str) -> dict:
        try:
            pages = json.loads(pages_json)
        except Exception as e:
            return {'success': False, 'error': str(e)}

        doc = Document()
        for i, page in enumerate(pages):
            if i > 0:
                doc.add_page_break()
            for para in page.get('paragraphs', []):
                text = para.get('text', '').strip()
                if text:
                    doc.add_paragraph(text)

        doc.save(save_path)
        return {'success': True, 'path': save_path}

    # ── Auth ────────────────────────────────────────────────────────────────

    def login(self, email: str, password: str) -> Dict:
        """Xác thực người dùng (Superadmin hoặc User từ DB)"""
        try:
            user = self.auth.authenticate_user(email, password)
            
            if user:
                return {
                    "success": True, 
                    "user": user,
                    "message": f"Chào mừng {user.get('name', 'User')}!"
                }
            else:
                return {"success": False, "message": "Email hoặc mật khẩu không đúng"}
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {"success": False, "message": "Lỗi hệ thống, vui lòng thử lại"}
        
    def get_departments(self) -> Dict:
        return DEPARTMENTS

    # ── File management ─────────────────────────────────────────────────────

    def save_uploaded_file(self, user_email: str, department: str,
                           filename: str, parsed_text: str, file_size_kb: float,
                           conversation_id: Optional[int] = None) -> Dict:
        file_id = self.db.file_save(
            user_email=user_email, department=department,
            filename=filename, parsed_text=parsed_text,
            file_size_kb=file_size_kb, conversation_id=conversation_id)
        return {"success": True, "file_id": file_id, "filename": filename}

    def get_user_files(self, user_email: str) -> List[Dict]:
        return self.db.file_get_list(user_email)

    def get_file_text(self, file_id: int, user_email: str) -> Optional[str]:
        return self.db.file_get_text(file_id, user_email)

    # ── Chat ────────────────────────────────────────────────────────────────

    def _ensure_chat(self):
        """Lazy-load chat/RAG modules (need langchain + chromadb + ollama)."""
        if self._chat_manager is None:
            from backend.core.rag import RAGManager
            from backend.core.chat import ChatManager
            self._rag = RAGManager()
            self._chat_manager = ChatManager()

    def chat(self,
             messages: List[Dict],
             context: Optional[str] = None,
             mode: str = "RAG",
             temperature: float = 0.3) -> Dict:
        """Streaming chat via PROGRESS protocol on stderr, returns final reply."""
        try:
            self._ensure_chat()
            # Prime embeddings for RAG mode
            if "RAG" in mode and context:
                from backend.core.models import get_embeddings
                self._rag.set_embeddings(get_embeddings())

            # Collect streamed tokens, relay via PROGRESS
            import sys
            full_text = ""
            for chunk in self._chat_manager.stream_chat(
                messages=messages, context=context, mode=mode,
                temperature=temperature
            ):
                if chunk.get("error"):
                    return {"reply": "", "error": chunk["error"]}
                if chunk.get("token"):
                    full_text += chunk["token"]
                    # Relay token to Electron via stderr PROGRESS
                    sys.stderr.write("PROGRESS:" +
                        json.dumps({"type": "PROGRESS", "stage": "chat_token",
                                    "token": chunk["token"], "done": False},
                                   ensure_ascii=False) + "\n")
                    sys.stderr.flush()
                if chunk.get("done"):
                    sys.stderr.write("PROGRESS:" +
                        json.dumps({"type": "PROGRESS", "stage": "chat_token",
                                    "token": "", "done": True},
                                   ensure_ascii=False) + "\n")
                    sys.stderr.flush()

            return {"reply": full_text}
        except Exception as e:
            return {"reply": "", "error": str(e)}

    # ── Conversations ───────────────────────────────────────────────────────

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

    # ── Health ──────────────────────────────────────────────────────────────

    def health(self) -> Dict:
        return {
            "status": "ok",
            "features": ["ocr", "parser", "rag", "chat", "auth", "db"]
        }
