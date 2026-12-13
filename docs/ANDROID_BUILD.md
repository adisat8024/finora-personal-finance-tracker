# Android APK Build Guide (Capacitor + Android Studio)

## Prerequisites
- Node.js 20+
- Android Studio (with Android SDK Platform 34+ and JDK 17+)
- Running WealthPulse backend accessible on your LAN or cloud HTTPS endpoint

## Steps to Build Installable Android APK
1. Configure `frontend/.env` with the HTTPS backend URL, for example `VITE_API_BASE_URL=https://api.yourdomain.com/api/v1`. Release builds disable cleartext HTTP; use a local HTTPS endpoint for device testing.
2. Build the production web bundle:
   ```powershell
   cd frontend
   npm install
   npm run build
   ```
3. Sync the generated Android platform with the latest frontend assets and plugins:
   ```powershell
   npx cap sync android
   ```
4. Open in Android Studio or build via Gradle:
   ```powershell
   npx cap open android
   # Or CLI debug APK:
   cd android
   .\gradlew assembleDebug
   ```
5. The installable APK will be generated at:
   `frontend/android/app/build/outputs/apk/debug/app-debug.apk`
   (Use `assembleRelease` with a signing keystore in Android Studio for production distribution.)

The Android project is checked in under `frontend/android`. A Gradle/Android SDK build has not been validated in this environment. Use an HTTPS API endpoint for release builds; cleartext HTTP traffic is disabled.
