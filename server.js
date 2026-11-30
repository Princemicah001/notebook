const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { WebSocketServer, WebSocket } = require("ws");

const PORT = Number(process.env.PORT || 3000);
const PUBLIC_DIR = path.join(__dirname, "public");
let notebookText = "";
let revision = 0;

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://localhost").pathname;
  const requested = pathname === "/" ? "index.html" : pathname.replace(/^\/+/, "");
  const filePath = path.resolve(PUBLIC_DIR, requested);

  if (!filePath.startsWith(PUBLIC_DIR + path.sep) && filePath !== path.join(PUBLIC_DIR, "index.html")) {
    res.writeHead(403);
    return res.end("Forbidden");
  }

  fs.readFile(filePath, (error, data) => {
    if (error) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      return res.end("Not found");
    }
    const ext = path.extname(filePath);
    const types = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml" };
    res.writeHead(200, { "Content-Type": types[ext] || "application/octet-stream", "Cache-Control": "no-store" });
    res.end(data);
  });
});

const wss = new WebSocketServer({ server, path: "/sync" });

function broadcast(payload) {
  const message = JSON.stringify(payload);
  for (const client of wss.clients) {
    if (client.readyState === WebSocket.OPEN) client.send(message);
  }
}

wss.on("connection", (socket) => {
  socket.send(JSON.stringify({ type: "snapshot", text: notebookText, revision }));

  socket.on("message", (raw) => {
    if (raw.length > 1024 * 1024) return;
    let message;
    try { message = JSON.parse(raw.toString()); } catch { return; }
    if (message.type !== "edit" || typeof message.text !== "string") return;

    // Keep the notebook deliberately lightweight: text lives in process memory.
    notebookText = message.text.slice(0, 500_000);
    revision += 1;
    broadcast({ type: "snapshot", text: notebookText, revision });
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`Notebook listening on port ${PORT}`);
});