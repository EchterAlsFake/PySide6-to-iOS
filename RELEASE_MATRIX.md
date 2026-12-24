# Build the full set of Qt bindings for iOS 15

To build an app using prebuilt wheels, [start with the CLI](README.md).
Use this guide if you need to rebuild Qt itself. The scripts build host
tools, three static Qt kits and matching PySide6 and Shiboken wheels.
For a smaller Qt Quick build, see the [minimal guide](SOURCE_BUILD_6.12.md).

The [current inputs](scripts/versions.json) specify Qt and PySide6 6.12.1
and CPython 3.15.3. See the [test results by version](MATRIX_RELEASE_RESULTS.md)
for coverage on simulators and physical phones. Each target uses the upstream
Python XCFramework and macOS Shiboken generator.

| Wheel platform | CPU | Destination | Deployment minimum |
| --- | --- | --- | --- |
| `ios_arm64` | ARM64 | iPhone/iPad | iOS 15.0 |
| `ios_arm64_simulator` | ARM64 | Apple Silicon simulator | iOS 15.0 |
| `ios_x86_64_simulator` | x86_64 | Intel simulator | iOS 15.0 |

The [official Qt baseline](https://doc.qt.io/qt-6/supported-platforms.html)
is iOS 18. Support for iOS 15 is experimental. An Intel host can cross-compile
for the Apple Silicon simulator but can't launch it.

## Build from a fresh work directory

The [device workflow](.github/workflows/device.yml) can rebuild the iPhone
wheels on Apple Silicon. To build all three targets locally, use a Mac with
Xcode 26.3, SDK 26.2, Python 3.13, CMake, Ninja, Git, curl and 7-Zip.
Packaging also uses `zstd`. The download and signature examples use GitHub CLI
and GPG. Allow several tens of GB of free space. The driver deletes each
module's object files after installation to limit disk usage.

Use `--binary-host` on both commands to install the [pinned Qt macOS tools](scripts/host-inputs.json)
and compile GN locally. Leave it off both commands to build the host tools from
source. In both cases the iOS libraries and Python bindings are built from source.
Use a fresh work directory if you switch between the two modes.

```bash
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
export MATRIX_ROOT="$PWD/work-ios15-full"
python3.13 scripts/prepare-release-matrix.py --binary-host --work-root "$MATRIX_ROOT"
python3.13 scripts/build-release-matrix.py \
    --binary-host --work-root "$MATRIX_ROOT" \
    --python-xcframework "$MATRIX_ROOT/python/3.15.3/Python.xcframework" \
    --jobs 4 --binding-jobs 3
```

Run as your normal macOS login user. The preparation step verifies source
archive and generator hashes from [`scripts/versions.json`](scripts/versions.json).
It extracts the Qt source bundle and the separately released Qt PDF source,
clones the matching PySide tag and creates an isolated build environment.
The driver checks the QtBase and PySide revisions before compiling.
It pins both `CMAKE_OSX_SYSROOT` and `QT_APPLE_SDK` for each target. Setting
only the former leaves Qt's combined device/simulator mode enabled and can
make configuration tests use the device SDK when compiling for Intel.

If a stage fails, rerun the command in the same directory. The script
tracks completed stages in `matrix-state.json`. Start each release in a new
directory. `--targets` can select fewer targets for development, and
`--keep-build-trees` retains intermediates at a substantial disk cost.
Adjust `--jobs` to fit the build host. Use `--binding-jobs` to
limit memory use when compiling generated wrappers.

## Module scope

The full build includes all available iOS PySide binding modules, with an
explicit required-module check, plus their Qt libraries, static plugins,
headers, CMake metadata and QML dependencies. It covers Widgets, Qt Quick,
Quick 3D, Qt 3D, Charts, Graphs, Data Visualization, Multimedia, PDF, networking,
Bluetooth/NFC, positioning, sensors, speech, state machines, Remote Objects,
SVG and UiTools. Qt Virtual Keyboard, Quick Timeline, Lottie, Quick 3D Physics,
image format plugins and Core5Compat are also built for QML applications.
The per-target module inventories are the authoritative list of artifacts.
The wheels also include PySide's `QtQmlFeatures` native helper and `QtAsyncio`.

The following modules have platform restrictions.

- Qt SerialPort and SerialBus return early for `UIKIT` in upstream CMake.
- Qt WebEngine's browser modules do not support iOS. Native Qt WebView is
  included. Qt PDF builds separately with the browser disabled.
- This kit disables D-Bus. ActiveX requires Windows.
- Qt Designer requires process support, which upstream disables on iOS.
  Use Qt UiTools to load `.ui` files.
- The build skips Qt MQTT, CoAP, OPC UA and gRPC because they lack Python bindings.

Qt 6.12 no longer includes Qt PDF in the main source archive. This build
uses the Qt WebEngine/PDF **6.140.0** source package provided for Qt 6.12,
with `FEATURE_qtwebengine_build=OFF` and `FEATURE_qtpdf_build=ON`.
That separate version is intentional. See Qt's
[separate-release announcement](https://www.qt.io/blog/qt-webengine-will-release-separate).
The driver builds a matching native GN tool before cross-compiling PDF,
disables bitcode and optional IDE source indexing, and applies a small CMake
fix so disabling documentation does not reference a nonexistent docs target.
The PDF source patch also makes availability warnings errors in GN's Apple
target compiler configuration. GN doesn't inherit Qt's CMake warning flags. This covers the bundled PDFium and ICU code as well as Qt's
PDF wrappers.

Multimedia uses Apple's AVFoundation/CoreAudio backend. It does not link a
prebuilt FFmpeg SDK with a higher deployment minimum. The application's
custom FFmpeg remux extension described in [RUNTIME_BUILD.md](RUNTIME_BUILD.md)
is a separate native dependency.

The Multimedia compatibility patch retains the built-in microphone type on
iOS 15–16 and uses the newer microphone, external-camera and Continuity-camera
types only from iOS 17. Patch hashes and the exact source revision are pinned
in the manifest. A patch conflict stops the build.

## Audit and use the output

Wheels are written to `wheels/<target>/`. Installed Qt kits are under
`qt/6.12.1/{macos,ios_device,ios_simulator_arm64,ios_simulator_x86_64}`.
Build logs and CMake feature reports are retained in `logs/` and `reports/`.

Every wheel pair must pass the ZIP CRC, internal tag, CPU, Mach-O platform
and deployment-minimum audit. The inventory check compares declared bindings
against actual static binding archives and rejects missing required modules.
Availability warnings are errors in the target Qt C/C++/Objective-C builds.
These checks do not execute every Qt feature or establish stock-device signing.

```bash
python3.13 scripts/check-ios-wheels.py "$MATRIX_ROOT/wheels/ios_arm64" \
    --target ios_arm64 --max-ios 15.0
```

Pass the matching wheel pair to `pyside6-ios-deploy` as described in
[the deployment guide](DEPLOYMENT.md#build-the-app--ipa). Keep iOS wheels
out of the host Python environment. Regenerate the project's extracted
wheel cache after replacing wheels. Select required modules and QML plugins
in the generated static registration list.

If your app uses UiTools or Remote Objects, first [prepare the host deployment tools](DEPLOYMENT.md#prepare-python-and-the-deployment-tools).
In the same terminal, run this patch from the repository root before
generating the Xcode project.

```bash
python3.13 scripts/patch-ios-deploy.py --python "$WORK_ROOT/venvs/deploy/bin/python"
```

The source patch installs and packages `libuiplugin.a`. The deployment
patch links that library for UiTools and `libpyside6remoteobjects.a` for
Remote Objects. Static support archives do not get merged into the binding archives
automatically. Regenerate existing Xcode projects after applying the patch.

[`scripts/examples/matrix-smoke`](scripts/examples/matrix-smoke) imports the
52 Qt bindings plus the two PySide helpers. Its `MatrixDependencies.qml`
declares the Quick, Controls and Graphs imports required by mixed Quick/Widgets
and GraphsWidgets dependencies, so the deployment tool collects their static
QML plugin paths even though the test interface itself uses Widgets.

After building the example for a device, package the test IPA for re-signing.

```bash
python3.13 scripts/package-ipa.py \
    --app /path/to/PySideMatrixSmoke.app \
    --output "$MATRIX_ROOT/ipas/PySideMatrixSmoke-ios15.ipa" \
    --bundle-id org.example.PySideMatrixSmoke.Sideload \
    --display-name 'PySide Matrix Test' --share-documents
```

The helper copies the app, supplies Qt's scene delegate when missing, removes
build-only archives and applies empty-entitlement ad-hoc signatures. iLoader
or SideStore must re-sign/provision it before installation. The test should
show “52 binding modules imported” and a working tap counter. With document
sharing enabled, `matrix-smoke.json` and `matrix-smoke.log` are accessible in
Files under the app's folder. The report lists which modules imported.

For the Widgets test on a VM without Metal, select OpenGL at simulator launch
with `SIMCTL_CHILD_QT_WIDGETS_RHI=1` and
`SIMCTL_CHILD_QT_WIDGETS_RHI_BACKEND=opengl`. The older QML-specific
`QSG_RHI_BACKEND` setting alone does not select Widgets' backing-store API.
Keep the physical device on its normal Metal path.

## Assemble release assets

After all three targets pass, commit the scripts and final validation data.
The assembler archives the source from that Git commit.

```bash
python3.13 scripts/assemble-matrix-release.py \
    --work-root "$MATRIX_ROOT" \
    --python-archive "$MATRIX_ROOT/downloads/python-3.15.3-iOS-XCframework.tar.gz" \
    --output "$MATRIX_ROOT/release"
python3.13 scripts/verify-release-assets.py "$MATRIX_ROOT/release" --all
gpg --armor --detach-sign "$MATRIX_ROOT/release/SHA256SUMS"
```

The assembler requires a completed three-target build in one work directory.
It includes six wheels, three static Qt SDKs, the pinned Python runtime, Qt/PDF and
PySide source archives, this guide's scripts/patches, and compressed build
evidence. Source-built macOS host tools are included. When using `--binary-host`,
download the host tools separately with the preparation command above.
A packaged matrix-test IPA is included when present. Each GitHub
asset must be below 2 GiB. `release-manifest.json` records build inventories,
application checks and source hashes. `SHA256SUMS` covers the assets.
The PySide source archive is the pinned upstream tree, with changes supplied
as patches in the guide source archive and applied by the build driver.

Availability checks and minimum-version audits do not prove that every API
works on iOS 15. Keep this matrix marked experimental, and describe simulator
execution, physical execution and stock-device installation separately when
publishing the release.

Qt and bundled dependencies have different LGPL/GPL/commercial and third-party
licenses. Preserve the source references, patches, license files and generated
SBOMs supplied with the release. Linking a particular set of modules determines
the applicable terms for your application.
