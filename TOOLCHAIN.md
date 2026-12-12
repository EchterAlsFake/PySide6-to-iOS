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
source archives. An unknown source-only dependency stops the build. You can add a recipe in your app and test it before sharing it.

The optional smoke file runs under isolated host Python with the staged
sources and host extension binaries. Use offline assertions like the ones
in the example. Native compilation and on-device behavior require separate checks.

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

On a Mac with full Xcode, Rust via rustup, uv and the selected Python:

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
