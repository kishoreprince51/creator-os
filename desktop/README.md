# Creator OS Desktop Shell

This folder contains the Electron wrapper for Windows.

## What it does

- Starts the FastAPI backend on `127.0.0.1:8000`.
- Starts the Next.js production server on `127.0.0.1:3000`.
- Opens the Creator OS dashboard in a desktop window.
- Stops both child processes when the window closes.

## Requirements

- Node.js and npm.
- Python environment with backend dependencies.
- FFmpeg on PATH for media rendering.

Set `CREATOROS_PYTHON` to the Python executable if `python` is not on PATH.

## Build the Windows installer

Run from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File desktop/build-windows.ps1
```

The installer is written to `desktop/dist`.

## Current verification status

The wrapper source and build script exist. The Electron installer was not built or run in this environment because Electron and electron-builder are not installed. No installer success is claimed.
