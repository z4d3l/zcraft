#!/usr/bin/env python3
"""Friendly, preflighted entry point for Zcraft Android builds."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK_DEFAULT = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
NDK_VERSION = "28.2.13676358"
BUILD_TOOLS = "35.0.0"
GRADLE_VERSION = "8.14"
TARGETS = {
    "arm64-v8a": "aarch64-linux-android",
    "armeabi-v7a": "armv7-linux-androideabi",
    "x86": "i686-linux-android",
    "x86_64": "x86_64-linux-android",
}


def run(label, command):
    print(f"\n==> {label}", flush=True)
    subprocess.run([str(part) for part in command], cwd=ROOT, check=True)


def sdk_path(args):
    if args.sdk:
        return args.sdk.expanduser().resolve()
    if SDK_DEFAULT:
        return Path(SDK_DEFAULT).expanduser().resolve()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk"
    return Path.home() / "Android/Sdk"


def java_path(args):
    value = args.java_home or os.environ.get("JAVA_HOME")
    if value:
        return Path(value).expanduser().resolve()
    if os.name == "nt":
        candidate = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Android/Android Studio/jbr"
        if candidate.is_dir():
            return candidate
    return None


def gradle_path():
    root = Path.home() / ".gradle/wrapper/dists/gradle-8.14-all"
    if root.exists():
        found = list(root.glob("*/gradle-8.14/bin/gradle" + (".bat" if os.name == "nt" else "")))
        if found:
            return found[0]
    found = shutil.which("gradle")
    return Path(found) if found else None


def doctor(args):
    sdk = sdk_path(args)
    java = java_path(args)
    checks = []

    def check(label, ok, detail):
        checks.append((label, bool(ok), detail))

    check("python", sys.version_info >= (3, 10), sys.version.split()[0] + " (need 3.10+)")
    for command in ("cargo", "rustup", "git"):
        found = shutil.which(command)
        check(command, found is not None, found or "not found in PATH")
    check("android sdk", sdk.is_dir(), str(sdk))
    for label, path, hint in (
        ("android platform 35", sdk / "platforms/android-35", "platforms;android-35"),
        ("build-tools 35.0.0", sdk / "build-tools" / BUILD_TOOLS, "build-tools;" + BUILD_TOOLS),
        ("ndk " + NDK_VERSION, sdk / "ndk" / NDK_VERSION, "ndk;" + NDK_VERSION),
    ):
        check(label, path.is_dir(), "installed" if path.is_dir() else "install " + hint)
    java_bin = "java.exe" if os.name == "nt" else "java"
    check("java", java is not None and (java / "bin" / java_bin).is_file(),
          str(java) if java else "set JAVA_HOME or pass --java-home")
    gradle = gradle_path()
    check("gradle " + GRADLE_VERSION, gradle is not None,
          str(gradle) if gradle else "install Gradle 8.14 or use the cached wrapper distribution")

    rustup = shutil.which("rustup")
    if rustup:
        try:
            installed = subprocess.check_output([rustup, "target", "list", "--installed"], text=True).splitlines()
        except subprocess.CalledProcessError:
            installed = []
        target = TARGETS[args.abi]
        check("rust target " + target, target in installed,
              "installed" if target in installed else f"run: rustup target add {target}")
    else:
        check("rust target " + TARGETS[args.abi], False, "rustup unavailable")

    for label, ok, detail in checks:
        print(f"[{'ok' if ok else 'missing'}] {label}: {detail}")
    failed = [item for item in checks if not item[1]]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed.")
    return 1 if failed else 0


def check():
    run("rust formatting", ["cargo", "fmt", "--all", "--", "--check"])
    run("public source boundary", [sys.executable, "tools/check_public_tree.py"])
    run("android release audit tests", [
        sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_android_release_audit.py",
    ])


def prepare(args):
    command = [sys.executable, "tools/android_prepare.py"]
    if args.java_home:
        command += ["--java-home", str(args.java_home)]
    run("prepare pinned Android engine inputs", command)


def build(args):
    if doctor(args):
        raise SystemExit("preflight failed; fix the missing items above and retry")
    if not args.skip_checks:
        check()
    resources = ROOT / ".local/horizon-client"
    if not args.skip_prepare and not any(resources.glob("*/horizon-resources.json")):
        prepare(args)
    command = [
        sys.executable, "tools/android_build.py",
        "--abi", args.abi, "--profile", "release", "--public",
        "--sdk", str(sdk_path(args)),
    ]
    java = java_path(args)
    if java:
        command += ["--java-home", str(java)]
    if args.dev_build:
        command += ["--dev-build", args.dev_build, "--dev-version-code", str(args.dev_version_code)]
    run("build public Android APK", command)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk", type=Path, help="Android SDK directory (defaults to ANDROID_HOME)")
    p.add_argument("--java-home", type=Path, help="JDK home (defaults to JAVA_HOME)")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="check the local Android build environment")
    d.add_argument("--abi", choices=TARGETS, default="arm64-v8a")
    sub.add_parser("check", help="run formatting, public-tree and release-audit checks")
    sub.add_parser("prepare", help="download and prepare pinned engine inputs")

    b = sub.add_parser("build", help="preflight, check, prepare if needed, and build an APK")
    b.add_argument("--abi", choices=TARGETS, default="arm64-v8a")
    b.add_argument("--skip-checks", action="store_true", help="skip checks you've already run")
    b.add_argument("--skip-prepare", action="store_true", help="fail if prepared resources are missing")
    b.add_argument("--dev-build", help="optional CI-style dev label for the separate .dev package")
    b.add_argument("--dev-version-code", type=int, help="required with --dev-build")
    return p


def main():
    args = parser().parse_args()
    if args.command == "doctor":
        return doctor(args)
    if args.command == "check":
        check()
        return 0
    if args.command == "prepare":
        prepare(args)
        return 0
    if args.command == "build":
        if bool(args.dev_build) != (args.dev_version_code is not None):
            raise SystemExit("--dev-build and --dev-version-code must be supplied together")
        if args.dev_version_code is not None and not 1 <= args.dev_version_code <= 2100000000:
            raise SystemExit("--dev-version-code must be in 1..2100000000")
        build(args)
        return 0
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode or 1)
