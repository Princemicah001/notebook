from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs, urljoin
from html.parser import HTMLParser
import ipaddress
import json
import re
import socket
import sys
import time
import uuid
import urllib.request
import urllib.error

from vercel.blob import sync as blob
from vercel.blob.errors import BlobNotFoundError

PREFIX = "updates/"
STATE_PATH = "state.bin"
SNAPSHOT_PREFIX = "snapshots/"
LEGACY_PATH = "notebook.txt"
MAX_UPDATE_BYTES = 256_000
MAX_SNAPSHOT_BYTES = 1_000_000
MAX_STATE_BYTES = 4_000_000
ID_PATTERN = re.compile(r"^[a-f0-9]{32}$")


class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            value = attrs.get("content", "")
            if key and value and key not in self.meta:
                self.meta[key] = value.strip()
        elif tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title and len(self.title) < 500:
            self.title += data.strip()


def validate_public_url(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only HTTP and HTTPS links are supported")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are not allowed")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Local network URLs are not allowed")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
    except socket.gaierror as exc:
        raise ValueError("Could not resolve link host") from exc
    if not addresses:
        raise ValueError("Could not resolve link host")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("Private and reserved network addresses are not allowed")
    return parsed


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_metadata(url):
    validate_public_url(url)
    opener = urllib.request.build_opener(SafeRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": "NotebookLinkPreview/1.0", "Accept": "text/html"})
    with opener.open(request, timeout=4) as response:
        content_type = response.headers.get("Content-Type", "")
        if "text/html" not in content_type.lower():
            raise ValueError("Link does not return an HTML page")
        final_url = response.geturl()
        validate_public_url(final_url)
        raw = response.read(300_000)
    parser = MetadataParser()
    parser.feed(raw.decode("utf-8", errors="replace"))
    meta = parser.meta
    title = meta.get("og:title") or meta.get("twitter:title") or parser.title
    description = meta.get("og:description") or meta.get("description") or meta.get("twitter:description", "")
    image = meta.get("og:image") or meta.get("twitter:image", "")
    if image:
        image = urljoin(final_url, image)
        try:
            validate_public_url(image)
        except ValueError:
            image = ""
    return {
        "url": final_url,
        "domain": urlsplit(final_url).hostname or "",
        "title": title[:300],
        "description": description[:600],
        "image": image[:1500],
    }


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
            if pathname.startswith(PREFIX) and pathname.endswith(".bin"):
                update_id = pathname[len(PREFIX):-4]
                if ID_PATTERN.fullmatch(update_id):
                    updates.append({"id": update_id})
        legacy_text = ""
        if not updates:
            try:
                legacy = blob.get_blob(LEGACY_PATH, access="private")
                legacy_text = legacy.body.decode("utf-8")
            except BlobNotFoundError:
                pass
        return {"updates": updates, "legacyText": legacy_text}

    def get_history(self):
        snapshots = []
        for item in blob.query_blobs(prefix=SNAPSHOT_PREFIX, page_size=200):
            pathname = item.pathname
            name = pathname[len(SNAPSHOT_PREFIX):]
            if name.endswith(".json"):
                snapshot_id = name[:-5]
                parts = snapshot_id.split("-", 1)
                if len(parts) == 2 and parts[0].isdigit() and ID_PATTERN.fullmatch(parts[1]):
                    snapshots.append({"id": snapshot_id, "timestamp": int(parts[0])})
        snapshots.sort(key=lambda x: x["timestamp"], reverse=True)
        return {"snapshots": snapshots[:100]}

    def do_GET(self):
        query = parse_qs(urlsplit(self.path).query)
        if "state" in query:
            try:
                result = blob.get_blob(STATE_PATH, access="private")
                return self.send_bytes(200, result.body)
            except BlobNotFoundError:
                return self.send_json(404, {"error": "No compacted notebook state yet"})
            except Exception as exc:
                print(f"Notebook state read failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Could not read saved notebook state"})
        if "meta" in query:
            try:
                url = query["meta"][0]
                if len(url) > 2000:
                    return self.send_json(400, {"error": "URL too long"})
                return self.send_json(200, fetch_metadata(url))
            except Exception as exc:
                print(f"Link metadata fetch failed: {exc}", file=sys.stderr)
                return self.send_json(422, {"error": "Link preview unavailable"})
        if "history" in query:
            try:
                return self.send_json(200, self.get_history())
            except Exception as exc:
                print(f"Notebook history failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Could not read history"})
        if "snapshot" in query:
            snapshot_id = query["snapshot"][0]
            parts = snapshot_id.split("-", 1)
            if len(parts) != 2 or not parts[0].isdigit() or not ID_PATTERN.fullmatch(parts[1]):
                return self.send_json(400, {"error": "Invalid snapshot id"})
            try:
                result = blob.get_blob(f"{SNAPSHOT_PREFIX}{snapshot_id}.json", access="private")
                return self.send_json(200, json.loads(result.body.decode("utf-8")))
            except BlobNotFoundError:
                return self.send_json(404, {"error": "Snapshot not found"})
            except Exception as exc:
                print(f"Snapshot read failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Could not read snapshot"})
        if "id" in query:
            update_id = query["id"][0]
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
        query = parse_qs(urlsplit(self.path).query)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "Invalid request length"})
        if "state" in query:
            if length <= 0 or length > MAX_STATE_BYTES:
                return self.send_json(413, {"error": "Notebook state is empty or too large"})
            state_update = self.rfile.read(length)
            if len(state_update) != length:
                return self.send_json(400, {"error": "Incomplete notebook state"})
            try:
                blob.put_blob(
                    STATE_PATH, state_update, access="private",
                    add_random_suffix=False, allow_overwrite=True,
                    content_type="application/octet-stream",
                )
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                print(f"Notebook state save failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Could not save notebook state"})
        if "snapshot" in query:
            if length <= 0 or length > MAX_SNAPSHOT_BYTES:
                return self.send_json(413, {"error": "Snapshot is empty or too large"})
            try:
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or not isinstance(payload.get("content"), dict):
                    return self.send_json(400, {"error": "Invalid snapshot"})
                snapshot_id = f"{int(time.time() * 1000)}-{uuid.uuid4().hex}"
                blob.put_blob(
                    f"{SNAPSHOT_PREFIX}{snapshot_id}.json",
                    json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                    access="private", add_random_suffix=False,
                    content_type="application/json; charset=utf-8",
                )
                return self.send_json(201, {"ok": True, "id": snapshot_id})
            except Exception as exc:
                print(f"Snapshot save failed: {exc}", file=sys.stderr)
                return self.send_json(502, {"error": "Could not save snapshot"})
        if length <= 0 or length > MAX_UPDATE_BYTES:
            return self.send_json(413, {"error": "Update is empty or too large"})
        update = self.rfile.read(length)
        if len(update) != length:
            return self.send_json(400, {"error": "Incomplete update"})
        update_id = uuid.uuid4().hex
        try:
            blob.put_blob(
                f"{PREFIX}{update_id}.bin", update, access="private",
                add_random_suffix=False, content_type="application/octet-stream",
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
