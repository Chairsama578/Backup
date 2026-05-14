# ChatBoxOCR

Vietnamese OCR + AI ChatBox — Electron desktop app with Ollama-powered document Q&A.

## Architecture

```
Frontend (JS) ──IPC──> Electron main ──stdin──> Python sidecar
                      (callApi)            getattr(api, method)(**params)
                                                    │
                          ┌─────────────────────────┼──────────────────────┐
                          │                         │                      │
                     ocr() / export_docx()    chat() / login()     create_conversation()
                          │                         │                      │
                    backend/ocr_engine.py    backend/core/chat.py    backend/core/db.py
                    (PP-OCRv5 + VNCV)        (LangChain + Ollama)   (SQLite)
```

Any method added to `backend/api.py` is automatically callable from the frontend — no routing changes needed.

## Project structure

```
├── electron/          Electron main process + preload (IPC bridge)
├── frontend/          Renderer — HTML / CSS / vanilla JS
├── backend/           Python sidecar
│   ├── sidecar.py     stdin/stdout JSON-RPC server
│   ├── api.py         Api class — auto-dispatched methods
│   ├── ocr_engine.py  PP-OCRv5 + VNCV OCR orchestrator
│   ├── detection.py   PP-OCRv5 DBNet text-line detection
│   ├── recognition.py VNCV VietOCR encoder-decoder
│   ├── layout.py      YOLOv10 layout detection
│   ├── grouping.py    DeepDoc paragraph grouping
│   ├── vocab.py       Vietnamese character vocabulary
│   └── core/          Chat + Auth + DB services
│       ├── chat.py    LangChain + Ollama streaming chat
│       ├── rag.py     ChromaDB RAG pipeline
│       ├── models.py  Model helpers (qwen2.5:3b)
│       ├── db.py      SQLite database
│       ├── auth.py    Authentication
│       └── parser.py  Multi-format document parser
├── chatbot/           Interface reference
├── models/            ONNX model files
├── monitor/           Debug overlay (CPU/RAM/GPU)
└── scripts/           Build + model download scripts
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- [Ollama](https://ollama.com) with models:
  ```bash
  ollama pull qwen2.5:3b
  ollama pull nomic-embed-text
  ```
- ONNX OCR models in `models/` (see `models/download.py`)

## Quick start

```bash
# 1. Python venv + deps
python -m venv venv
venv\Scripts\pip install -r requirements.txt

# 2. Node deps
npm install

# 3. Start
npm start
```

## Default logins

| Email | Password | Role |
|-------|----------|------|
| admin@companyname.com | Admin@2024! | superadmin |
| it@companyname.com | IT@2024! | superadmin |
| boss@companyname.com | Boss@2024! | superadmin |

User accounts are created via the DB (see `backend/core/auth.py`).

## API methods

All methods in `backend/api.py` are auto-dispatched. Frontend calls via `window.electronAPI.callApi(method, params)`.

| Method | Description |
|--------|-------------|
| `ocr(file_path)` | Run OCR pipeline on file |
| `export_docx(pages_json, save_path)` | Export to .docx |
| `login(email, password)` | Authenticate user |
| `chat(messages, context, mode)` | LLM chat with streaming |
| `parse_document(file_path, filename)` | Parse office docs |
| `save_uploaded_file(...)` | Save file to DB |
| `get_user_files(user_email)` | List user files |
| `create_conversation(...)` | New conversation |
| `get_conversations(user_email)` | List conversations |
| `get_conversation_messages(conv_id)` | Load chat history |
| `delete_conversation(conv_id)` | Delete conversation |
| `add_message(conv_id, role, content)` | Save a message |
| `health()` | Service health check |
