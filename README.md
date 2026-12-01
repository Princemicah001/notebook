# Notebook

A shared, mobile-friendly rich-text notebook on Vercel.

## Features

- Collaborative rich-text editing powered by Tiptap and Yjs CRDT.
- Bold, italic, underline, strikethrough, highlights, headings, lists, quotes and code blocks.
- Paragraph alignment, editable tables, horizontal dividers and image embeds by URL.
- Links are clickable, open in a new tab, and automatically receive link previews with title, description, domain and Open Graph image when available.
- Version history: manual checkpoints plus automatic checkpoints every five minutes when content has changed; restore a saved version for everyone.
- Immutable Yjs updates and private Vercel Blob storage.
- Python 3.12 API; no Node.js server, Firebase, Redis or database.

## Notes

Anyone with the notebook URL can read and edit. Link metadata fetches only public HTTP/HTTPS pages and blocks local/private network destinations. Images are embedded by URL rather than uploaded. Version history is shared by all devices.
