"""Stub chatbot — placeholder that shows where to plug in real logic.

TO THE CHATBOT TEAM:
  1. Read chatbot/interface.py — that's your contract.
  2. Implement a class that subclasses ChatbotBase.
  3. Open backend/sidecar.py and replace "StubChatbot" with your class.
  4. That's it. The Electron app, IPC, and UI already wire everything.

You can also edit this file directly instead of creating a new one.
"""

from chatbot.interface import ChatbotBase


class StubChatbot(ChatbotBase):
    """Dummy chatbot that echoes document stats.

    Replace the body of set_document() and chat() with real logic.
    """

    def __init__(self):
        self.doc_text = ""

    def set_document(self, text: str) -> None:
        """Store document text — replace with your DB/indexing logic."""
        self.doc_text = text

    def chat(self, message: str) -> str:
        """Return a response — replace with your LLM / RAG call."""
        if not self.doc_text:
            return "⚠️ Chưa có tài liệu. Hãy quét OCR trước."

        words = len(self.doc_text.split())
        chars = len(self.doc_text)
        return (
            f"🤖 [STUB — chưa triển khai chatbot thật]\n\n"
            f"Tài liệu hiện có {chars} ký tự, ~{words} từ.\n"
            f"Câu hỏi của bạn: \"{message}\"\n\n"
            f"→ Hãy implement chatbot/interface.py để thay thế stub này.\n"
            f"→ Xem hướng dẫn trong chatbot/README.md"
        )

    def reset(self) -> None:
        self.doc_text = ""
