# Desktop and Android Implementation Plan (CreatorOS AI)

## Stage 1: Backend and auth
- Remove default Boss credentials from bootstrap.
- Add first-run setup endpoints.
- Secure cookie flags based on environment.
- Auto-run Alembic migrations with lock.
- Restrict CORS methods and headers.

## Stage 2: Desktop
- Add Tauri 2 project.
- Enable static export via `NEXT_OUTPUT_EXPORT=1`.
- Build NSIS installer.

## Stage 3: Android
- Add Capacitor.
- Build debug APK.

## Stage 4: Testing and docs
- Backend core tests.
- Frontend production build.
- Credential scan of build output.
- Create required documentation and reports.

## External blockers
- Real publishing and C2PA signing remain BLOCKED_EXTERNAL.
