# Notebook

A small shared text notebook deployed on Vercel.

## How sync works

- The browser uses Yjs, a CRDT, for collaborative text edits.
- Each edit is saved as its own immutable update in private Vercel Blob storage.
- Devices fetch new updates roughly every 850 ms and apply them locally.
- Yjs updates merge deterministically even when they arrive in a different order or more than once.
- No Node.js server, Firebase, Redis, or database is used.

## Runtime

- Static HTML/CSS/JavaScript frontend.
- One Python 3.12 Vercel Function.
- One private Vercel Blob store.
- Yjs is loaded from the browser as an ES module.

## Notes

Anyone with the Notebook link can view and edit the shared text. Updates are retained in Blob as an append-only event history. The interface is designed for a small shared scratchpad, not a large multi-document editor.
