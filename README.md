# Notebook

A minimal shared text notebook deployed on Vercel.

## Architecture

- Static, mobile-first HTML/CSS/JavaScript interface.
- Small Python Vercel function.
- Private Vercel Blob storage.
- Yjs CRDT updates are stored as separate immutable files.
- Devices exchange updates every 700 ms; concurrent edits merge instead of replacing the entire document.
- No Node.js server, Firebase, Redis, or database.

## Run / deploy

Vercel uses Python 3.12 and installs `vercel-blob==0.6.0` from `requirements.txt`. The Vercel Blob store is connected to the project.

## Notes

Anyone with the Notebook link can read and edit the document. The Blob store is private and is accessed only by the Python API. The editor is intended for shared plain text; simultaneous edits converge using Yjs. Updates are append-only, so storage history grows as edits are made.
