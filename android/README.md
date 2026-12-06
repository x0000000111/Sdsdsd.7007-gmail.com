# SAADA Android

Native Android prototype, Arabic-first, offline-first.

## Included in version 0.4.0 development

- Includes the 0.3.0 encrypted local notebook features listed below.
- Adds a standalone deterministic SIRO dual-expert decision gate and unit tests; it is not yet wired to live inference or the app's chat interface.

- Arabic home screen and local operating/privacy status.
- Private local knowledge notebook: add, search, delete individual notes, and clear all notes with confirmation.
- Limits: 100 notes, 2,000 characters per note.
- Notes encrypted at rest with AES-256/GCM through the Android Keystore; the encryption key is non-exportable through the app's normal interfaces.
- Existing 0.2.0 plaintext notes are migrated on first launch: encrypted data is committed before the legacy plaintext entry is removed.
- If encrypted data cannot be opened or migration fails, the vault enters a locked state. The app does not overwrite the unreadable data with an empty notebook.
- No Android INTERNET permission, network SDK, analytics, cloud sync, or automatic data transfer.
- Android app backup is disabled in the manifest.

## Important boundaries

- Notes remain in this app's private local storage on this device.
- Clearing app data, uninstalling the app, device reset, or loss of the Android Keystore key may make notes unrecoverable. Do not treat this prototype as the only copy of important information.
- This is at-rest encryption, not a guarantee against a compromised or unlocked device.
- No encrypted export/import or device-to-device migration is included.
- The Python SAADA engine and dual-engine reasoning are not embedded or connected in this APK. The screen explicitly identifies that work as pending.
- The debug APK is signed for development, not a production release. It has not been verified on a physical user device.

## Build

The GitHub Actions workflow uses Java 17, Gradle 8.9, Android SDK 35, and Android Gradle Plugin 8.7.3.

From this directory, with Android SDK 35 and Gradle 8.9 installed:

```sh
gradle assembleDebug
```

Output: `app/build/outputs/apk/debug/app-debug.apk`

No cloud resources or billing configuration are used by this project.
