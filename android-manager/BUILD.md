# Build status

The Android APK is built by `.github/workflows/android-manager.yml` on changes in this directory. The debug APK is published as the `skaz-manager-debug-apk` workflow artifact.

The first build uses the Android source and `androidx.documentfile` dependency. Install only after the workflow completes successfully.
