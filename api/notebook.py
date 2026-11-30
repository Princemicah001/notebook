from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from datetime import datetime, timezone
import base64
import json
import sys
import uuid

from vercel.blob import sync as blob

UPDATE_PREFIX = "notebook/updates/"
MAX_UPDATE_BYTES = 500_000
OVERLAP_MS = 2_000


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            query = parse_qs(urlparse(self.path).query)
            since_ms = max(0, int(query.get("since", ["0"])[0]))
            cutoff_ms = max(0, since_ms - OVERLAP_MS)
            updates = []
            newest_ms = since_ms

            # Each edit is a new immutable Blob. There is no shared mutable
            # document file to overwrite, so devices cannot race to replace it.
            for item in blob.query_blobs(prefix=UPDATE_PREFIX, page_size=1000):
                uploaded_at = getattr(item, "uploaded_at", None)
                if uploaded_at is None:
                    continue
                if uploaded_at.tzinfo is None:
                    uploaded_at = uploaded_at.replace(tzinfo=timezone.utc)
                at_ms = int(uploaded_at.timestamp() * 1000)
                if at_ms < cutoff_ms:
                    continue

                result = blob.get_blob(item.url, access="private")
                updates.append({
                    "id": item.pathname,
                    "at": at_ms,
                    "update": base64.b64encode(result.body).decode("ascii"),
                })
                newest_ms = max(newest_ms, at_ms)

            updates.sort(key=lambda update: (update["at"], update["id"]))
            server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
            return self._send_json(200, {"updates": updates, "serverTime": server_time_ms, "cursor": server_time_ms})
        except Exception as exc:
            print(f"Notebook sync read failed: {exc}", file=sys.stderr)
            return self._send_json(502, {"error": "Could not read notebook updates"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send_json(400, {"error": "Invalid request length"})

        if length <= 0 or length > MAX_UPDATE_BYTES:
            return self._send_json(413, {"error": "Update is too large"})

        update = self.rfile.read(length)
        if not update:
            return self._send_json(400, {"error": "Empty update"})

        pathname = UPDATE_PREFIX + uuid.uuid4().hex + ".bin"
        try:
            uploaded = blob.put_blob(
                pathname,
                update,
                access="private",
                content_type="application/octet-stream",
                add_random_suffix=False,
                allow_overwrite=False,
            )
            return self._send_json(201, {
                "ok": True,
                "id": uploaded.pathname,
                "etag": uploaded.etag,
            })
        except Exception as exc:
            print(f"Notebook sync write failed: {exc}", file=sys.stderr)
            return self._send_json(502, {"error": "Could not save notebook update"})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
