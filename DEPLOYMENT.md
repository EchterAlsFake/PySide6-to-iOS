# Manual iOS deployment with Xcode

To get a screenshot or an IPA without owning a Mac, [start with the CLI](README.md#get-started).
For an app with third-party Python packages, see the [dependency guide](TOOLCHAIN.md).
Use this page when you want to inspect or customize the generated Xcode project.

Qt's `pyside6-ios-deploy` generates an Xcode project. Xcode then compiles a
launcher, links Qt and bundles your Python code. The example uses the
[Qt Quick counter](scripts/examples/hello/) with PySide6 6.12.0 and Python
3.15.2. The original [iPhone 7 tests](CURRENT_BUILD_NOTES.md) used Python
3.15.0rc2. See [test results by version](MATRIX_RELEASE_RESULTS.md).

This unofficial guide was written with AI assistance. For platform details,
see [Qt's deployment tool](https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-ios-deploy.html),
[Qt for iOS](https://doc.qt.io/qt-6/ios.html) and
[CPython on iOS](https://docs.python.org/3.15/using/ios.html).

## Environment Setup (Xcode/SDK)

Start in a checkout of this repository on a Mac. Keep the same terminal open
throughout the steps. Install Xcode, open it once to finish setup and install
an iOS runtime in **Settings → Components** if you plan to use Simulator.
The original build used Xcode 26.3 with the 26.2 SDKs. Allow several tens of
GB for Xcode, simulator data and intermediate files.

Install the tools with [Homebrew](https://brew.sh/). Python 3.13 runs the
deployment scripts on the Mac. The app embeds its own copy of Python 3.15.2.

```bash
brew install cmake ninja git python@3.13 pkgconf autoconf automake libtool gh gnupg zstd
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-path
xcrun --sdk iphonesimulator --show-sdk-path
```

On Intel, you may need to download the universal simulator runtime.

```bash
xcodebuild -downloadPlatform iOS -architectureVariant universal
xcrun simctl list runtimes
xcrun simctl list devices available
```

## Get Prebuilt iOS Wheels

Pick the destination first. The simulator and a real iPhone need different
wheels even when both use ARM64.

| Destination | `TARGET` |
| --- | --- |
| Simulator on Apple Silicon | `ios_arm64_simulator` |
| Simulator on Intel | `ios_x86_64_simulator` |
| Physical iPhone or iPad | `ios_arm64` |

The example selects Apple Silicon. Change `TARGET` below for a different
destination. Then choose **one** of the two download options. Keep each
wheel pair in its own folder.

```bash
export GUIDE_ROOT="$PWD"
export WORK_ROOT="$GUIDE_ROOT/work"
export TARGET=ios_arm64_simulator
mkdir -p "$WORK_ROOT/wheels/$TARGET"
```

### Project wheels for iOS 15 and later

The [experimental iOS 15 release](https://github.com/EchterAlsFake/PySide6-to-iOS/releases/tag/6.12.0-ios15-cp315)
includes matching PySide6 and Shiboken wheels for all three targets. Sign in
with `gh auth login`, then download and check the pair for your target.

```bash
gh release download 6.12.0-ios15-cp315 --repo EchterAlsFake/PySide6-to-iOS \
    --dir "$WORK_ROOT/wheels/$TARGET" \
    --pattern "*-$TARGET.whl" --pattern SHA256SUMS --pattern SHA256SUMS.asc
python3.13 scripts/verify-release-assets.py "$WORK_ROOT/wheels/$TARGET" --target "$TARGET"
python3.13 scripts/check-ios-wheels.py "$WORK_ROOT/wheels/$TARGET" --target "$TARGET" --max-ios 15.0
```

The checksum file is GPG-signed with fingerprint
`7082BBFF855D47C6BB13C3BF6AC58B8CA26D1C5F`. With that public key in your
keyring, run `gpg --verify SHA256SUMS.asc SHA256SUMS` in the download directory.
Use the checksums to detect damaged files and the signature to verify the signer.

### Official Qt wheels for iOS 18 and later

The [Qt archive](https://download.qt.io/official_releases/QtForPython/)
provides matching wheels for [Qt's supported platforms](https://doc.qt.io/qt-6/supported-platforms.html).
Download the iOS wheels as files. The next step installs the host tools separately.

```bash
(
    set -e
    cd "$WORK_ROOT/wheels/$TARGET"
    for package in pyside6 shiboken6; do
        wheel="$package-6.12.0-6.12.0-cp315-cp315-$TARGET.whl"
        url="https://download.qt.io/official_releases/QtForPython/$package/$wheel"
        curl -fL --retry 3 "$url" -o "$wheel"
        curl -fL --retry 3 "$url.sha256" -o "$wheel.sha256"
        shasum -a 256 -c "$wheel.sha256"
    done
    python3.13 "$GUIDE_ROOT/scripts/check-ios-wheels.py" "$PWD" --target "$TARGET"
)
```

## Prepare Python and the deployment tools

From the repository root, [prepare the embedded Python runtime](RUNTIME_BUILD.md#prepare-and-audit-pythonxcframework).
The script downloads Python 3.15.2 and checks the archive against the project's
pinned checksum. Install Qt's deployment tools in a separate environment.

```bash
export PYTHON_XCFRAMEWORK="$WORK_ROOT/python/3.15.2/Python.xcframework"
bash scripts/build-ios-runtime.sh
bash scripts/check-ios-runtime.sh "$PYTHON_XCFRAMEWORK" "$TARGET"
python3.13 -m venv "$WORK_ROOT/venvs/deploy"
source "$WORK_ROOT/venvs/deploy/bin/activate"
python -m pip install 'PySide6-Essentials==6.12.0'
requirements=$(python -c 'import pathlib,PySide6; print(pathlib.Path(PySide6.__file__).parent / "scripts/requirements-ios.txt")')
python -m pip install -r "$requirements"
pyside6-ios-deploy --help
```

If your app uses UiTools or Remote Objects, apply the
[deployment tool patch](RELEASE_MATRIX.md) before generating the project.

## Build the App / IPA

### Configure `pysidedeploy.spec`

Copy the counter into a separate folder for your destination. Choose a unique
bundle ID if you plan to install it. The explicit `--xcframework-path` keeps
the app on Python 3.15.2. Without it, Qt's 6.12.0 deployment tool downloads an
older release candidate.

```bash
mkdir -p "$WORK_ROOT/apps/hello-$TARGET"
cp "$GUIDE_ROOT/scripts/examples/hello/"{main.py,Main.qml} "$WORK_ROOT/apps/hello-$TARGET/"
cd "$WORK_ROOT/apps/hello-$TARGET"
pyside6-ios-deploy main.py --init --name HelloIOS \
    --xcframework-path "$PYTHON_XCFRAMEWORK" \
    --bundle-id com.example.HelloIOS \
    --wheel-pyside "$WORK_ROOT/wheels/$TARGET/pyside6-6.12.0-6.12.0-cp315-cp315-$TARGET.whl" \
    --wheel-shiboken "$WORK_ROOT/wheels/$TARGET/shiboken6-6.12.0-6.12.0-cp315-cp315-$TARGET.whl"
```

Open `pysidedeploy.spec` and check the `[ios]` settings.

- `wheel_pyside` and `wheel_shiboken` must match the destination.
- `xcframework_path` points to the Python runtime.
- `bundle_id` identifies the app. For Xcode signing, set `team_id` and `signing_style`.
- Leave `deployment_target` empty to use the minimum supported by the selected Qt build.
- If you supply an `entitlements` file, your provisioning profile must allow those capabilities.

Under `[qt]`, check `modules` and `qml_files` for imports and plugins.
Generate the Xcode project from the saved settings.

```bash
pyside6-ios-deploy -c pysidedeploy.spec
```

### Run the final build

Open `deployment/$TARGET/HelloIOS.xcodeproj` in Xcode and choose the matching
destination. To build for the **simulator** in the terminal, use this command.
On an Intel Mac, change `ARCHS=arm64` to `ARCHS=x86_64`.

```bash
xcodebuild -project "deployment/$TARGET/HelloIOS.xcodeproj" \
    -scheme HelloIOS -configuration Debug -sdk iphonesimulator \
    -destination 'generic/platform=iOS Simulator' -derivedDataPath "$WORK_ROOT/derived/hello-$TARGET" \
    ARCHS=arm64 ONLY_ACTIVE_ARCH=YES CODE_SIGNING_ALLOWED=NO \
    CODE_SIGN_IDENTITY=- EXPANDED_CODE_SIGN_IDENTITY=- \
    EXPANDED_CODE_SIGN_IDENTITY_NAME=ad-hoc build
```

Python's build phase signs extension frameworks even when Xcode signing is
disabled. The explicit `-` identity avoids a missing keychain item error in
the simulator build.

For a **physical device**, use **Signing & Capabilities** to select your team
and bundle ID. Use Xcode's archive and export tools for a provisioned IPA.
If you plan to re-sign a device app with a sideloader, package the built
`.app` using the helper below. Replace the sample path and bundle ID.

```bash
python3.13 "$GUIDE_ROOT/scripts/package-ipa.py" \
    --app /absolute/path/to/HelloIOS.app \
    --output "$WORK_ROOT/HelloIOS-sideload.ipa" \
    --bundle-id com.example.HelloIOS.Sideload --display-name 'Hello iOS Test'
```

The helper copies the app, fixes framework metadata, removes build files
and checks the resulting ZIP. It signs frameworks and the app with ad hoc
signatures and empty entitlements. [Sign the IPA with your Apple account](README.md#install-on-an-iphone)
before installing it. A simulator build can't run on a phone.

The helper removes `packages/PySide6/Qt/lib` and keeps the QML resources.
Make sure runtime libraries are in `Frameworks` before packaging, especially
if you use Qt Multimedia.

### Install & Debug on Device

For the **simulator**, replace `YOUR_SIMULATOR_UUID` with an ID from the device
list and use the path to your simulator build.

```bash
xcrun simctl list devices available
export SIMULATOR_ID=YOUR_SIMULATOR_UUID
xcrun simctl boot "$SIMULATOR_ID"  # omit if already booted
open "$DEVELOPER_DIR/Applications/Simulator.app"
xcrun simctl bootstatus "$SIMULATOR_ID" -b
xcrun simctl install "$SIMULATOR_ID" /absolute/path/to/HelloIOS.app
xcrun simctl launch --console "$SIMULATOR_ID" com.example.HelloIOS
```

Use the bundle ID from the built `Info.plist`. In the Intel VM without GPU
support, these settings let Qt Quick render through OpenGL.

```bash
SIMCTL_CHILD_QT_QUICK_BACKEND=rhi SIMCTL_CHILD_QSG_RHI_BACKEND=opengl \
SIMCTL_CHILD_QSG_RENDER_LOOP=basic \
xcrun simctl launch --console "$SIMULATOR_ID" com.example.HelloIOS
```

These graphics settings were specific to the Intel VM. Leave Metal enabled
on the phone.

For an **iPhone**, install from Xcode or use a sideloader such as
[iLoader](https://github.com/nab138/iloader) or
[SideStore](https://docs.sidestore.io/docs/installation/install). Follow
the prompts to trust the computer and the developer. The
[original jailbreak experiment](CURRENT_BUILD_NOTES.md#jailbreak-deployment-and-metal)
used a different installation process. A standard phone can run a signed app.

## Common Errors & Fixes

| Symptom | What to check |
| --- | --- |
| iOS SDK not found | Point `DEVELOPER_DIR` to the full Xcode installation |
| `pip` rejects the target wheel | Pass the iOS wheel to `pyside6-ios-deploy` |
| ARM64 code cannot run on device | Inspect `LC_BUILD_VERSION` to confirm the binary targets a device |
| Generic simulator build tries ARM64 with Intel wheels | Pass `ARCHS=x86_64 ONLY_ACTIVE_ARCH=YES` for Intel |
| Minimum iOS rejected | Choose compatible wheels or rebuild Qt and PySide6 for that iOS version |
| CMake cannot find target Python | Check the `include/python3.15` and `lib/libpython3.15.dylib` symlinks |
| Quick wrappers cannot find OpenGL headers | Build `Core,Gui,Network,OpenGL,Svg,Qml,Quick,QuickControls2` in that order |
| CFFI callback crashes in `ffi_prep_closure_loc` | Match CFFI Apple trampoline-table defines to target libffi |
| Missing PySide/QML module | Check which modules and plugins the launcher registers, then regenerate the project |
| Missing certifi/data/`.dist-info` | Copy the complete package folder and its metadata |
| Read-only bundle writes | Write to Documents, Application Support or Caches inside the app's data container |
| `subprocess` unavailable | Use an in-process library such as the [FFmpeg bridge](RUNTIME_BUILD.md#in-process-ffmpeg-remuxing) |
| `.mp4` will not play | Check the container format. A renamed MPEG-TS file still needs remuxing |
| Black screen with live process | Check the scene, window visibility and Metal access |
| IPA entitlement/signature error | Re-sign/provision, remove private jailbreak entitlements and verify every framework |
| Python copy phase reports a missing keychain item | Supply the explicit ad-hoc expanded identity in the simulator command above |
| Framework labeled `APPL` | Normalize to `FMWK` before signing |
| `codesign` prints `[Dict]` | Add `--xml` when parsing its entitlement output with `plistlib` |

---

## Debug startup failures

Start with the counter. If that works, add your app's QML and native imports
one at a time. To save startup errors on the device, write to the app's
Documents folder before you make any network requests.

```python
from pathlib import Path
import os, sys, traceback

working = Path.home() / 'Documents' / 'MyApp'
working.mkdir(parents=True, exist_ok=True)
os.chdir(working)
sys.stdout = (working / 'ios-runtime.log').open('w', buffering=1)
sys.stderr = sys.stdout

from PySide6.QtCore import qInstallMessageHandler
qInstallMessageHandler(lambda kind, context, message: print(message, flush=True))
print('Python entry reached', sys.version, sys.platform, flush=True)
```

Wrap your own entry function in exception handling and log `traceback.print_exc()` before re-raising.
For failures before Python starts, use Xcode's device console/crash organizer or macOS Console.
You can collect these logs without SSH.

Our black-screen failure survived successful offscreen painting. Useful checks were
`MTLCreateSystemDefaultDevice()`, window/scene attachment, exposure and actual frame presentation.
Reading the counter value back from the phone confirmed that taps reached Qt.

---

## Building Qt and the Wheels Yourself

To build the full set of bindings for all three targets, follow the
[release build guide](RELEASE_MATRIX.md). For the smaller Qt Quick build
used in the original port, see the [Qt 6.12 source guide](SOURCE_BUILD_6.12.md).
The [runtime guide](RUNTIME_BUILD.md) covers native extensions and FFmpeg.
There is [no tested 6.11 build](SOURCE_BUILD_6.11.md).
Open a fresh terminal in the repository root and choose one build.

```bash
# Standard iOS 18 build
TARGETS=ios_arm64 bash scripts/rebuild-ios-matrix.sh
```

```bash
# Experimental iOS 15 build in a separate directory
WORK_ROOT="$PWD/work-ios15" IOS_DEPLOYMENT_TARGET=15.0 EXPERIMENTAL_IOS15=1 \
    TARGETS=ios_arm64 bash scripts/rebuild-ios-matrix.sh
```

## Contributing

For a GitHub build, include the command, the failing step and the relevant
log excerpt. For a local build, include your Mac's CPU, Xcode and SDK versions.
In both cases, share the Python and PySide6 versions and say whether you're
targeting a simulator or a device. For installation or launch issues, include
the iOS version and signing method. Remove credentials and personal details
from logs before sharing them.

## Support

If this project saved you time, you can support it on
[PayPal](https://paypal.me/EchterAlsFake) or [Ko-fi](https://ko-fi.com/echteralsfake).
