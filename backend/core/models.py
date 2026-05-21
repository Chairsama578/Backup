# backend/core/models.py
from typing import Optional
import subprocess

from langchain_ollama import OllamaEmbeddings, ChatOllama


class ModelManager:
    """
    Quản lý tất cả các model (Embeddings + LLM)
    - Lazy loading
    - Tự động detect model có sẵn từ Ollama
    """

    def __init__(self):
        self.embeddings = None
        self.llm = None
        self.available_models = None

    # ====================== EMBEDDINGS ======================
    def get_embeddings(self, model_name: str = "nomic-embed-text"):
        """Lấy Embeddings model (dùng cho RAG)"""
        if self.embeddings is None or getattr(self.embeddings, "model", None) != model_name:
            try:
                self.embeddings = OllamaEmbeddings(model=model_name)
                print(f"✅ Embeddings loaded: {model_name}")
            except Exception as e:
                print(f"❌ Failed to load embeddings {model_name}: {e}")
                # Fallback
                self.embeddings = OllamaEmbeddings(model="nomic-embed-text")
        return self.embeddings

    # ====================== LLM ======================
    def get_llm(self, 
                model_name: str = "qwen2.5:3b",
                temperature: float = 0.3,
                num_ctx: int = 4096) -> ChatOllama:
        """Lấy LLM với cấu hình"""
        try:
            llm = ChatOllama(
                model=model_name,
                temperature=temperature,
                num_ctx=num_ctx,
                repeat_penalty=1.15,
                repeat_last_n=256,
                num_predict=2048,          # Giới hạn output
                stop=[
                    "Human:", "User:", "Assistant:",
                    "Câu hỏi:", "Question:",
                    "<|end|>", "<|eot_id|>",
                ],
            )
            print(f"✅ LLM loaded: {model_name} (temp={temperature})")
            return llm
        except Exception as e:
            print(f"❌ Failed to load LLM {model_name}: {e}")
            # Fallback model
            return ChatOllama(
                model="qwen2.5:3b",
                temperature=0.3,
                num_ctx=4096
            )

    # ====================== MODEL LIST ======================
    def list_available_models(self) -> list:
        """Lấy danh sách model Ollama có sẵn"""
        if self.available_models is not None:
            return self.available_models

        try:
            result = subprocess.run(
                ["ollama", "list"], 
                capture_output=True, 
                text=True, 
                timeout=5
            )
            lines = result.stdout.strip().split("\n")[1:]  # Bỏ header
            models = []
            for line in lines:
                if line.strip():
                    model_name = line.split()[0]
                    if "embed" not in model_name.lower():
                        models.append(model_name)
            self.available_models = models if models else ["qwen2.5:3b"]
        except Exception:
            self.available_models = ["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b"]

        return self.available_models

    def get_default_model(self) -> str:
        """Trả về model mặc định"""
        models = self.list_available_models()
        # Ưu tiên các model mạnh
        for preferred in ["qwen2.5:7b", "qwen2.5:3b", "llama3.2"]:
            for m in models:
                if preferred in m:
                    return m
        return models[0] if models else "qwen2.5:3b"


# Singleton instance
model_manager = ModelManager()

# --- Convenience functions for easier importing ---
def get_embeddings(model_name: str = "nomic-embed-text"):
    return model_manager.get_embeddings(model_name)

def get_llm(model_name: str = "qwen2.5:3b", temperature: float = 0.3):
    return model_manager.get_llm(model_name, temperature)

def list_available_models():
    return model_manager.list_available_models()