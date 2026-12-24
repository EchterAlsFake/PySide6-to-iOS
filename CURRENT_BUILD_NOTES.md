# iPhone 7 build notes, October 2026

These notes cover the tests from 28 to 31 October with Python 3.15.0rc2.
For the current CLI, see [Getting started](README.md#get-started) and
[test results by version](MATRIX_RELEASE_RESULTS.md).

## Test environment

- Intel macOS 15.7.2 VM on Arch Linux with 16 GB of RAM, initially four
  virtual CPUs and later eight. The VM had no usable GPU.
- Xcode 26.3 with the iPhoneOS and iPhoneSimulator 26.2 SDKs. We selected
  Xcode outside `/Applications` with `DEVELOPER_DIR`.
- Python 3.13.16 on the Mac, PySide6 and Shiboken 6.12.0, Python 3.15.0rc2 in the app.
- Two iPhone 7 devices on iOS 15.8.8. One ran a rootless palera1n jailbreak.
  The other ran stock iOS.
- [Qt source revisions and reference wheel hashes](scripts/versions.json).

## 28 October — simulator to physical device

The Intel simulator used public `ios_x86_64_simulator` wheels. The simulator
could run without a VM GPU using `QT_QUICK_BACKEND=rhi`, `QSG_RHI_BACKEND=opengl`
and `QSG_RENDER_LOOP=basic` passed through `SIMCTL_CHILD_…` at launch.
The phone used Metal with its default settings.

The official Qt 6.12 build required iOS 18, so we rebuilt Qt and PySide6
for ARM64 and iOS 15. Host and target kits, native packages,
wheels, bundle IDs and data containers were kept separate from the simulator.

### Compiler and source-build findings

- `os_sync_*` locking APIs required 17.4. The patch selects the generic mutex
  path with the older public Mach-semaphore implementation and consistent futex flags.
- Metal 3/HDR and several UIKit/EventKit/accessibility/hover APIs needed runtime guards.
- Availability warnings were errors for all four source languages.
- Disabling animation in the host QML tools kept Qt Quick available on the phone.
- A normalized include/lib view into Python.framework fixed FindPython.
- The host Shiboken generator wheel included Clang, so we skipped the LLVM SDK.
- Build OpenGL bindings before Quick. The opposite order broke generated-header lookup.
- Never silently reuse an unpacked `_wheels` cache after replacing its source wheels.

### Results on the jailbroken phone

| Stage | Evidence/result |
| --- | --- |
| Native UIKit | The screen displayed “Hello World! Apple toolchain works.” |
| Embedded Python | stdlib/platform/computation probe succeeded |
| Qt rendering | Python + Qt text visibly confirmed |
| QML/Material | The button appeared and the counter recorded five taps |
| Graphics | Apple A10 Metal device, exposed window, presented frames |
| Native packages | CFFI, chompjs, selectolax, curl-cffi sync/async and cryptography checks passed |
| Real app | The app displayed its interface and responded to input |
| Media workflow | A fresh download played with sound after automatic remuxing |

### Jailbreak deployment and Metal

The VM reached the phone over Wi-Fi using SSH through NAT. SSH worked even
when the phone didn't respond to ping.

Rootless installation used `/var/jb/Applications`, a rootless shell, `ldid`,
`uicache` and `uiopen`. The app's separate data container was preserved across
bundle updates. Before replacing the bundle, we stopped the process by its executable
name (`<name>_bin` for the generated Python launcher).

Initial Qt tests stayed alive and rendered a correct offscreen image while
the physical screen remained black. Adding `UIApplicationSceneManifest` /
`QIOSWindowSceneDelegate` was necessary but insufficient. The key result was
that both Metal device creation and GLES context creation were denied under
the ad-hoc jailbreak signing setup.

A narrow `com.apple.security.iokit-user-client-class` allowlist for the A10
graphics/IOSurface classes restored graphics access in that **jailbreak**
installation. It did not add no-sandbox/platform-app/JIT privileges or change
global jailbreak settings. This does **not** establish that normal stock
development-signed apps need or may request that private entitlement.

The app used this scene configuration.

```xml
<key>UIApplicationSceneManifest</key>
<dict>
  <key>UIApplicationSupportsMultipleScenes</key><false/>
  <key>UISceneConfigurations</key>
  <dict>
    <key>UIWindowSceneSessionRoleApplication</key>
    <array><dict>
      <key>UISceneConfigurationName</key><string>Default Configuration</string>
      <key>UISceneDelegateClassName</key><string>QIOSWindowSceneDelegate</string>
    </dict></array>
  </dict>
</dict>
```

### Native dependency and FFmpeg findings

CFFI initially crashed in its closure preparation. Enabling its Apple/libffi
trampoline-table path made both a native call and callback work without JIT.
curl-cffi passed certificate-verified synchronous and asyncio requests.
cryptography passed Ed25519 and AES-GCM probes. OpenSSL reported that its legacy provider was unavailable.
We didn't test legacy algorithms.

The first phone download was 445,108,800 bytes of MPEG-TS with an `.mp4` name.
Apple reported it unreadable/unplayable. Standard embedded Python could not
launch a desktop FFmpeg subprocess, so a CPython extension linked static FFmpeg
libraries and copied the encoded streams into a faststart MP4.

The remux took 4.893 seconds. The MP4 with metadata and a PNG cover was
431,414,546 bytes, duration 1034.733333 s, H.264 1280×720/30fps and stereo AAC.
AVFoundation decoded audio and video. Full independent decoding counted
31,040 video / 44,562 audio frames, zero corrupt packets, zero decoding errors
and zero timestamp regressions. A single cover-art timescale probe warning
appeared in the report. A second download remuxed automatically and played with sound.

## 30 October — stock-iOS IPA preparation

We packaged a separate app for re-signing with iLoader or SideStore.
It used a new bundle ID so the test would leave the original installation
intact. The Mac had no Apple signing identity.

The packaging checks exposed five problems.

- The original signatures failed verification with Apple's tools.
- The private GPU entitlement had to be removed for stock iOS.
- 74 extension frameworks declared `APPL`. The packaged copy uses `FMWK`.
- Object files, static libraries and CMake files had been copied into the app.
- `codesign` printed entitlements as `[Dict]`. Adding `--xml` produced a readable plist.

The corrected IPA contained 75 embedded frameworks. All 76 executables
targeted ARM64 devices and the app required iOS 15. The signatures,
`.fwork` paths and ZIP checks passed. This app still needs an installation
test on stock iOS. The next day's phone test used a different app.

### Checks on the build scripts

- Python sources and shell examples parsed successfully. The helpers also parsed in macOS Bash 3.2.
- The device wheel pair passes inspection of 3,573 selected Mach-O objects, all minimum iOS 15.
- The Intel simulator pair passes 8,331 selected objects, maximum minimum iOS 18. Embedded
  FFmpeg XCFrameworks contain extra slices. The audit uses metadata to select the right ones.
- Python device, ARM simulator and Intel simulator slices pass metadata/header/platform audits.
- The auditor correctly rejects the official Intel wheels when asked for a maximum iOS 15 minimum.
- The copied legacy Qt patch reverse-applies cleanly to the actual patched source used for the build.
- The generic IPA helper packages the reference device app with 75 normalized frameworks,
  valid relative extension markers, empty entitlements, verified signatures and valid ZIP CRCs.
- The counter generated an Xcode project and built for the Intel simulator.
  This check stopped at compilation.
- Xcode's generic simulator destination tried to build for both CPU types.
  On Intel, `ARCHS=x86_64 ONLY_ACTIVE_ARCH=YES` limited it to one.
  With Xcode signing disabled, the Python build phase also needed
  `EXPANDED_CODE_SIGN_IDENTITY=-`.
- Local Markdown paths/anchors and public checksum endpoints for all three wheel targets were checked.

See the [validation data](scripts/validation.json) for the individual checks.

## 31 October — full matrix and stock-device test

The [full release](MATRIX_RELEASE_RESULTS.md) includes Qt and PySide6 6.12.0
for the phone and both simulator architectures. The test app linked on all
three targets. The Intel simulator ran the import test but produced a black
screenshot. The ARM64 simulator build was checked at link time only.

The device test app was packaged as `PySideMatrixSmoke-ios15.ipa`
for re-signing, with minimum iOS 15, 69 embedded frameworks and empty ad-hoc
entitlements. Its input SHA-256 is
`5e90a1ed23ffd4177327aa2baa1b376db7407e569e7eaabe106dcfdb6369cfa2`.
After re-signing, the app ran on a stock iPhone 7 with iOS 15.8.8. All 52
bindings imported and the tap counter worked. Testing individual hardware,
media and networking features requires separate checks.

The source and deployment patches now include UiTools' `libuiplugin.a`
and link it and `libpyside6remoteobjects.a` when their modules are used.
The generic IPA helper fills in Qt's missing scene delegate even when the
generated plist already has a scene manifest. Document sharing can be
enabled to retrieve the smoke application's JSON report and log.

See the [build instructions](RELEASE_MATRIX.md), [final validation data](https://github.com/EchterAlsFake/PySide6-to-iOS/blob/3f820ac88a96eadffca39533b66a189ef767150d/scripts/matrix-validation.json)
and [release files](https://github.com/EchterAlsFake/PySide6-to-iOS/releases/tag/6.12.0-ios15-cp315)
for the source archives, checksums and test IPA.
