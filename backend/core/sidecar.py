"""stdin/stdout JSON-RPC server — OCR + Chat backend for the Electron app."""

import sys
import os
import io
import json
import builtins

# Force UTF-8 on Windows — Vietnamese characters break cp1252
sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', errors='replace')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Redirect print() to stderr so it doesn't corrupt the JSON-RPC stdout stream
builtins._original_print = builtins.print
def _print_stderr(*args, **kwargs):
    kwargs.setdefault('file', sys.stderr)
    builtins._original_print(*args, **kwargs)
builtins.print = _print_stderr

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.api import Api


def main():
    api = Api()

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
