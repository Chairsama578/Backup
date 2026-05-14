# Chatbot — architecture overview

The chatbot is implemented in `backend/core/` by the DB/AI team.
You DON'T need to touch the Electron shell or frontend.

## Where the code lives

```
backend/core/
├── chat.py        # ChatManager — prompts, LLM streaming via LangChain + Ollama
├── rag.py         # RAGManager — ChromaDB vectorstore, chunking, retrieval
├── models.py      # Model helpers — qwen2.5:3b + nomic-embed-text
├── db.py          # SQLite — users, conversations, messages, files
├── auth.py        # AuthManager — login, superadmin, departments
└── parser.py      # DocumentParser — DOCX, XLSX, PPTX, CSV, PDF text extraction
```

## How it wires in

1. `backend/api.py` — the `Api` class directly instantiates all services
2. `backend/sidecar.py` — auto-dispatches any Api method via `getattr(api, method)`
3. `electron/main.js` — generic `call-api` IPC handler forwards to sidecar
4. `electron/preload.js` — exposes `callApi(method, params)` to the frontend
5. Frontend calls `window.electronAPI.callApi("login", {...})`, etc.

## Adding a new API method

Just add a method to the `Api` class in `backend/api.py`.
It's instantly callable from the frontend via `window.electronAPI.callApi("newMethod", params)`.
No Electron or frontend changes needed.

## Model

Hardcoded to `qwen2.5:3b` for chat and `nomic-embed-text` for embeddings.
Ollama must be installed and both models pulled:
```bash
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```
