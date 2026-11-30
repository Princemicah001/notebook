from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
import json
import re
import sys
import uuid

from vercel.blob import sync as blob
from vercel.blob.errors import BlobNotFoundError

PREFIX = "updates/"
LEGACY_PATH = "notebook.txt"
MAX_UPDATE_BYTES = 256_000
ID_PATTERN = re.compile(r"^[a-f0-9]{32}$")


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(body)

    def send_bytes(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(body)

    def get_manifest(self):
        updates = []
        for item in blob.query_blobs(prefix=PREFIX, page_size=1000):
            pathname = item.pathname
            if not pathname.startswith(PREFIX) or not pathname.endswith(".bin"):
                continue
            update_id = pathname[len(PREFIX):-4]
            if ID_PATTERN.fullmatch(update_id):
                updates.append({"id": update_id})

        # Legacy text is returned only while no CRDT updates have been created.
        legacy_text = ""
        if not updates:
            try:
                legacy = blob.get_blob(LEGACY_PATH, access="private")
                legacy_text = legacy.body.decode("utf-8")
            except BlobNotFoundError:
                pass

        return {"updates": updates, "legacyText": legacy_text}

    def do_GET(self):
        query = parse_qs(urlsplit(self.path).query)
        update_ids = query.get("id", [])
        if update_ids:
            update_id = update_ids[0]
            if not ID_PATTERN.fullmatch(update_id):
                return self.send_json(400, {"error": "Invalid update id"})
            try:
                result = blob.get_blob(f"{PREFIX}{update_id}.bin", access="private")
                return self.send_bytes(200, result.body)
            except BlobNotFoundError:
                return self.send_json(404, {"error": "Update not found"})
            except Exception as exc:
                print(f"Notebook update read failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Storage temporarily unavailable"})

        try:
            return self.send_json(200, self.get_manifest())
        except Exception as exc:
            print(f"Notebook manifest failed: {exc}", file=sys.stderr)
            return self.send_json(502, {"error": "Could not read shared notebook"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "Invalid request length"})

        if length <= 0 or length > MAX_UPDATE_BYTES:
            return self.send_json(413, {"error": "Update is empty or too large"})

        update = self.rfile.read(length)
        if len(update) != length:
            return self.send_json(400, {"error": "Incomplete update"})

        update_id = uuid.uuid4().hex
        try:
            blob.put_blob(
                f"{PREFIX}{update_id}.bin",
                update,
                access="private",
                add_random_suffix=False,
                content_type="application/octet-stream",
            )
            return self.send_json(201, {"ok": True, "id": update_id})
        except Exception as exc:
            print(f"Notebook update save failed: {exc}", file=sys.stderr)
            return self.send_json(502, {"error": "Could not save update"})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
