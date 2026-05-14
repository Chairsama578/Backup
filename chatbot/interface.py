"""Chatbot interface — implement this to plug in your own chatbot.

All chatbot implementations MUST subclass ChatbotBase.
Your implementation can use:
  - A local LLM (llama-cpp-python, transformers)
  - A cloud API (Gemini, OpenAI, Claude)
  - A RAG pipeline with vector DB (ChromaDB, FAISS, pgvector)
  - Any combination of the above

The OCR pipeline calls set_document() with extracted text before the user
starts chatting. Your implementation receives this text and should use it
as context for answering user questions.
"""

from abc import ABC, abstractmethod
from typing import Iterator


class ChatbotBase(ABC):
    """Abstract base for chatbot implementations.

    Subclass this, implement the two abstract methods, then pass your instance
    to api.set_chatbot() in backend/sidecar.py.
    """

    @abstractmethod
    def set_document(self, text: str) -> None:
        """Called after OCR completes. Receives full extracted document text.

        Use this to:
        - Store in a vector DB / RAG pipeline
        - Build a prompt context
        - Index document chunks for retrieval
        - Initialize conversation state
        """
        ...

    @abstractmethod
    def chat(self, message: str) -> str:
        """Return a complete response for the given user message.

        Must use the document context previously set via set_document().
        Called by the Electron frontend when the user sends a chat message.
        """
        ...

    def reset(self) -> None:
        """Optional: reset conversation state between documents."""
        pass
