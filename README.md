# ChatBoxOCR

Vietnamese OCR + AI ChatBox — Electron desktop app.

## First-time setup

### 1. Clone

```bash
git clone https://github.com/PhatTrise/ChatBoxOCRNoiBo.git
cd ChatBoxOCRNoiBo
```

### 2. Python venv + dependencies

```bash
python -m venv venv
venv\Scripts\pip install -r requirements.txt
```

### 3. Node dependencies

```bash
npm install
```

### 4. Download OCR models

```bash
npm run download-models
```

This pulls 4 ONNX files (~155 MB) from HuggingFace into `models/deepdoc/` and `models/vncv/`. Skips files that already exist.

**If HuggingFace is blocked on your network (common in Vietnam):**

```bash
set HF_ENDPOINT=https://hf-mirror.com
npm run download-models
```

### 5. (Optional) Install Ollama for chat features

Download from https://ollama.com, then:

```bash
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Chat will show an error if Ollama is not running. OCR and file scanning work without it.

### 6. Run

```bash
npx electron .
```

Or:

```bash
npm start
```

## Login

| Username | Password | Role |
|----------|----------|------|
| `admin` | `admin` | superadmin |
| `it` | `it` | superadmin |
| `boss` | `boss` | superadmin |

## How to scan a document

1. Drop a PDF, JPG, or PNG into the left panel
2. Click **Doc van ban**
3. Progress bars show: detect → layout → recognize → correct
4. Extracted Vietnamese text appears below the file pill
5. Switch to **Chat** tab (press `2`) to ask questions about the document

## Project structure

```
├── electron/          Electron main process + preload (IPC bridge)
├── frontend/          Renderer — HTML / CSS / vanilla JS
├── backend/           Python sidecar (JSON-RPC over stdin/stdout)
│   ├── sidecar.py     Server entry point
│   ├── api.py         All API methods — auto-dispatched
│   ├── ocr_engine.py  PP-OCRv5 DBNet + VNCV VietOCR pipeline
│   ├── detection.py   Text-line detection
│   ├── recognition.py Text recognition with split-and-merge
│   ├── layout.py      YOLOv10 layout analysis
│   ├── grouping.py    Paragraph grouping
│   ├── vocab.py       Vietnamese character vocabulary
│   └── core/          Auth, DB, chat, RAG services
├── chatbot/           Chatbot interface reference
├── models/            ONNX files (downloaded, not committed)
│   ├── deepdoc/       det.onnx, layout.laws.onnx
│   └── vncv/          model_encoder.onnx, model_decoder.onnx
├── scripts/           Build helpers
└── monitor/           Debug overlay (Ctrl+Shift+M)
```

## Troubleshooting

**"Sidecar timed out" or "Sidecar not running"**

The Python backend didn't start. Most common fixes:
1. Make sure you ran step 2 (`venv\Scripts\pip install -r requirements.txt`)
2. Make sure you ran step 4 (`npm run download-models`) — the OCR models must exist
3. Check the terminal for Python errors

**Login doesn't work**

Use `admin` / `admin` (not email addresses). If the sidecar isn't running, login will also fail — check the sidecar errors first.

**Chat returns an error**

Make sure Ollama is installed and running:
```bash
ollama serve        # in a separate terminal
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
pip install langchain-ollama langchain-core langchain-text-splitters langchain-community chromadb
```
