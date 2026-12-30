"""The example servers in the guides, sent the requests Open WebUI and LiteLLM send."""

from __future__ import annotations

import importlib.util
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from http.server import HTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "docs" / "examples"
EMAIL = "maria.lopes@example.com"
Send = Callable[..., tuple[int, Any]]


def load(name: str, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setenv("COMPLYDOC_KEY", "right")
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def serve():
    servers = []

    def start(handler: type) -> Send:
        server = HTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)

        def send(method: str, path: str, body: bytes, headers: dict[str, str]) -> tuple[int, Any]:
            url = f"http://127.0.0.1:{server.server_port}{path}"
            request = urllib.request.Request(url, body, headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=30) as reply:
                    return reply.status, json.load(reply)
            except urllib.error.HTTPError as error:
                return error.code, json.load(error)

        return send

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_open_webui_gets_masked_pages(serve, monkeypatch):
    send = serve(load("open_webui", monkeypatch).Extraction)
    headers = {"Authorization": "Bearer right", "X-Filename": "..%2F..%2Fnote.txt"}
    status, pages = send("PUT", "/process", f"Write to {EMAIL} today.".encode(), headers)
    assert status == 200
    assert "Write to" in pages[0]["page_content"]
    assert EMAIL not in json.dumps(pages)
    unknown = {**headers, "X-Filename": "note.xyz"}
    assert send("PUT", "/process", b"text", unknown)[0] == 422
    wrong = {**headers, "Authorization": "Bearer wrong"}
    assert send("PUT", "/process", b"text", wrong)[0] == 401


def test_litellm_gets_masked_texts_and_tool_arguments(serve, monkeypatch):
    send = serve(load("litellm_guardrail", monkeypatch).Guardrail)

    def ask(body: dict[str, Any], key: str = "right") -> tuple[int, Any]:
        path = "/beta/litellm_basic_guardrail_api"
        return send("POST", path, json.dumps(body).encode(), {"x-api-key": key})

    call = {"id": "1", "function": {"name": "mail", "arguments": json.dumps({"to": EMAIL})}}
    status, answer = ask({"texts": [f"Write to {EMAIL}."], "tool_calls": [call]})
    assert (status, answer["action"]) == (200, "GUARDRAIL_INTERVENED")
    assert EMAIL not in json.dumps(answer)
    assert ask({"texts": ["Good morning."]})[1] == {"action": "NONE"}
    assert ask({"texts": ["See this."], "images": ["data:"]})[1]["action"] == "BLOCKED"
    assert ask({"texts": [EMAIL]}, key="wrong")[0] == 401
