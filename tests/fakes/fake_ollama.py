"""A fake Ollama server: a local HTTP server that answers /api/chat like Ollama does.

Tests point OLLAMA_URL at it, so the real LiteLLM code builds and sends the real request. That lets tests check
what actually goes over the wire (think: false, the options, the JSON schema) without the Mac.

By default it answers with the expected JSON for the claim it finds in the request (data/claims/expected/),
wrapped in DSPy's field markers when the request comes from DSPy. Tests can queue their own replies instead.
"""

from __future__ import annotations

import json
import re
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

EXPECTED_DIR = Path(__file__).resolve().parents[2] / "data" / "claims" / "expected"
_CLAIM_REF = re.compile(r"DGI-CLM-\d{4}-(\d{4})")


def expected_reply(body: dict) -> str:
    """Find the claim reference in the user messages and return that claim's expected JSON."""
    for message in reversed(body["messages"]):
        if message["role"] != "user":
            continue
        match = _CLAIM_REF.search(message["content"])
        if match:
            answer = (EXPECTED_DIR / f"claim_{int(match.group(1)):03d}.json").read_text(encoding="utf-8")
            if "[[ ## claim ## ]]" in body["messages"][0]["content"]:  # DSPy ChatAdapter
                return f"[[ ## claim ## ]]\n{answer}\n\n[[ ## completed ## ]]"
            return answer
    return "{}"


class FakeOllama:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.replies: deque[str] = deque()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 (http.server naming)
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path != "/api/chat":
                    self._send(404, {"error": f"fake has no {self.path}"})
                    return
                fake.requests.append(body)
                content = fake.replies.popleft() if fake.replies else expected_reply(body)
                prompt_tokens = sum(len(m["content"].split()) for m in body["messages"])
                self._send(
                    200,
                    {
                        "model": body["model"],
                        "created_at": "2026-12-07T00:00:00Z",
                        "message": {"role": "assistant", "content": content},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": prompt_tokens,
                        "eval_count": len(content.split()),
                    },
                )

            def _send(self, status: int, payload: dict) -> None:
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> FakeOllama:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.shutdown()
        self._server.server_close()
