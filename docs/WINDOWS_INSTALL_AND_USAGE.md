# Windows Installation and Usage

Date: 2026-12-16

## Desktop shell

The desktop shell is in `desktop/`.

1. Install Python and backend dependencies.
2. Install Node.js and run `npm install` in `frontend/`.
3. Build the frontend with `npm run build`.
4. Set `CREATOROS_PYTHON` if Python is not on PATH.
5. Run `npm install` in `desktop/`.
6. Start with `npm start` or build the installer with `desktop/build-windows.ps1`.

## What the shell starts

- FastAPI backend on `127.0.0.1:8000`.
- Next.js production server on `127.0.0.1:3000`.
- Desktop window opens `/dashboard`.

## Usage

- Open the AI Director page.
- Create a project, generate a script, generate a storyboard, and generate shots.
- If an engine is unavailable, the job shows BLOCKED with the exact reason.
- Use the timeline builder and render path when real media clips exist.
- Use the existing creator, editor, production, and assembly pages for other workflows.

## Verification status

The Electron wrapper source and build script exist. The installer was not built or run because Electron and electron-builder are not installed. No installer success is claimed.
