# Bundle Python dependencies with a PySide6 iOS app

Use this workflow for a physical ARM64 iPhone running iOS 15 or newer. It
requires a project with a `.python-version` and a PEP 621 `pyproject.toml`.
The currently reviewed combination is Python 3.15.2, PySide6 6.12.0 and
the published cp315 device wheels. Qt remains experimental on iOS 15.

## Check an application before compiling

Install uv and Python 3.15.2. Start from the root of this repository:

```sh
python toolchain/stage.py --check --project examples/dependencies \
  --smoke examples/dependencies/smoke.py
python -m unittest discover -s tests
```

Replace the example path with your project. The tool reads the default
dependencies and optional groups you select in `pyproject.toml`:

```toml
[tool.pyside6-ios]
extras = ["gui"]
exclude = ["desktop-only-package"]
```

List PySide6 with an exact version in the main dependencies or the GUI group.
The kit provides PySide6 and Shiboken. Use platform markers for desktop-only
requirements where possible. Exclusions affect direct requirements only.

Each run resolves current compatible versions with uv for `arm64-apple-ios`.
It installs hashed wheels in a new directory. Without a matching wheel, the
tool can build chompjs, selectolax, curl-cffi and cryptography from the resolved
source archives. An unknown source-only dependency stops the build. Add its
recipe in `toolchain/native_build.py` and a test before adopting it.

The optional smoke file runs under isolated host Python with the staged
sources and host extension binaries. Use offline assertions like the ones
in the example. Native compilation and on-device behavior require separate checks.

## Stage for Xcode

On a Mac with full Xcode, Rust via rustup, uv and the selected Python:

```sh
export DEVELOPER_DIR="$(xcode-select -p)"
project="$PWD/examples/dependencies"
python toolchain/kit.py work/kit --project "$project"
python toolchain/stage.py --project "$project" --kit work/kit \
  --output work/app --smoke "$project/smoke.py"
```

Use the pair under `work/kit/wheels/` and
`work/kit/runtime/Python.xcframework` with the [deployment guide](README.md).
Configure the [Xcode copy phase](scripts/bundle-vendor.sh) with absolute
paths to `work/app/vendor` as `VENDOR_DIR` and the same framework as
`PYTHON_XCFRAMEWORK`. The phase converts native modules into embedded
frameworks and leaves import markers in the package tree.

After building, verify the finished artifact:

```sh
python toolchain/verify.py /path/to/Example.ipa --manifest work/app/dependencies.json
```

You can also pass a `.app` directory. The inventory covers file hashes and
framework links. Keep it with `pylock.ios.toml` as a build record. Reusing the
output directory replaces its generated vendor tree and reuses matching
compiled extensions. Use a clean Xcode build when removing packages.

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
Applications should import the reviewed toolchain directory without editing
its internals. Keep app-specific patches and smoke checks in the consumer.
