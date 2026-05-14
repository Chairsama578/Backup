"""Python API — called by the sidecar's JSON-RPC loop."""

import json
import os
from pathlib import Path

from docx import Document

from backend.ocr_engine import load_models, ocr_file

ALLOWED_EXTS = {'.pdf', '.png', '.jpg', '.jpeg'}


class Api:
    def __init__(self):
        self._detector   = None
        self._layout     = None
        self._recognizer = None
        self._chatbot    = None

    # ── Lazy model loading ──────────────────────────────────────────────────

    def _ensure_models(self):
        if self._detector is None:
            self._detector, self._layout, self._recognizer = load_models()

    # ── Chatbot injection point ─────────────────────────────────────────────
    #
    # The chatbot team implements ChatbotBase in chatbot/ and calls this
    # once at startup.  Until then, chat() returns a stub message.
    # ────────────────────────────────────────────────────────────────────────

    def set_chatbot(self, bot):
        """Inject a chatbot instance (must implement chatbot.ChatbotBase)."""
        self._chatbot = bot

    # ── OCR ─────────────────────────────────────────────────────────────────

    def ocr(self, file_path: str) -> dict:
        ext = Path(file_path).suffix.lower()
        if ext not in ALLOWED_EXTS:
            return {'error': f'Unsupported format: {ext}'}
        try:
            self._ensure_models()
            return ocr_file(file_path, self._detector, self._layout, self._recognizer)
        except Exception as e:
            return {'error': str(e)}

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

    # ── Chat ────────────────────────────────────────────────────────────────
    #
    # These two methods are auto-dispatched by sidecar.py.
    # The chatbot team ONLY needs to implement ChatbotBase — no routing changes.
    # ────────────────────────────────────────────────────────────────────────

    def chat_set_document(self, text: str) -> dict:
        """Feed OCR-extracted text to the chatbot as context."""
        if self._chatbot is None:
            return {'ok': False, 'error': 'Chatbot not configured. Set Api.set_chatbot() first.'}
        self._chatbot.set_document(text)
        return {'ok': True}

    def chat(self, message: str) -> dict:
        """Send a user message, get a chatbot response."""
        if self._chatbot is None:
            return {'reply': '[Chatbot chưa được triển khai] Hãy implement chatbot/interface.py'}
        try:
            return {'reply': self._chatbot.chat(message)}
        except Exception as e:
            return {'error': str(e)}
