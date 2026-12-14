# Desktop Application Guide (CreatorOS AI)

## Purpose
This guide explains how to run and build the CreatorOS AI desktop application for Windows.

## Technology
- Frontend: Next.js static export.
- Desktop shell: Tauri 2 (Rust).
- Installer: NSIS.

## Source locations
- Tauri project: `frontend/src-tauri/`
- Tauri config: `frontend/src-tauri/tauri.conf.json`
- Build script: `scripts/build-windows.bat`

## Identifier
- Application identifier: `com.creatoros.ai`

## Build (Windows)
1. Install Rust (MSVC toolchain) and Node.js.
2. Open a developer command prompt with MSVC environment.
3. Run `scripts/build-windows.bat`.
4. The installer is created under `frontend/src-tauri/target/release/bundle/nsis/`.

## Output
- Copy the installer to `release/CreatorOS-AI-Setup-x64.exe`.

## Notes
- The desktop app loads the statically exported frontend from `frontend/out`.
- Backend API URL comes from `NEXT_PUBLIC_API_URL` (default `http://localhost:8000/api/v1`).
- The backend must be reachable for data. Run the backend separately or deploy it.
- There is no login page. The app signs in by itself with `POST /api/v1/auth/local` and keeps the token in local storage.
- If the backend is stopped, the app shows a "Cannot reach the server" card with a Retry button.
- First run on an empty database shows the setup page once, to create the first administrator.

## Security
- No default Boss credentials are shipped in client code.
- `POST /auth/local` works only from this computer (client address 127.0.0.1 or ::1) and is always disabled when `APP_ENV=production` or `ALLOW_LOCAL_AUTO_LOGIN=false`.
- First-run setup creates the initial administrator.
