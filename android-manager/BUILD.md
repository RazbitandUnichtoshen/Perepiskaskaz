# Build status

The Android APK is built by `.github/workflows/android-manager.yml` on changes in this directory. The debug APK is published as `skaz-manager-debug-apk`; when signing secrets are configured, a persistent-signature release APK is also published as `skaz-manager-release-apk`.

Build #47321103085 completed successfully for commit `5ea334d1e9cdda5a81ad78c9c29dff32ef78b241`. Debug and signed release APK artifacts were produced; Kotlin/LiteRT-LM compilation, debug packaging, release packaging and artifact uploads passed. The release artifact contains the optional Qwen3 local-model loader/runtime. Install the signed release artifact to preserve seamless updates. Real-device inference has not yet been tested.
