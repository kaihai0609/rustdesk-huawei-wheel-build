#!/usr/bin/env python3
"""Prepare a reproducible Android-only test build from public upstream inputs."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tomllib
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
SOURCE = WORK / "rustdesk-1.5.5"
DIST = ROOT / "dist"
INPUTS = {
    "source.zip": (
        "https://codeload.github.com/rustdesk/rustdesk/zip/refs/tags/1.5.5",
        "3ce62846fe090cb50dc879cd5e89e4429a873a3b18a7d706df718d8c038aa04e",
    ),
    "bridge.zip": (
        "https://raw.githubusercontent.com/kaihai0609/rustdesk-huawei-wheel-build/a1de5b8b10bddc745038a79322a2f4e544add7f5/vendor/bridge-artifact-1.5.5.zip",
        "be25c696fb7427b1d8f3f80de2301d10406d2a401d6cc159198f65687a4afa16",
    ),
    "official.apk": (
        "https://github.com/rustdesk/rustdesk/releases/download/1.5.5/rustdesk-1.5.5-aarch64-signed.apk",
        "44070174170b24618cb8539355173fa2e5bb158835a408a751ac52c58baea67f",
    ),
}


def sha256(file):
    digest = hashlib.sha256()
    with file.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, output, expected):
    request = urllib.request.Request(url, headers={"User-Agent": "RustDesk-Wheel-Test-Build"})
    with urllib.request.urlopen(request, timeout=120) as response, output.open("wb") as target:
        shutil.copyfileobj(response, target)
    actual = sha256(output)
    if actual != expected:
        raise RuntimeError(f"Checksum mismatch: {output.name}")
    print(f"Verified {output.name}: {actual}", flush=True)


def extract_zip(archive_path, destination):
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            (destination / entry.filename).resolve().relative_to(destination)
        archive.extractall(destination)


def replace_once(file, old, new):
    text = file.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"Unexpected upstream text in {file.name}")
    file.write_text(text.replace(old, new, 1), encoding="utf-8")


def prepare():
    WORK.mkdir(exist_ok=True)
    for name, (url, checksum) in INPUTS.items():
        download(url, WORK / name, checksum)
    extract_zip(WORK / "source.zip", WORK)
    extract_zip(WORK / "bridge.zip", SOURCE)
    common = SOURCE / "flutter/lib/common.dart"
    shutil.copyfile(common, WORK / "common.baseline.dart")
    # Isolate git apply from the outer recipe repository's subdirectory prefix.
    subprocess.run(["git", "init", "--quiet"], cwd=SOURCE, check=True)
    subprocess.run(["git", "apply", "--check", str(ROOT / "wheel-fix.patch")], cwd=SOURCE, check=True)
    subprocess.run(["git", "apply", str(ROOT / "wheel-fix.patch")], cwd=SOURCE, check=True)
    subprocess.run(["git", "apply", "--reverse", "--check", str(ROOT / "wheel-fix.patch")], cwd=SOURCE, check=True)
    for relative in ("flutter/lib/models/android_mouse_wheel.dart", "flutter/test/android_mouse_wheel_test.dart"):
        if not (SOURCE / relative).is_file():
            raise RuntimeError("Wheel patch did not create " + relative)
    if common.read_bytes() == (WORK / "common.baseline.dart").read_bytes():
        raise RuntimeError("Wheel patch did not modify the runtime listener")

    with zipfile.ZipFile(WORK / "official.apk") as apk:
        for library in ("librustdesk.so", "libc++_shared.so"):
            entry = "lib/arm64-v8a/" + library
            output = SOURCE / "flutter/android/app/src/main/jniLibs/arm64-v8a" / library
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(apk.read(entry))

    lock = tomllib.loads((SOURCE / "Cargo.lock").read_text(encoding="utf-8"))
    verifier = next(package for package in lock["package"] if package["name"] == "rustls-platform-verifier-android")
    version = verifier["version"]
    crate_name = "rustls-platform-verifier-android-" + version
    crate = WORK / (crate_name + ".crate")
    download("https://static.crates.io/crates/rustls-platform-verifier-android/" + crate_name + ".crate", crate, verifier["checksum"])
    with tarfile.open(crate) as archive:
        archive.extractall(WORK / "verifier", filter="data")
    maven = (WORK / "verifier" / crate_name / "maven").resolve()
    if not maven.is_dir():
        raise RuntimeError("Matching rustls Maven package is missing")
    github_env = os.environ.get("GITHUB_ENV")
    if not github_env:
        raise RuntimeError("Run preparation inside the supplied GitHub workflow")
    with open(github_env, "a", encoding="utf-8") as env:
        env.write("RUSTDESK_RUSTLS_MAVEN=" + str(maven) + "\n")

    gradle = SOURCE / "flutter/android/app/build.gradle"
    replace_once(gradle, "String findRustlsPlatformVerifierMavenDir() {", "String findRustlsPlatformVerifierMavenDir() {\n    def suppliedMaven = System.getenv('RUSTDESK_RUSTLS_MAVEN')\n    if (suppliedMaven) return suppliedMaven")
    replace_once(gradle, 'applicationId "com.carriez.flutter_hbb"', 'applicationId "com.carriez.flutter_hbb.wheelfix"')
    replace_once(gradle, "signingConfig signingConfigs.release", "signingConfig signingConfigs.debug")
    with gradle.open("a", encoding="utf-8") as file:
        file.write("\nandroid { packaging { jniLibs { keepDebugSymbols += ['**/librustdesk.so', '**/libc++_shared.so'] } } }\n")
    replace_once(SOURCE / "flutter/android/app/src/main/AndroidManifest.xml", 'android:label="RustDesk"', 'android:label="RustDesk 滚轮测试版"')
    properties = SOURCE / "flutter/android/gradle.properties"
    replace_once(properties, "org.gradle.jvmargs=-Xmx1024M", "org.gradle.jvmargs=-Xmx2g")
    (WORK / "input-manifest.json").write_text(json.dumps({name: {"url": url, "sha256": checksum} for name, (url, checksum) in INPUTS.items()}, indent=2), encoding="utf-8")


def finalize():
    apk_path = SOURCE / "flutter/build/app/outputs/flutter-apk/app-arm64-v8a-release.apk"
    if not apk_path.is_file():
        raise RuntimeError("No APK was built")
    with zipfile.ZipFile(WORK / "official.apk") as original, zipfile.ZipFile(apk_path) as built:
        corrupt = built.testzip()
        if corrupt:
            raise RuntimeError("Corrupt APK entry: " + corrupt)
        for library in ("librustdesk.so", "libc++_shared.so"):
            entry = "lib/arm64-v8a/" + library
            if hashlib.sha256(original.read(entry)).digest() != hashlib.sha256(built.read(entry)).digest():
                raise RuntimeError("The official native library changed: " + library)
    DIST.mkdir(exist_ok=True)
    output = DIST / "rustdesk-huawei-wheel-test1-arm64.apk"
    shutil.copyfile(apk_path, output)
    shutil.copyfile(WORK / "input-manifest.json", DIST / "input-manifest.json")
    shutil.copyfile(WORK / "baseline-test.log", DIST / "baseline-test.log")
    excluded = (".git/", "flutter/build/", "flutter/.dart_tool/", "flutter/android/.gradle/", "flutter/android/app/src/main/jniLibs/")
    with zipfile.ZipFile(DIST / "rustdesk-wheel-test1-build-sources.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(SOURCE.rglob("*")):
            if not file.is_file():
                continue
            relative = file.relative_to(SOURCE).as_posix()
            if any(relative.startswith(prefix) for prefix in excluded) or relative in ("flutter/android/local.properties", "flutter/.flutter-plugins-dependencies"):
                continue
            archive.write(file, "rustdesk-1.5.5/" + relative)
        for relative in ("prepare_build.py", "wheel-fix.patch", ".github/workflows/build-wheel-apk.yml", "README.md"):
            archive.write(ROOT / relative, "build-recipe/" + relative)
    checksums = {file.name: sha256(file) for file in sorted(DIST.iterdir()) if file.is_file()}
    (DIST / "sha256.json").write_text(json.dumps(checksums, indent=2), encoding="utf-8")
    (DIST / "TEST_STATUS.txt").write_text("ARM64 test package: com.carriez.flutter_hbb.wheelfix\nExisting installed RustDesk can remain available.\nBuild tests and native-core integrity checks ran in the workflow.\nDBY-W09 physical-wheel behavior still requires a real-device test.\nUpstream wheel fix: https://github.com/rustdesk/rustdesk/pull/17231\n", encoding="utf-8")
    print(json.dumps(checksums, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("prepare", "finalize"):
        raise SystemExit("Usage: prepare_build.py prepare|finalize")
    {"prepare": prepare, "finalize": finalize}[sys.argv[1]]()
