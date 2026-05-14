"""stdin/stdout JSON-RPC server — OCR + Chat backend for the Electron app."""

import sys
import os
import json

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.api import Api


def main():
    api = Api()

    # ── Chatbot injection ──────────────────────────────────────────────────
    # The chatbot team replaces StubChatbot with their real implementation.
    # Everything else (IPC, UI, routing) works without changes.
    try:
        from chatbot.stub import StubChatbot
        api.set_chatbot(StubChatbot())
    except ImportError:
        pass  # chatbot module not yet implemented — chat() returns stub reply
    # ────────────────────────────────────────────────────────────────────────

    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue

        req_id = req.get('id')
        method  = req.get('method')
        params  = req.get('params', {})

        try:
            result   = getattr(api, method)(**params)
            response = {'id': req_id, 'result': result}
        except Exception as e:
            response = {'id': req_id, 'error': str(e)}

        sys.stdout.write(json.dumps(response, ensure_ascii=False) + '\n')
        sys.stdout.flush()


if __name__ == '__main__':
    main()
