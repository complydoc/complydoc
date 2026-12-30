"""Read what people upload to Open WebUI with complydoc, before it is indexed."""

import hmac
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote

import complydoc as cd

KEY = os.environ["COMPLYDOC_KEY"]
LIMIT = 100 * 1024 * 1024
gateway = cd.Gateway()


class Extraction(BaseHTTPRequestHandler):
    def do_PUT(self) -> None:
        if not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {KEY}"):
            return self.answer(401, {"error": "wrong key"})
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/process" or not 0 < size <= LIMIT:
            return self.answer(400, {"error": "send one file to /process"})
        # Only the kind of file is taken from the name, so it cannot point outside the folder.
        name = unquote(self.headers.get("X-Filename", "")).lower()
        kind = next((kind for kind in cd.supported_extensions() if name.endswith(kind)), "")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, f"upload{kind}")
            file.write_bytes(self.rfile.read(size))
            safe = gateway.read(file)
        # Nothing read means nothing checked: Open WebUI shows this as a failed upload.
        if safe.verdict == "unread":
            return self.answer(422, {"error": f"complydoc could not read it: {safe.unread}"})
        found = {"verdict": safe.verdict, "masked": safe.masked, "hidden": safe.hidden}
        pages = [
            {"page_content": text, "metadata": {"page": page, **found}} for page, text in safe.pages
        ]
        self.answer(200, pages)

    def answer(self, status: int, body: object) -> None:
        content = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8790), Extraction).serve_forever()
