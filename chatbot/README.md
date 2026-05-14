# Chatbot implementation guide

## Overview

You implement a single Python class that answers questions about a document.
The OCR pipeline gives you the full document text. You return responses.
Everything else — Electron IPC, frontend UI, routing — is already built.

## Step by step

### 1. Read the interface

Open `chatbot/interface.py`. Your class must subclass `ChatbotBase` and implement:

```python
class ChatbotBase(ABC):
    def set_document(self, text: str) -> None: ...
    def chat(self, message: str) -> str: ...
    def reset(self) -> None: ...  # optional
```

- **`set_document(text)`** — called after OCR finishes. You receive the full extracted text. Store it in a database, build a vector index, chunk it for RAG — whatever you need.
- **`chat(message)`** — called when the user sends a message in the chat tab. Return a string response. Use the document context from `set_document()`.
- **`reset()`** — optional. Called when a new document is loaded. Clean up conversation state.

### 2. Write your implementation

Create a new file in `chatbot/`, e.g. `chatbot/my_bot.py`:

```python
from chatbot.interface import ChatbotBase

class MyChatbot(ChatbotBase):
    def __init__(self):
        self.doc_text = ""
        self.conversation = []

    def set_document(self, text: str) -> None:
        self.doc_text = text
        self.conversation = []
        # TODO: index text into your vector DB
        # TODO: build RAG pipeline

    def chat(self, message: str) -> str:
        # TODO: call your LLM with self.doc_text as context
        # TODO: query your vector DB for relevant chunks
        return f"Response to: {message}"

    def reset(self) -> None:
        self.doc_text = ""
        self.conversation = []
```

### 3. Wire it in

Open `backend/sidecar.py`. Find this line:

```python
from chatbot.stub import StubChatbot
api.set_chatbot(StubChatbot())
```

Replace with your class:

```python
from chatbot.my_bot import MyChatbot
api.set_chatbot(MyChatbot())
```

### 4. That's it

No other changes needed. The frontend chat tab, Electron IPC, and sidecar dispatch all work regardless of which chatbot implementation is plugged in.

## What you can build

- **Gemini API** — `google-generativeai`, pass document as system prompt
- **OpenAI / Claude API** — same pattern, API key in `.env`
- **Local LLM** — `llama-cpp-python`, GGUF model in `models/`
- **RAG pipeline** — ChromaDB / FAISS for chunk retrieval + LLM for generation
- **Database-backed** — store documents + conversations in SQLite/PostgreSQL
- **Hybrid** — vector search + keyword search + reranking

## Files you DON'T need to touch

- `electron/main.js` — IPC handlers already dispatch `chat_set_document` and `chat`
- `electron/preload.js` — already exposes `chat()` and `chatSetDocument()`
- `frontend/app.js` — already wires chat form, message display, document feeding
- `frontend/index.html` — already has chat tab with messages + input
- `backend/api.py` — already has `chat()` and `chat_set_document()` methods
- `backend/sidecar.py` — already auto-dispatches all Api methods

## Testing your chatbot without the UI

```python
# test_chat.py
from chatbot.my_bot import MyChatbot

bot = MyChatbot()
bot.set_document("Nguyen Van A, sinh ngay 01/01/1990 tai Ha Noi...")
print(bot.chat("Nguyen Van A sinh nam bao nhieu?"))
```
