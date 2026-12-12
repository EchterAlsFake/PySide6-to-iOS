"""Command line entry point for pyside6-ios."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from . import apple, kit, project, stage, verify


def parser():
    cli = argparse.ArgumentParser(
        prog="pyside6-ios",
        description="Build a PySide6 app for iPhone or try it in Simulator.",
        epilog="First time? Run pyside6-ios init Hello, then cd Hello and run pyside6-ios check.",
    )
    try:
        release = version("pyside6-ios-toolchain")
    except PackageNotFoundError:
        release = "source tree"
    cli.add_argument("--version", action="version", version="%(prog)s " + release)
    commands = cli.add_subparsers(dest="command", required=True, metavar="command")
    init = commands.add_parser("init", help="create a sample app or fill in missing project files")
    init.add_argument("folder", type=Path, nargs="?", default=Path.cwd())
    init.add_argument(
        "--github", action="store_true", help="add a manual GitHub Actions build for this repository"
    )
    init.add_argument("--bundle-id", help="identifier for a new project, e.g. com.example.Hello")
    commands.add_parser("doctor", help="check this computer's Python, uv and Xcode setup")
    for cmd, help_text in [
        ("check", "resolve dependencies and check compatibility without Xcode"),
        ("build", "compile and verify an .app with Xcode"),
        ("run", "build and launch in an Apple Silicon iPhone simulator"),
        ("package", "build, verify and package a device IPA for re-signing"),
    ]:
        sub = commands.add_parser(cmd, help=help_text, description=help_text.capitalize())
        sub.add_argument(
            "--project", type=Path, default=Path.cwd(), help="app directory (defaults to the current folder)"
        )
        sub.add_argument(
            "--smoke",
            type=Path,
            help="run a trusted Python test file with the staged packages on this computer",
        )
        if cmd in ("check", "build"):
            sub.add_argument("--simulator", action="store_true", help="target the ARM64 iOS simulator")
        if cmd == "run":
            sub.add_argument("--device", help="simulator name or UDID")
            sub.add_argument(
                "--expect-file", help="require a file written by the app in its Documents folder"
            )
    check = commands.add_parser("verify", help="compare a built .app or .ipa with its dependency manifest")
    check.add_argument("app", type=Path)
    check.add_argument("--manifest", type=Path, help="defaults to dependencies.json beside the app or IPA")
    return cli


def doctor():
    print(f"Python {sys.version.split()[0]} (kit needs {project.PYTHON})", flush=True)
    subprocess.run(["uv", "--version"], check=True)
    if sys.version.split()[0] != project.PYTHON:
        raise ValueError(f"Reinstall this tool with --python {project.PYTHON}.")
    if sys.platform != "darwin":
        print("Ready for init, check and verify. Use a Mac or GitHub Actions for builds.")
        return
    apple.require_mac()
    subprocess.run(["xcodebuild", "-version"], check=True)
    print("Ready to build for iPhone.")
    if not shutil.which("rustup"):
        print("Install Rust via rustup if you use cryptography.")


def show_report(report):
    if not report.is_file():
        return
    for package in json.loads(report.read_text())["packages"]:
        print(f"  {package['name']} {package['version']}  ·  {package['method']}")
    print(f"Compatibility report saved to {report}", flush=True)


def execute(args):
    if args.command == "init":
        project.initialize(args.folder.resolve(), args.bundle_id, args.github)
        return
    if args.command == "doctor":
        doctor()
        return
    if args.command == "verify":
        verify.check_app(args.app, args.manifest or args.app.parent / "dependencies.json")
        return
    app = project.Project(args.project.resolve())
    simulator = args.command == "run" or getattr(args, "simulator", False)
    target = "ios_arm64_simulator" if simulator else "ios_arm64"
    output = app.root / "dist"
    if simulator:
        output /= "simulator"
    checking = args.command == "check"
    if not checking:
        apple.require_mac()
    state = app.root / ".pyside6-ios"
    if state.resolve() != state or output.resolve() != output:
        raise ValueError("Keep .pyside6-ios and dist inside the project, without symbolic links.")
    state.mkdir(exist_ok=True)
    report = state / ("simulator.json" if simulator else "device.json")
    smoke = args.smoke.read_text() if args.smoke else ""
    print(f"{app.title}  ·  Python {app.python}  ·  PySide6 {app.qt}  ·  {target}", flush=True)
    with tempfile.TemporaryDirectory(prefix="pyside6-ios-") as tmp:
        work = Path(tmp)
        payload = work / "payload"
        modules = app.copy_app(payload)
        platform = stage.SIMULATOR if simulator else stage.TARGET
        print("Checking the latest compatible dependencies…", flush=True)
        report.unlink(missing_ok=True)
        try:
            packages = stage.resolve(app.root, work, platform)
            selection = stage.split(packages, target=platform, recipes=app.recipes, report=report)
        finally:
            show_report(report)
        env = None
        if not checking:
            if "cryptography" in selection[1] and not shutil.which("rustup"):
                raise ValueError("Install Rust via rustup to build cryptography for iPhone.")
            print("Preparing the verified Python and Qt downloads…", flush=True)
            env = kit.prepare(work / "kit", app.root, target=target, qt=app.qt)
        versions = stage.install(
            work,
            packages,
            selection,
            target=platform,
            recipes=app.recipes,
            smoke_code=smoke,
            kit=work / "kit" if env else None,
            cache=state / "native-cache",
        )
        if checking:
            if smoke:
                print("Host smoke test passed.")
            count = len(versions)
            status = (
                f"Checked {count} extra package{'s' if count != 1 else ''}."
                if count
                else "Ready. Qt is included and your app needs no extra packages."
            )
            print(f"{status} Run pyside6-ios {'run' if simulator else 'package'} on a Mac.")
            return
        manifest = work / "dependencies.json"
        inventory = stage.manifest(work / "vendor", versions)
        inventory.update(target=target, qt=app.qt, bundle=app.bundle)
        manifest.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n")
        built = apple.build(app, work, payload, modules, env, target, manifest)
        output.mkdir(exist_ok=True, parents=True)
        if args.command == "package":
            result = apple.package(env, built, manifest, output)
        else:
            result = output / built.name
            if result.exists():
                if not (output / "dependencies.json").exists() or result.is_symlink():
                    raise ValueError(f"Move the existing {result} before building.")
                shutil.rmtree(result)
            subprocess.run(["ditto", built, result], check=True)
        for file in (manifest, work / "pylock.ios.toml"):
            shutil.copyfile(file, output / file.name)
        print(f"Built {result}", flush=True)
        if args.command == "package":
            print("Re-sign the IPA with your sideloader before installing it on an iPhone.")
        if args.command == "run":
            marker = stage.relative(args.expect_file) if args.expect_file else None
            apple.run_simulator(result, app.bundle, args.device, output / "screen.png", marker)


def main():
    args = parser().parse_args()
    try:
        execute(args)
    except subprocess.CalledProcessError as error:
        print(
            f"Error running {Path(error.cmd[0]).name} (exit {error.returncode}). See the output above.",
            file=sys.stderr,
        )
        return 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        SyntaxError,
        zipfile.BadZipFile,
        subprocess.TimeoutExpired,
    ) as error:
        print(f"Error in {args.command} — {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
