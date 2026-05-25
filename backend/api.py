"""Python API — OCR + Chat + Auth + DB. All methods auto-dispatched by sidecar."""

import json
from pathlib import Path
from typing import Dict, List, Optional
import sys

from docx import Document

from backend.ocr_engine import load_models, ocr_file
from backend.core.db import Database
from backend.core.auth import AuthManager, DEPARTMENTS, SUPERADMIN_CREDENTIALS
from backend.core.parser import DocumentParser

ALLOWED_EXTS = {'.pdf', '.png', '.jpg', '.jpeg', '.docx', '.xlsx', '.xls', '.csv', '.pptx'}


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

        # RAG cache: only rebuild vectorstore when context changes
        self._last_rag_context_hash: Optional[int] = None

    # ── Lazy OCR model loading ───────────────────────────────────────────────

    def _ensure_models(self):
        if self._detector is None:
            self._detector, self._layout, self._recognizer = load_models()

    # ── OCR (our pipeline — PP-OCRv5 + VNCV) ────────────────────────────────

    def ocr(self, file_path: str) -> dict:
        filename = Path(file_path).name
        ext = Path(file_path).suffix.lower()
        print(f"[API] OCR called for: {filename} (EXT: {ext})")
        
        if ext not in ALLOWED_EXTS:
            return {'error': f'Unsupported format: {ext}'}
        
        # Office documents and other text-based formats
        if ext in {'.docx', '.xlsx', '.xls', '.csv', '.pptx', '.txt'}:
            try:
                text = self.parser.parse_file(file_path, filename)
                print(f"[API] Parsed office/text doc: {filename}, length: {len(text)}")
                # Map to the same structure expected by frontend
                paragraphs = [{"text": line} for line in text.split("\n") if line.strip()]
                return {
                    "text": text,
                    "pages": [{
                        "size": [800, 1000],
                        "image": None,
                        "paragraphs": paragraphs
                    }]
                }
            except Exception as e:
                print(f"[API] Error parsing {filename}: {e}")
                return {'error': str(e)}

        # PDF and Images use the OCR engine
        try:
            self._ensure_models()
            res = ocr_file(file_path, self._detector, self._layout, self._recognizer)
            print(f"[API] OCR completed for {filename}, text length: {len(res.get('text', ''))}")
            return res
        except Exception as e:
            print(f"[API] OCR error for {filename}: {e}")
            return {'error': str(e)}

    # ── Office document parser ──────────────────────────────────────────────

    def parse_document(self, file_path: str, filename: str) -> dict:
        """Unified parser for chat attachments — same logic as ocr() but returns simple dict."""
        print(f"[API] parse_document called for: {filename}")
        try:
            # Re-use ocr() logic to get text
            res = self.ocr(file_path)
            if "error" in res:
                return {"success": False, "error": res["error"]}
            
            text = res.get("text", "")
            print(f"[API] parse_document SUCCESS for {filename}, length: {len(text)}")
            return {"success": True, "filename": filename, "text": text}
        except Exception as e:
            print(f"[API] parse_document EXCEPTION for {filename}: {e}")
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

    def get_file_text_by_name(self, filename: str, user_email: str) -> Optional[str]:
        return self.db.file_get_text_by_name(filename, user_email)

    def delete_file(self, file_id: int, user_email: str) -> Dict:
        """Xoa mot file da upload."""
        self.db.file_delete(file_id, user_email)
        return {"success": True}

    def delete_all_files(self, user_email: str) -> Dict:
        """Xoa tat ca file cua user."""
        self.db.file_delete_all(user_email)
        return {"success": True}

    # ── User management ─────────────────────────────────────────────────────

    def list_users(self) -> List[Dict]:
        return self.db.user_list_all()

    def create_user(self, username: str, email: str, password: str,
                    name: str = "", level: str = "user",
                    department: str = "", created_by: str = "") -> Dict:
        try:
            self.db.create_user(
                username=username, email=email, password=password,
                name=name, level=level, department=department,
                created_by=created_by)
            return {"success": True, "message": f"Da tao user {username}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def update_user(self, email: str, **kwargs) -> Dict:
        """Cap nhat user. Ho tro: name, level, department, password."""
        try:
            self.db.user_update(email, **kwargs)
            return {"success": True, "message": f"Da cap nhat user {email}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def delete_user(self, email: str) -> Dict:
        """Xoa user (khong xoa superadmin)."""
        if email in SUPERADMIN_CREDENTIALS:
            return {"success": False, "error": "Cannot delete superadmin"}
        try:
            self.db.delete_user(email)
            return {"success": True, "message": f"Da xoa user {email}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ── Chat ────────────────────────────────────────────────────────────────

    def _ensure_chat(self):
        """Lazy-load chat/RAG modules."""
        if self._chat_manager is None:
            from backend.core.rag import RAGManager
            from backend.core.chat import ChatManager
            self._rag = RAGManager()
            self._chat_manager = ChatManager()

    def chat(self,
             messages: List[Dict],
             context: Optional[str] = None,
             mode: str = "RAG",
             temperature: float = 0.3,
             conv_id: Optional[int] = None) -> Dict:
        """Chat with optional RAG retrieval."""
        try:
            self._ensure_chat()

            # --- CRITICAL: Reload context from DB for subsequent messages ---
            if conv_id and (not context or context.strip() == ""):
                context = self.db.file_get_text_by_conv(conv_id)

            # --- RAG mode: retrieve relevant chunks ---
            rag_context = None
            if context and "RAG" in mode:
                from backend.core.models import get_embeddings
                self._rag.set_embeddings(get_embeddings())

                # Rebuild vectorstore only when context changes
                ctx_hash = hash(context)
                if self._last_rag_context_hash != ctx_hash:
                    from langchain_core.documents import Document
                    doc = Document(
                        page_content=context,
                        metadata={"source": "current_document"}
                    )
                    chunks = self._rag.split_docs([doc])
                    if chunks:
                        from langchain_community.vectorstores import Chroma
                        self._rag.reset_vectorstore()
                        self._rag.vectorstore = Chroma.from_documents(
                            documents=chunks,
                            embedding=self._rag.embeddings,
                        )
                    self._last_rag_context_hash = ctx_hash

                # Retrieve relevant chunks for the last user message
                query = messages[-1]["content"] if messages else ""
                if query and self._rag.vectorstore:
                    retrieved = self._rag.retrieve(query, k=6)
                    rag_context = self._rag.build_context(retrieved, max_length=8000)
                    
                    # Fallback if RAG finds nothing but global context exists
                    if "Không tìm thấy tài liệu liên quan" in rag_context and len(context) > 0:
                        rag_context = context[:4000]
                else:
                    rag_context = context

            # --- Stream via chat manager ---
            import sys
            full_text = ""
            final_context = rag_context or context

            for chunk in self._chat_manager.stream_chat(
                messages=messages,
                context=final_context,
                mode=mode,
                temperature=temperature
            ):
                if chunk.get("error"):
                    return {"reply": "", "error": chunk["error"]}
                if chunk.get("token"):
                    full_text += chunk["token"]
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

    def get_conversation_files(self, conv_id: int) -> List[Dict]:
        return self.db.file_get_by_conv(conv_id)

    def delete_conversation(self, conv_id: int) -> Dict:
        self.db.conv_delete(conv_id)

    def rename_conversation(self, conv_id: int, title: str):
        self.db.conv_rename(conv_id, title)

    # ── Models ──────────────────────────────────────────────────────────────

    def list_models(self) -> List[str]:
        """Lấy danh sách các model LLM có sẵn từ Ollama."""
        from backend.core.models import list_available_models
        return list_available_models()

    # ── Health ──────────────────────────────────────────────────────────────

    def health(self) -> Dict:
        return {
            "status": "ok",
            "features": [
                "ocr", "parser", "rag", "chat", "auth", "db",
                "user_mgmt", "file_delete"
            ]
        }
