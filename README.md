# Notebook

A minimal, mobile-first shared text notebook hosted on Vercel.

## How it works

- Static HTML/CSS/JavaScript frontend.
- One Python serverless function at `/api/notebook`.
- One private Vercel Blob object named `notebook.txt` stores the shared text.
- The page checks for edits every 2.5 seconds and saves after a short typing pause.
- No Node.js server, Firebase, Redis, or database.

## Deploy

The Vercel project is connected to the `notebook-text` Blob store. Vercel supplies the Blob token as an environment variable. Deploy the repository to Vercel with the Python runtime enabled.

## Notes

Anyone who has the Notebook link can view and edit the shared text. The stored Blob itself is private and is accessed through the API. The notebook has a 500 KB text limit. Concurrent edits use a simple last-save-wins model, so it is intended as a shared scratchpad rather than a multi-user word processor.
