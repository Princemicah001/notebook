# Notebook

A shared, mobile-friendly rich-text notebook hosted on Vercel. Every browser opening the same URL reads and edits the same persistent document.

## How shared storage works

- One canonical Yjs document is stored as a single private Vercel Blob file at `state.bin`.
- The editor reads that file on startup and automatically checks for changes about every 650 ms.
- Edits are written back to the same file after a short debounce. ETag conditional writes prevent one browser from silently replacing a newer version.
- No device pairing, account sign-in, Firebase, Redis, SQL database or always-on server is required.
- The Node.js and Python endpoints are serverless functions; Vercel Blob is the persistent file storage.

## Features

- Tiptap rich-text editor with Yjs conflict-aware document merging.
- Bold, italic, underline, strikethrough, highlights, headings, lists, quotes and code blocks.
- Paragraph alignment, editable tables, horizontal dividers and image embeds by URL.
- Clickable links that open in a new tab, with metadata previews where available.
- Version history: manual checkpoints plus automatic checkpoints every five minutes when content has changed; restore a saved version for everyone.
- Local draft cache so typing is not blocked while the shared file is reconnecting.

## Notes

Anyone with the notebook URL can read and edit. Link metadata fetches only public HTTP/HTTPS pages and blocks local/private network destinations. Images are embedded by URL rather than uploaded. Version history is shared by all devices.
