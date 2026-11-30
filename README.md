# Notebook

A minimal shared text notebook. Every device connected to the same deployed app sees the same text in real time.

## Run locally

```bash
npm install
npm start
```

Open http://localhost:3000 on your devices (on the same network, use the computer's local IP address).

## Deploy

Deploy this repository as a **Node.js Web Service** on a host that supports persistent WebSocket connections, such as Render. Set the build command to `npm install` and the start command to `npm start`.

This app intentionally has no database. The shared text is held in server memory and is cleared whenever the server restarts or redeploys. It is a simple shared scratchpad, not durable storage. Anyone who can access the app can read and edit the shared text.

Vercel serverless functions are not suitable for this persistent WebSocket server.
