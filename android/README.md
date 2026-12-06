# SAADA Android

Native Android prototype, Arabic-first, offline-first.

## Included in version 0.6.0 development

- Includes the 0.3.0 encrypted local notebook features listed below.
- Adds a manual dual-expert comparison panel in the Android app, connected to the deterministic SIRO decision gate.
- Rejects duplicate expert identities, bounds manual input lengths, and defaults the risk selector to medium so the first decision requires human review.
- SIRO accepts manually entered expert answers, confidence, evidence counts, OOD estimate, and risk class; it reports accept/review/abstain decisions.
- Independent calibration is deliberately marked unverified in the UI, so this prototype cannot promote a result to final acceptance.
- The panel does not run AI models; all expert outputs and assessment values are user-supplied. The dependency-free SIRO test harness covers the underlying decision gate, including duplicate expert identity.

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
- The Python SAADA engine and local inference models are not embedded in this APK. SIRO is connected only to manually supplied expert outputs, not to autonomous model inference.
- The debug APK is signed for development, not a production release. It has not been verified on a physical user device. The SIRO panel is an engineering prototype, not a validated decision-support or safety-critical system.

## Build

The GitHub Actions workflow uses Java 17, Gradle 8.9, Android SDK 35, and Android Gradle Plugin 8.7.3.

From this directory, with Android SDK 35 and Gradle 8.9 installed:

```sh
gradle assembleDebug
```

Output: `app/build/outputs/apk/debug/app-debug.apk`

No cloud resources or billing configuration are used by this project.
