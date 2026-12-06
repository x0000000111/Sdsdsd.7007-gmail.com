# SAADA Android bootstrap

This directory contains the first native Android shell for SAADA.

## Scope

- Arabic-first local home screen.
- No Android INTERNET permission and no network SDK dependencies.
- Android local app data only; backup is disabled in the manifest.
- No cloud deployment, account linking, analytics, or automatic data transfer.
- The internal Python engine and dual-engine orchestration are not yet embedded in this APK. They require a separately tested integration layer.

## Build

The GitHub Actions workflow builds a debug APK using Java 17, Gradle 8.9, Android SDK 35, and Android Gradle Plugin 8.7.3.

The APK is a development artifact, not a production-signed release. Do not distribute it as a production build.

## Local build

From this directory, with Android SDK 35 and Gradle 8.9 installed:

```sh
gradle assembleDebug
```

Output:

`app/build/outputs/apk/debug/app-debug.apk`

No cloud resources or billing settings are configured by this project.
