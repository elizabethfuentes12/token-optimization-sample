"""A tiny fake OpenAI-compatible chat server (standard library only).

PURPOSE: wiring smoke test for the LIVE code path (get_model, Strands Agent, tool call round trip,
usage reporting) when no real model or API key is available. It is NOT a model. Its replies are
scripted: first turn calls the first tool offered, second turn answers "done". Its token usage is
derived from the request size (chars / 4), so it proves the plumbing reads usage, not that any
technique saves tokens on a real model. Never quote numbers from it.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def _usage(body: dict, completion_chars: int) -> dict:
    prompt = len(json.dumps(body.get("messages", [])) + json.dumps(body.get("tools", []))) // 4
    comp = max(1, completion_chars // 4)
    return {"prompt_tokens": prompt, "completion_tokens": comp, "total_tokens": prompt + comp}


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep test output quiet
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen_auth.append(self.headers.get("Authorization"))
        messages = body.get("messages", [])
        tools = body.get("tools") or []
        has_tool_result = any(m.get("role") == "tool" for m in messages)
        base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk", "created": 0, "model": body.get("model", "fake")}

        if tools and not has_tool_result:
            fn = tools[0]["function"]["name"]
            args = json.dumps({"origin": "JFK", "destination": "MIA", "date": "2030-01-15"})
            delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                                          "function": {"name": fn, "arguments": args}}]}
            finish, size = "tool_calls", len(args)
        else:
            delta = {"role": "assistant", "content": "done"}
            finish, size = "stop", 4

        chunks = [
            {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
            {**base, "choices": [], "usage": _usage(body, size)},
        ]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for c in chunks:
            self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


def start() -> tuple[HTTPServer, str]:
    """Start on a free local port. Returns (server, base_url). Call server.shutdown() when done."""
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    server.seen_auth = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/v1"
