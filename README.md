# Notebook

A shared, mobile-friendly rich-text notebook on Vercel.

## Features

- Collaborative rich-text editing powered by Tiptap and Yjs CRDT.
- Bold, italic, underline, headings, lists, quotes, code blocks and dividers.
- Clickable links open in a new tab; link previews load title, description, domain and Open Graph image.
- Insert images by URL.
- Manual named-by-time version history with restore.
- Immutable Yjs updates and private Vercel Blob storage.
- Python 3.12 API; no Node.js server, Firebase, Redis or database.

## Notes

Anyone with the notebook URL can read and edit. Link metadata fetches only public HTTP/HTTPS pages and blocks local/private network destinations. Images are embedded by URL, not uploaded to the notebook. History versions are created with the Save version button.
