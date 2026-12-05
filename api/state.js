import { get, put } from "@vercel/blob";

export const config = {
  api: {
    bodyParser: false,
  },
};

const DOCUMENT_PATH = "state.bin";
const MAX_BYTES = 4 * 1024 * 1024;

function send(res, status, payload) {
  res.statusCode = status;
  res.setHeader("Cache-Control", "no-store, max-age=0");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(payload));
}

async function readBody(req) {
  const chunks = [];
  let size = 0;

  for await (const chunk of req) {
    const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
    size += buffer.length;
    if (size > MAX_BYTES) {
      const error = new Error("Document is too large");
      error.statusCode = 413;
      throw error;
    }
    chunks.push(buffer);
  }

  return Buffer.concat(chunks, size);
}

async function readDocument(req, res) {
  const result = await get(DOCUMENT_PATH, {
    access: "private",
    ifNoneMatch: req.headers["if-none-match"],
    useCache: false,
  });

  res.setHeader("Cache-Control", "no-store, max-age=0");

  if (!result) {
    res.statusCode = 404;
    res.end();
    return;
  }

  res.setHeader("ETag", result.blob.etag);
  res.setHeader("Content-Type", "application/octet-stream");

  if (result.statusCode === 304 || !result.stream) {
    res.statusCode = 304;
    res.end();
    return;
  }

  const reader = result.stream.getReader();
  const chunks = [];
  let size = 0;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const chunk = Buffer.from(value);
    chunks.push(chunk);
    size += chunk.length;
  }

  res.statusCode = 200;
  res.setHeader("Content-Length", String(size));
  res.end(Buffer.concat(chunks, size));
}

async function writeDocument(req, res) {
  const body = await readBody(req);
  if (!body.length) return send(res, 400, { error: "Empty document" });

  const expectedEtag = req.headers["if-match"];
  try {
    const saved = await put(DOCUMENT_PATH, body, {
      access: "private",
      addRandomSuffix: false,
      allowOverwrite: Boolean(expectedEtag),
      contentType: "application/octet-stream",
      ...(expectedEtag ? { ifMatch: expectedEtag } : {}),
    });

    res.setHeader("Cache-Control", "no-store, max-age=0");
    res.setHeader("ETag", saved.etag);
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.statusCode = 200;
    res.end(JSON.stringify({ ok: true, etag: saved.etag }));
  } catch (error) {
    const detail = String(error?.message || "");
    const isConflict =
      error?.status === 409 ||
      error?.statusCode === 409 ||
      error?.statusCode === 412 ||
      error?.name === "BlobPreconditionFailedError" ||
      /precondition|already exists|etag.*match|status.?412/i.test(detail);

    if (isConflict) {
      return send(res, 409, { error: "The shared document changed; reload and merge before saving" });
    }

    console.error("Shared document write failed:", error);
    return send(res, 502, { error: "Could not write the shared document" });
  }
}

export default async function handler(req, res) {
  try {
    if (req.method === "GET") return await readDocument(req, res);
    if (req.method === "POST") return await writeDocument(req, res);

    res.setHeader("Allow", "GET, POST");
    return send(res, 405, { error: "Method not allowed" });
  } catch (error) {
    console.error("Shared document endpoint failed:", error);
    return send(res, error?.statusCode || 502, {
      error: error?.statusCode === 413 ? "Document exceeds the 4 MB limit" : "Shared storage is temporarily unavailable",
    });
  }
}
