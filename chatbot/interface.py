"""Chatbot interface — reference contract.

The actual implementation lives in backend/core/ (ChatManager + RAGManager).
This file remains as documentation of the expected behavior.
"""

from abc import ABC, abstractmethod


class ChatbotBase(ABC):
    """Reference interface — implemented by backend.core.chat.ChatManager."""

    @abstractmethod
    def set_document(self, text: str) -> None: ...

    @abstractmethod
    def chat(self, message: str) -> str: ...

    def reset(self) -> None: ...
