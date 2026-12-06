# SAADA Android

Native Android prototype, Arabic-first, offline-first.

## Included in version 0.2.0

- Arabic home screen and local operating/privacy status.
- Private local knowledge notebook backed by Android SharedPreferences.
- Add, search, delete individual notes, and clear all notes with confirmation.
- Limits: 100 notes, 2,000 characters per note.
- No Android INTERNET permission, network SDK, analytics, cloud sync, or automatic data transfer.
- Android app backup is disabled in the manifest.

## Important boundaries

- Notes remain in this app's private local storage on this device.
- Clearing app data or uninstalling the app may permanently erase notes.
- This prototype does not yet provide encrypted export/import or device-to-device migration.
- The Python SAADA engine and dual-engine reasoning are not embedded or connected in this APK. The screen explicitly identifies that work as pending.
- This is a debug APK signed for development, not a production release.

## Build

The GitHub Actions workflow uses Java 17, Gradle 8.9, Android SDK 35, and Android Gradle Plugin 8.7.3.

From this directory, with Android SDK 35 and Gradle 8.9 installed:

```sh
gradle assembleDebug
```

Output: `app/build/outputs/apk/debug/app-debug.apk`

No cloud resources or billing configuration are used by this project.
