# Android Application Guide (CreatorOS AI)

## Purpose
This guide explains how to build the CreatorOS AI Android application.

## Technology
- Frontend: Next.js static export.
- Android shell: Capacitor 9.
- Build tool: Gradle (Android SDK).

## Source locations
- Capacitor config: `frontend/capacitor.config.ts`
- Android project: `frontend/android/`

## Build (Android)
1. Install JDK 21, Android SDK, and Android NDK.
2. Set `JAVA_HOME`, `ANDROID_SDK_ROOT`, and `ANDROID_HOME`.
3. In `frontend/`, run `NEXT_OUTPUT_EXPORT=1 npm run build`.
4. Run `npx cap sync android`.
5. In `frontend/android/`, run `./gradlew assembleDebug`.
6. The APK is at `app/build/outputs/apk/debug/app-debug.apk`.

## Output
- Copy the APK to `release/CreatorOS-AI-Android.apk`.

## Notes
- The Android app bundles the static web assets.
- Backend API URL comes from `NEXT_PUBLIC_API_URL`.
- For production, configure a reachable backend URL before building.

## Security
- No default Boss credentials are shipped in client code.
- First-run setup creates the initial administrator.
