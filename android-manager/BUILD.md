# Build status

The Android APK is built by `.github/workflows/android-manager.yml` on changes in this directory. The debug APK is published as `skaz-manager-debug-apk`; when signing secrets are configured, a persistent-signature release APK is also published as `skaz-manager-release-apk`.

Build #47318698670 completed all build and upload steps successfully for commit `3757420350b4a57b89cc94b96ba03a062d471e57`. Both debug and signed release APK artifacts were produced. This build includes offline-core startup support; it does not yet include a local neural model. Install the release artifact to preserve seamless updates.
