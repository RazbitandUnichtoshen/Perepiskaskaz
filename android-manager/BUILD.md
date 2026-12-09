# Build status

## Current release

- App version: **1.4.0** (versionCode 5).
- Main commit: 6526ab30420db40e9400fa8b36cbbe872576f352.
- GitHub Actions run: [#48242673642](https://github.com/RazbitandUnichtoshen/Perepiskaskaz/actions/runs/48242673642).
- Result: **success** — Python bundle audit, Android lint, Android unit-test task, debug APK, signed release APK and both artifact uploads completed.
- Python suite: **450 passed, 3 subtests passed**.
- The release APK is signed with the persistent Android key. Its certificate SHA-256 fingerprint matches the documented keystore fingerprint in README.md.
- The APK contains the native ChatActivity, the Chaquopy android_chat.py module, 105 creative Markdown files and 12 executable runtime companions.

Artifacts are published as skaz-manager-debug-apk and skaz-manager-release-apk in the workflow run above. The release artifact is the one intended for normal installation and seamless updates.

## Verification boundary

CI verifies Python syntax/tests, Android lint, Gradle test tasks, compilation, packaging, asset inclusion and release signing. It does **not** install the APK on the owner's physical phone or verify live Telegram/OpenRouter connectivity. Those checks remain pending on the actual device.
