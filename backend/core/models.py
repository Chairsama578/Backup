"""Model helpers — qwen2.5 for chat, nomic-embed-text for embeddings."""

from langchain_ollama import OllamaEmbeddings, ChatOllama

CHAT_MODEL = "qwen2.5:3b"
EMBED_MODEL = "nomic-embed-text"


def get_embeddings():
    return OllamaEmbeddings(model=EMBED_MODEL)


def get_llm(temperature=0.3, num_ctx=4096):
    return ChatOllama(
        model=CHAT_MODEL,
        temperature=temperature,
        num_ctx=num_ctx,
        repeat_penalty=1.15,
        repeat_last_n=256,
        num_predict=2048,
        stop=["Human:", "User:", "Assistant:",
              "Cau hoi:", "Question:",
              "<|end|>", "<|eot_id|>"],
    )
