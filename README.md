# RustDesk Huawei wheel test build

This recipe builds an independent ARM64 Android test application named **RustDesk 滚轮测试版**, package `com.carriez.flutter_hbb.wheelfix`.

The runtime patch is upstream RustDesk PR [17231](https://github.com/rustdesk/rustdesk/pull/17231), applied to official RustDesk 1.5.5 source. Native libraries and generated bridge files come from the matching official 1.5.5 build, with pinned SHA-256 checksums. The existing official Android application can remain installed.

The workflow is intended for a **private build repository**. It uses one Ubuntu GitHub-hosted job, has a 30-minute timeout, and requests read-only repository permissions. The build downloads public source and compiler dependencies; no files, identifiers or credentials from the controlled Windows computer are uploaded.

Validation in the job:

- Confirm the stock Android listener fails the wheel regression assertion.
- Run the upstream wheel regression tests and analyze the helper/test Dart files.
- Build the ARM64 APK with a separate application ID and test signing identity.
- Confirm the official Rust core and C++ runtime remain byte-for-byte unchanged.
- Verify APK ZIP integrity, Android signature, application ID and ARM64 ABI.

The test application is a candidate fix. It has not been validated on Huawei DBY-W09 / HarmonyOS 4.2.0. The upstream patch was tested on a different MatePad configuration. A physical mouse-wheel test on the user's tablet remains necessary.

Current validation: source/bridge ZIP integrity, source SHA-256, patch application/reverse-check and Python syntax were checked locally. Flutter tests, APK compilation and APK signature checks have **not** run yet; the workflow performs them when authorized and started.

Regression surface: the only changed existing runtime file is `flutter/lib/common.dart`, where `AccessibilityListener` recognizes mouse-anchored unknown pointer sequences before the existing accessibility touch conversion. The helper is new and no protocol, keyboard, native input-injection or Windows service code changes. A known upstream limitation is that an unknown accessibility gesture starting exactly at the last mouse position can be treated as wheel input. Android Gradle/manifest changes only support independent packaging, test signing and locating the matching public rustls Maven dependency.

Patch source: PR head `d03bbc6f7f998635a13f389d32c41123a13e69c5`; `wheel-fix.patch` SHA-256 `535e9c83b570190911e64345cc7412597f03ea4457df6323ee69b44ea58077a2`.

Build output is uploaded as the `rustdesk-huawei-wheel-test1` Actions artifact for 30 days. It includes the APK, checksums, test evidence, signature/package information and build sources. Running the job consumes the account's GitHub Actions allowance.

Licensing: upstream RustDesk AGPL-3.0; see the included upstream `LICENCE`. Wheel-patch attribution: Raymond-Specter / RustDesk PR 17231.

To run after approval, commit the four recipe files (including `.github/workflows/build-wheel-apk.yml`) to the `main` branch of a new private repository. That push starts the one build job automatically. No GitHub secrets or official RustDesk signing keys are required. The job output is a separately test-signed application, not an official release.
