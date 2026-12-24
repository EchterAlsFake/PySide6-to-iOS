# Python dependencies for iOS

Start with the [CLI setup](README.md#get-started). You can check packages from Linux,
Windows or macOS. This project uses Python 3.15.3 and PySide6 6.12.1 for both the
iPhone and the ARM64 simulator. Each target needs its own native binaries.

## Check your dependencies

Run the command that matches where you want to run the app.

| Target | Local dependency check | GitHub build |
| --- | --- | --- |
| iPhone | `pyside6-ios check` | `pyside6-ios github` |
| Simulator | `pyside6-ios check --simulator` | `pyside6-ios github --simulator` |

If you already have a `pyproject.toml`, edit `[project]` dependencies there. Otherwise,
`pyside6-ios init` can import simple package names, version constraints and platform
markers from `requirements.txt`. It reads that file once. For nested requirements
files, editable installs or direct URLs, list the packages you need on iOS in
`pyproject.toml` using versions from a package index.

To include an optional dependency group or leave out a desktop package, add
these settings to your existing `[tool.pyside6-ios]` section.

```toml
[tool.pyside6-ios]
extras = ["gui"]
exclude = ["desktop-only-package"]
```

List PySide6 in the main dependencies or the GUI group. If the main dependencies
omit PySide6 and the `gui` group supplies it, the tool selects that entire group.
The kit provides PySide6, its Essentials and Addons distributions, and Shiboken.
Their version constraints must allow 6.12.1. Use platform markers for desktop-only
requirements where possible. Exclusions affect direct requirements only.

Each check asks uv for the latest versions your constraints allow. The CLI
verifies wheel hashes and installs packages in a temporary directory.
For a device build, it can also compile chompjs, selectolax, curl-cffi and
cryptography from source. For cryptography, a local Mac needs Rust via rustup.
Other packages without a compatible wheel need a [project recipe](#add-a-project-recipe).

The CLI finds Qt modules in your Python imports and QML files. If you load modules
dynamically, set the complete list under `[tool.pyside6-ios]`, for example
`modules = ["Core", "Gui", "Widgets"]`. This replaces automatic detection.

## Choose the files to bundle

By default, the app starts in `main.py`. The build includes top-level Python and
QML files plus `src/`, `qml/` and `assets/`. If your app starts in `src/start.py`
and loads pictures from `images/`, adapt this example in `pyproject.toml`.

```toml
[project]
name = "PhotoNotes"
version = "1.0.0"
dependencies = ["PySide6==6.12.1", "Pillow", "requests"]

[tool.pyside6-ios]
bundle-id = "com.example.photonotes"
entry = "src/start.py"
include = ["src", "images"]
```

Choose your own bundle ID. It identifies the app on the phone.
Setting `include` replaces the default file list. The entry file is always included.
Check the contents of any folders you ship for secrets and personal files.

## Test your imports

Run `pyside6-ios check --smoke smoke.py` with a trusted Python file containing
offline assertions. It runs on your computer with the selected Python packages
and local builds of native extensions. A passing test still leaves the iOS
binaries to check in Simulator or on a phone.

The CLI checks direct imports in the entry file against the staged files.
Dynamic imports, optional code paths and access to platform services still
need runtime testing. For Python 3.15.3 and PySide6 6.12.1 the generated
launcher uses [Python's import filter](https://docs.python.org/3.15/library/sys.html#sys.set_lazy_imports_filter)
to load lazy `from` imports eagerly. This avoids unresolved Python proxies
after PySide6 installs its import hook. Plain lazy imports remain available.

## Local commands

Run these commands in your app folder. You need a Mac with Xcode to build or
run the app locally. Use an Apple Silicon Mac for the simulator.

| Command | What it does |
| --- | --- |
| `pyside6-ios doctor` | Check your local tools. Works on Linux and Windows too. |
| `pyside6-ios run` | Build and open the app in Simulator. Use `--device` with a simulator name or ID to choose one. |
| `pyside6-ios build --simulator` | Build a simulator `.app` without launching it. |
| `pyside6-ios build` | Build a device `.app`. |
| `pyside6-ios package` | Save a device IPA under `dist/` for [signing and installation](README.md#install-on-an-iphone). |
| `pyside6-ios verify dist/Hello.ipa` | Check the counter against the `dependencies.json` next to it. Works on Linux and Windows too. |

Local builds write their logs and dependency reports to `.pyside6-ios/`. Save
the matching `dependencies.json` and `pylock.ios.toml` alongside your IPA.
A later build can select newer versions.

## Use an existing GitHub workflow

Run `pyside6-ios init --github` from the app folder. Inside a Git repository,
the CLI creates `.github/workflows/iphone.yml` at the repository root and fills
in the app's relative path. It keeps existing workflows. To upgrade one,
move the old file outside the workflows folder, regenerate it and merge your changes.
The `github` command expects `iphone.yml` and a GitHub remote named `origin`.

If you close the terminal while the build runs, open **Actions → iPhone** on
GitHub and select the run for your commit. Download **ios-app** for the IPA
or **simulator-check** for the screenshot. Running `pyside6-ios github` again
starts another build.

To integrate a build into your own workflow, add a job like this one. Set
`project` to the app directory relative to the repository root. Omit
`simulator` for a device IPA.

```yaml
name: iPhone
on: workflow_dispatch
permissions:
  contents: read
jobs:
  preview:
    uses: EchterAlsFake/PySide6-to-iOS/.github/workflows/ios.yml@master
    with:
      project: apps/phone
      simulator: true
```

The preview runs your code on a hosted Mac. Treat app logs and screenshots
as visible to anyone who can download the workflow artifacts. Keep credentials
and sensitive data out of the app and logs.

## Add a project recipe

Start with `pyside6-ios check`. If the report says “native wheel”, the package
already ships a binary for your target. You can skip the recipe.

For a package with a Python wrapper and a C extension, add the dependency as
usual. Here's the entire recipe for the [MessagePack example](examples/dependencies/pyproject.toml).

```toml
[tool.pyside6-ios.recipes.msgpack]
c-sources = ["msgpack/_cmsgpack.c"]
binary = "msgpack/_cmsgpack.cpython-315-iphoneos.so"
```

The paths in `c-sources` start at the root of the source archive. The CLI
passes those files to the iPhone SDK's Clang with CPython's headers. The
`binary` path is relative to the installed package tree. It tells Python
where to import the extension. Use `module` if the Python import name differs
from the distribution name. Set `source = "src"` if the module lives there.

For a different compiler or linker, replace `c-sources` with
`script = "recipes/build.py"`. The CLI calls the script with the unpacked
source directory and the required output file as its two arguments. The
environment supplies `IOS_PYTHON_XCFRAMEWORK` and `DEVELOPER_DIR`. The script
must write one ARM64 device extension at that path. Only run builds from
projects you trust. Recipe scripts run with your account's permissions.

Run `pyside6-ios check --smoke smoke.py` to test the Python wrapper on the
host. Use `pyside6-ios package` on macOS to compile the extension, verify its
platform and check the final import link. Exercise it on an iPhone too. The
[example test](examples/dependencies/smoke.py) checks for the native MessagePack
implementation explicitly. It also checks Pillow, xxHash and cryptography.
A compatible wheel takes priority if one becomes available in a later release.

Project recipes currently support a single extension and a Python package
directory in a source tarball with PKG-INFO. They target iPhones only. Keep
native library builds and multi-extension packages in dedicated recipes.

## Stage for Xcode

For a manual Xcode build, run these commands from the repository root on a Mac with Xcode, Rust via rustup, uv and Python 3.15.3.

```sh
export DEVELOPER_DIR="$(xcode-select -p)"
project="$PWD/examples/dependencies"
python toolchain/kit.py work/kit --project "$project"
python toolchain/stage.py --project "$project" --kit work/kit \
  --output work/app --smoke "$project/smoke.py"
```

Use the pair under `work/kit/wheels/` and
`work/kit/runtime/Python.xcframework` with the [deployment guide](DEPLOYMENT.md).
Configure the [Xcode copy phase](scripts/bundle-vendor.sh) with absolute
paths to `work/app/vendor` as `VENDOR_DIR` and the same framework as
`PYTHON_XCFRAMEWORK`. The phase converts native modules into embedded
frameworks and leaves import markers in the package tree.

After building, check the IPA against the dependency list.

```sh
python toolchain/verify.py /path/to/Example.ipa --manifest work/app/dependencies.json
```

You can also pass a `.app` directory. The inventory covers file hashes and
framework links. Keep `dependencies.json` and `pylock.ios.toml` with the IPA.
When you reuse an output directory, the tool replaces the generated packages
and keeps matching compiled extensions. Clean the Xcode build after removing
a package.

## Repository layout and tests

| Path | What you'll find |
| --- | --- |
| [`toolchain/`](toolchain/) | The CLI, project settings, dependency checks, Xcode builds and GitHub integration. The wheel installs this package as `pyside6_ios`. |
| [`examples/dependencies/`](examples/dependencies/) | A complete app with native dependencies and an offline test. |
| [`scripts/examples/hello/`](scripts/examples/hello/) | The counter that `pyside6-ios init` copies into a new project. |
| [`scripts/examples/matrix-smoke/`](scripts/examples/matrix-smoke/) | The test app for the full set of Qt bindings. |
| [`scripts/`](scripts/) | Tools for building Qt, preparing Python and checking release files. |
| [`.github/workflows/`](.github/workflows/) | The reusable app build and the separate dependency tests. |
| [`assets/readme/`](assets/readme/) | The simulator screenshot, editable banner and rendered PNG. |
| [`tests/`](tests/) | CLI tests and the simulator startup check. |

The [manual deployment guide](DEPLOYMENT.md) covers Xcode.
[Building Qt](RELEASE_MATRIX.md) and [embedding Python](RUNTIME_BUILD.md)
are for contributors working on the build tools. The
[October 2026 notes](CURRENT_BUILD_NOTES.md) document the original experiments.

Run the unit tests from the repository root. They don't need Xcode.

```sh
uv run --no-project --python 3.15.3 --with packaging python -m unittest discover -s tests
```

To test the checked-out CLI with the [native dependency example](examples/dependencies/),
run the following command. It downloads packages and runs the example's offline checks.

```sh
uv run --no-project --python 3.15.3 --with packaging python -m toolchain.cli check examples/dependencies --smoke examples/dependencies/smoke.py
```

### Test the example on an iPhone

You can try the example without setting up a repository or building Qt.

1. Sign in to GitHub and open a successful [iOS build](https://github.com/EchterAlsFake/PySide6-to-iOS/actions/workflows/ios.yml)
   from this repository's `master` branch. Choose a recent run because artifacts expire.
2. Download **ios-app** and unzip it. From the extracted folder, run
   `pyside6-ios verify dist/NativeCheck.ipa` to check the packaged dependencies.
3. [Sign and install](README.md#install-on-an-iphone) `dist/NativeCheck.ipa`.
   Open **NativeCheck** and look for **All native checks passed**.
4. Tap **Tap me** twice. The button should read **Tapped 2 times**.

If anything fails, report the build number, iOS version, and whether the
failure happened during installation, launch or the [offline checks](examples/dependencies/smoke.py).

## Maintaining the kit

The [device workflow](.github/workflows/device.yml) exercises the example
on Linux and macOS, including a weekly build against current packages. It
reports available CPython patch releases and PySide6 updates. To rebuild
the device bindings, dispatch it with `rebuild_qt` enabled. This separate,
resource-intensive job builds from the reviewed inputs in `scripts/versions.json`.
It uploads experimental wheels, reports and logs without publishing a release.
The complete [release matrix](RELEASE_MATRIX.md) also covers simulators.

For a new Qt version, review source revisions, generator checksums and
iOS 15 patches together. For a new Python ABI, update the extension suffixes,
headers and wheel audits. After testing the app on a real phone, register
the verified release manifest and runtime hashes in `toolchain/kit.py`.
Keep app-specific recipes and smoke tests in the app's own repository.
