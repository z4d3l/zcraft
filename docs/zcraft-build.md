# zcraft-build

zcraft-build is a small Python command-line helper for building Zcraft's Android APK. It wraps the existing repository scripts rather than duplicating their build logic.

## Requirements

- Python 3.10+
- Rust toolchain pinned by the repository, with the target for the selected ABI
- Android SDK platform 35, Build-Tools 35.0.0 and NDK 28.2.13676358
- JDK and Gradle 8.14
- Network access for first-time engine preparation and uncached dependencies

Set ANDROID_HOME (or ANDROID_SDK_ROOT) and JAVA_HOME, or pass --sdk and --java-home.

## Commands

Run from the repository root:

```sh
# Check whether the machine is ready for an ARM64 build
python3 tools/zcraft_build.py doctor

# Run the pre-build checks
python3 tools/zcraft_build.py check

# Prepare pinned engine inputs
python3 tools/zcraft_build.py prepare

# Build the public ARM64 APK (runs doctor + checks + prepare when needed)
python3 tools/zcraft_build.py build

# Build a different ABI
python3 tools/zcraft_build.py build --abi x86_64

# Skip checks only when you've already run them
python3 tools/zcraft_build.py build --skip-checks

# Build a CI-style dev package with an increasing version code
python3 tools/zcraft_build.py build --dev-build local.1 --dev-version-code 1001
```

The default build is a public, optimized release-profile APK. It uses the existing tools/android_prepare.py and tools/android_build.py scripts, including their public-resource restrictions and APK signing verification. It does not upload, publish, install or merge anything.

Prepared resources and build outputs stay under .local/, which must remain untracked. A dev package uses the separate dev.horizon.android.dev application ID; its version code must increase for updates signed with the same key.

## Output

The underlying builder prints the exact APK path at the end. Public APKs are written under .local/android/apk/<abi>/.

If a check or build step fails, the helper stops immediately and returns that command's non-zero exit status. It never silently skips a failed step.
