# ChatBoxOCR

Vietnamese OCR + Document ChatBox — Electron desktop app.

**OCR**: PP-OCRv5 detection + YOLOv10 layout + VNCV VietOCR recognition.
**Chat**: Pluggable chatbot module — implement `chatbot/interface.py` to add your LLM/RAG.

## Project structure

```
├── electron/          Electron main process + preload (IPC bridge)
├── frontend/          Renderer — HTML / CSS / vanilla JS
├── backend/           Python sidecar — OCR pipeline + API
│   ├── sidecar.py     stdin/stdout JSON-RPC server
│   ├── api.py         Api class — auto-dispatched methods
│   ├── ocr_engine.py  OCR orchestrator
│   ├── detection.py   PP-OCRv5 DBNet text-line detection
│   ├── recognition.py VNCV VietOCR encoder-decoder
│   ├── layout.py      YOLOv10 layout detection
│   ├── grouping.py    DeepDoc paragraph grouping
│   └── vocab.py       Vietnamese character vocabulary
├── chatbot/           ★ Chatbot module — implement here
│   ├── interface.py   Abstract base class (ChatbotBase)
│   ├── stub.py        Placeholder implementation
│   └── README.md      Implementation guide
├── models/            ONNX model files + download script
├── monitor/           Debug overlay (CPU/RAM/GPU)
└── scripts/           Build scripts
```

## Quick start

```bash
# 1. Create venv and install Python deps
python -m venv venv
venv\Scripts\pip install -r requirements.txt

# 2. Download ONNX models (see models/download.py)
python models/download.py

# 3. Install Node deps and start
npm install
npm start
```

## How to implement the chatbot

See **[chatbot/README.md](chatbot/README.md)** for the step-by-step guide.

TL;DR:
1. Subclass `ChatbotBase` in `chatbot/interface.py`
2. Implement `set_document(text)` and `chat(message) -> str`
3. Wire your class in `backend/sidecar.py` (one line change)
4. The Electron IPC and frontend UI already handle everything else

## How it works

```
Frontend (JS) ──IPC──> Electron main ──stdin──> Python sidecar
                                                    │
                                      getattr(api, method)(**params)
                                                    │
                          ┌─────────────────────────┼──────────────────┐
                          │                         │                  │
                       ocr()                  chat_set_document()   chat()
                          │                         │                  │
                      ocr_engine.py            chatbot.set_document()  chatbot.chat()
```

Adding a method to `backend/api.py` makes it automatically callable from the frontend — no routing config needed.
