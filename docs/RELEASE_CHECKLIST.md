# Release Checklist (CreatorOS AI Desktop and Android)

## Pre-release
- [ ] Backend deployed and reachable.
- [ ] `SECRET_KEY` set in production.
- [ ] Database migrations applied.
- [ ] First-run setup tested.
- [ ] No default credentials in client bundle.

## Artifacts
- [ ] `release/CreatorOS-AI-Setup-x64.exe` present.
- [ ] `release/CreatorOS-AI-Android.apk` present.

## Verification
- [ ] Windows installer installs and launches.
- [ ] Android APK installs and launches.
- [ ] Login and first-run setup work.
- [ ] Backend health endpoint returns ok.

## External (blocked)
- [ ] Real platform publishing credentials (BLOCKED_EXTERNAL).
- [ ] C2PA signing certificate (BLOCKED_EXTERNAL).
