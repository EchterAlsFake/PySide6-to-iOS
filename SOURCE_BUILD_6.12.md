# Build a minimal Qt Quick kit for iOS

For most apps, [use the prebuilt wheels with the CLI](README.md#get-started).
To build all supported modules for devices and simulators, follow the
[full build guide](RELEASE_MATRIX.md).

This page covers the smaller Qt Quick build from the [iPhone 7 experiment](CURRENT_BUILD_NOTES.md).
The original build used Python 3.15.0rc2 on an Intel Mac. The scripts now
prepare Python 3.15.2. Keep the upstream iOS 18 build and the experimental
iOS 15 build in separate directories.

## Original test environment

| Component | Reference | Role |
| --- | --- | --- |
| Qt / PySide / Shiboken | 6.12.0 | Must match |
| Full Xcode | 26.3 | Native tools and signing |
| Device/simulator SDK | 26.2 | SDK is not the deployment minimum |
| Host Python | 3.13.16 | Runs generators/build scripts |
| Embedded Python | 3.15.0rc2 | Official Python.xcframework, CPython ABI 315 |
| Device | iPhone 7, ARM64 | iOS 15.8.8 with palera1n rootless |
| Deployment minimum | 18.0, or 15.0 with patches | Recorded in every native build |

The maintained scripts pin the source revisions and archive hashes in
[`scripts/versions.json`](scripts/versions.json). The original build used these commits.

| Module | Commit |
| --- | --- |
| qtbase | `025bdad181de241e81bf853c8a2d7bf3d19261a9` |
| qtshadertools | `bccd516b990a6396900051470ac86cc27a7042ea` |
| qtsvg | `883a58532078d003cefef0a549bfe9f885ce41f5` |
| qtdeclarative | `4332fbbb4c340463dc8cee36dda0c85d932122d8` |
| qt5compat | `9c2a1b4c8298c750f8632e2fd19f7a1a539c5f09` |
| pyside-setup | `f50facb83fc3dc5f3240c854668c7a6dd93871b2` |

## Fetch and verify Qt 6.12.0

The helpers shallow-clone upstream `v6.12.0` module repositories and verify
the checked-out commit against the manifest. If an existing checkout uses a different revision,
the script stops and leaves your changes intact. No personal machine paths or
root access are required.

```bash
export GUIDE_ROOT="$PWD"
export WORK_ROOT="$GUIDE_ROOT/work"
export PYTHON_HOST_BIN=python3.13
export JOBS=4
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
xcrun --sdk iphoneos --show-sdk-path
```

The scripts create the directory layout expected by Qt's iOS tools.

```text
work/qt/6.12.0/macos/                 host tools
work/qt/6.12.0/ios_device/            ARM64 device kit
work/qt/6.12.0/ios_simulator_arm64/   Apple Silicon simulator kit
work/qt/6.12.0/ios_simulator_x86_64/  Intel simulator kit
```

When using `tools/cross_compile_ios/main.py`, set `--qt-install-path` to
the parent of these directories, `work/qt/6.12.0`.

## Build the host Qt tools

```bash
bash scripts/build-qt-host.sh
```

The script builds Qt Base, ShaderTools and Declarative in order. These
supply `moc`, `rcc`, `qsb` and the QML generators. Match the host and target
Qt versions. A desktop PySide wheel alone lacks the required tools.

The host build skips Widgets, SQL, tests and examples. Setting
`FEATURE_qml_animation=OFF` keeps the QML tools without building Qt Quick
on the host. The target app can still use Qt Quick and animations.

## Build Qt for the device

Use the upstream iOS 18 baseline for a standard build.

```bash
IOS_DEPLOYMENT_TARGET=18.0 bash scripts/build-qt-ios.sh ios_arm64
```

The script builds static Qt Base and then ShaderTools, Svg, Declarative and
Core5Compat. The latter supplies GraphicalEffects used by the reference app.
It passes iOS availability warnings as errors for C, C++, Objective-C and
Objective-C++. Build output is isolated by target and deployment minimum.
Choose a new `WORK_ROOT` when changing the minimum iOS version.

### Experimental iOS 15 path

Qt 6.12 uses platform and threading APIs that iOS 15 lacks. Changing
`MinimumOSVersion` alone leaves calls to those APIs in the binary.

```bash
export WORK_ROOT="$GUIDE_ROOT/work-ios15"
export IOS_DEPLOYMENT_TARGET=15.0
export EXPERIMENTAL_IOS15=1
bash scripts/build-qt-host.sh
bash scripts/build-qt-ios.sh ios_arm64
```

The device script verifies and applies
[`qtbase-ios15.patch`](scripts/patches/qtbase-ios15.patch), SHA-256
`1a7a858d30f616d84e0b17c510fe64f88c449c932c0db776ae61ea0e9881ad63`.
It is tied to the exact qtbase revision above. The script detects previous
applications of the patch and stops on conflicts.

The patch addresses three compatibility issues.

1. **Mutexes** — Current `os_sync_*` futex calls require iOS 17.4. For earlier
   deployment targets, select Qt's generic mutex path and restore the public
   Mach-semaphore implementation from upstream Qt 6.8.3. Update the futex and
   `FutexAlwaysAvailable` decisions together.
2. **Metal and HDR** — Guard Metal 3 detection and newer HDR capabilities behind
   runtime availability checks. Retain SDR and disable unsupported capabilities on older systems.
3. **Platform APIs** — Retain compatible calendar permissions, accessibility
   traits, Pencil hover/rotation and HDR behavior when newer APIs are unavailable.

The patch retains upstream notices and uses public Mach APIs. It does not
make iOS 15 an officially supported Qt configuration, and it has not been
validated across every iOS 15 device or Qt module.

## Build the wheels

The following script runs all the steps, including Python setup and the host
and target builds. Choose one command in a fresh terminal at the repository
root. Each target produces a pair of wheels.

```bash
# iOS 18 baseline
TARGETS=ios_arm64 bash scripts/rebuild-ios-matrix.sh
```

```bash
# iOS 15 experiment
WORK_ROOT="$PWD/work-ios15" IOS_DEPLOYMENT_TARGET=15.0 EXPERIMENTAL_IOS15=1 \
    TARGETS=ios_arm64 bash scripts/rebuild-ios-matrix.sh
```

The host deployment/generator environment and source-build environment are
separate. The latter pins setuptools 78.1.0, packaging 24.2, build 1.2.2.post1
and wheel 0.46.3 as in the working build. The generator is the official
Shiboken 6.12 universal macOS wheel, verified against its pinned SHA-256.
The generator links Clang statically and uses the bundled host Qt libraries.

The script generates these CMake settings for the iOS 15 device build.

```cmake
include("/your/target/Qt/lib/cmake/Qt6/qt.toolchain.cmake")
set(CMAKE_OSX_SYSROOT iphoneos)
set(CMAKE_OSX_ARCHITECTURES arm64)
set(CMAKE_OSX_DEPLOYMENT_TARGET 15.0 CACHE STRING "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(Python_INCLUDE_DIR "/your/runtime/slice/include/python3.15" CACHE PATH "" FORCE)
set(Python_LIBRARY "/your/runtime/slice/lib/libpython3.15.dylib" CACHE FILEPATH "" FORCE)
set(Python_SOABI "cpython-315-iphoneos" CACHE STRING "" FORCE)
```

The runtime helper creates the framework-backed include/library symlinks.
FindPython resolved the symlinks after failing to read the framework path
directly. Python 3.13 runs the scripts. The target links Python 3.15.

Build OpenGL before Quick so the generated headers are available.

```text
Core,Gui,Network,OpenGL,Svg,Qml,Quick,QuickControls2
```

The driver runs `setup.py bdist_wheel` with
`--standalone`, `--no-qt-tools`, `--disable-pyi`, `--skip-mypy-test`,
`--disable-numpy-support`, explicit host/target/Python paths and `--plat-name`.

Look for wheels under `$WORK_ROOT/wheels/<target>/` and logs under
`$WORK_ROOT/logs/`. Test installation and launch separately.

## Matrix automation and audits

Select the destinations you need. This example builds for a phone and an Intel simulator.

```bash
TARGETS='ios_arm64 ios_x86_64_simulator' bash scripts/rebuild-ios-matrix.sh
TARGETS='ios_arm64 ios_x86_64_simulator' bash scripts/check-ios-matrix.sh
```

On Apple Silicon, choose `ios_arm64_simulator` for the simulator. The original
Intel simulator test used official Qt wheels. See the [full release results](MATRIX_RELEASE_RESULTS.md)
for later tests with wheels built from source.

The Python wheel auditor checks filename/internal tags, ZIP CRCs, CPU,
Mach-O platform and deployment minimum. It reads static archive members and
selects relevant XCFramework slices from their metadata. A universal
XCFramework can legitimately retain unused slices. Runtime auditing selects
the corresponding Python slice. Neither auditor executes target code.

## Known limitations

- This minimal build leaves out Widgets, WebEngine and Multimedia.
- Keep your modules/resources in the generated static registration list.
- A source build can consume many GB of intermediates and run slowly in a VM.
- Do not reuse desktop or simulator native extensions on the device.
- When replacing wheels, clear the matching generated `_wheels` cache and
  regenerate the project.
- Follow [RUNTIME_BUILD.md](RUNTIME_BUILD.md) for third-party dependencies.
- Keep private jailbreak GPU entitlements out of stock-signed IPAs.

## Upstream references

[Qt for iOS](https://doc.qt.io/qt-6/ios.html),
[PySide iOS deployment](https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-ios-deploy.html),
[Qt platform support](https://doc.qt.io/qt-6/supported-platforms.html).
