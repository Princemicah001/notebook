from http.server import BaseHTTPRequestHandler
import json
import sys

from vercel.blob import sync as blob

NOTE_PATH = "notebook.txt"
MAX_BYTES = 500_000


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            result = blob.get_blob(NOTE_PATH, access="private")
            text = result.body.decode("utf-8")
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                text = ""
            else:
                print(f"Notebook read failed: {exc}", file=sys.stderr)
                return self._send_json(502, {"error": "Storage temporarily unavailable"})

        return self._send_json(200, {"text": text})

    def do_PUT(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send_json(400, {"error": "Invalid request length"})

        if length <= 0 or length > MAX_BYTES + 1024:
            return self._send_json(413, {"error": "Notebook is too large"})

        try:
            payload = json.loads(self.rfile.read(length))
            text = payload.get("text") if isinstance(payload, dict) else None
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self._send_json(400, {"error": "Invalid JSON"})

        if not isinstance(text, str):
            return self._send_json(400, {"error": "Text must be a string"})

        if len(text.encode("utf-8")) > MAX_BYTES:
            return self._send_json(413, {"error": "Notebook is limited to 500 KB"})

        try:
            blob.put_blob(
                NOTE_PATH,
                text.encode("utf-8"),
                access="private",
                allow_overwrite=True,
                add_random_suffix=False,
                content_type="text/plain; charset=utf-8",
            )
            return self._send_json(200, {"ok": True})
        except Exception as exc:
            print(f"Notebook save failed: {exc}", file=sys.stderr)
            return self._send_json(502, {"error": "Could not save notebook"})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Allow", "GET, PUT, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
