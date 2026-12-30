"""Filter every prompt that goes through a LiteLLM proxy, before it reaches a model."""

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

import complydoc as cd

KEY = os.environ["COMPLYDOC_KEY"]
gateway = cd.Gateway()


def check(request: dict) -> dict:
    # Pictures and attached files are not text, so nothing here could check them.
    parts = [
        part
        for message in request.get("structured_messages") or []
        if isinstance(message.get("content"), list)
        for part in message["content"]
    ]
    if request.get("images") or any(part["type"] not in ("text", "input_text") for part in parts):
        return {"action": "BLOCKED", "blocked_reason": "complydoc only checks text"}
    texts = request.get("texts") or []
    calls = request.get("tool_calls") or []
    safe = {
        "texts": [gateway(text) for text in texts],
        "tool_calls": [{**call, "function": clean(call["function"])} for call in calls],
    }
    if safe == {"texts": texts, "tool_calls": calls}:
        return {"action": "NONE"}
    return {"action": "GUARDRAIL_INTERVENED", **safe}


def clean(function: dict) -> dict:
    return {**function, "arguments": gateway(function["arguments"])}


class Guardrail(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        allowed = hmac.compare_digest(self.headers.get("x-api-key", ""), KEY)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        answer = check(json.loads(body)) if allowed else {"error": "wrong key"}
        content = json.dumps(answer).encode()
        self.send_response(200 if allowed else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8791), Guardrail).serve_forever()
