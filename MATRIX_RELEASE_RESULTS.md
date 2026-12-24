# What has been tested

## Python 3.15.3 and PySide6 6.12.1

The [December 24 builds](https://github.com/EchterAlsFake/PySide6-to-iOS/actions/runs/51569676879)
compiled Qt and PySide6 from source with Xcode 26.3 on Apple Silicon. All three
wheel pairs passed the architecture, platform, integrity and iOS 15 deployment
checks. See the [build inventory and runtime report](scripts/matrix-validation.json).

On an iPhone 16 Pro simulator running iOS 18.5, the
[full import test](https://github.com/EchterAlsFake/PySide6-to-iOS/actions/runs/51586251604)
opened a [visible window](assets/readme/matrix-6.12.1.png) and imported all 52 Qt bindings, QtQmlFeatures and QtAsyncio.
The app reported Python 3.15.3 and version 6.12.1 for both Qt and PySide6.
This checks imports and window creation. Individual module features still need
app-specific tests.

The [CLI example builds](https://github.com/EchterAlsFake/PySide6-to-iOS/actions/runs/51588765121)
also launched the Qt Quick counter with Pillow and humanize in Simulator and
built a re-signable ARM64 IPA for the native dependency example.

The minimum deployment target remains iOS 15. The Intel simulator and a
physical iPhone have not run this version. The phone results below apply to
earlier builds.

## Python 3.15.2 and PySide6 6.12.0

The [GitHub workflow](.github/workflows/ios.yml) ran on Apple Silicon
macOS runners. The CLI used the Qt wheels from the release below with
a newer Python runtime.

| Build | Result |
| --- | --- |
| Qt Quick counter | The iPhone 16 Pro Max simulator showed the [counter's first screen](assets/readme/counter.png). The startup test also imported Pillow and humanize. |
| App with dependencies | An iPhone 16 Pro simulator launched the app with requests, Pillow and humanize. |
| iPhone 7 with iOS 15.8.8 | After signing and installation with iLoader, NativeCheck passed its offline checks. The Qt Quick counter responded to taps. |

### Physical iPhone test on 12 December 2026

The test used the [native dependency example](examples/dependencies/) with
two extra packages, requests and humanize, and logging for button taps.
The IPA contained 15 packages including their dependencies. Its checksum,
ZIP contents and bundled packages passed verification. All 85 native
binaries targeted ARM64 devices and required iOS 15.0 or earlier.

On the phone, Python reported version 3.15.2. The app displayed **All native
checks passed** and the counter reached **Tapped 2 times**. The device log
confirmed both the result and the tap events.

The [offline checks](examples/dependencies/smoke.py) exercised image handling,
parsing, hashing, MessagePack and curl initialization. The additional checks
loaded requests and called `humanize.intcomma`. This run made no network
requests. OpenSSL reported that its legacy provider was unavailable.
SHA-256 passed, but apps that need legacy algorithms should test them separately.

[Try the example on your phone](TOOLCHAIN.md#test-the-example-on-an-iphone)
or [preview the counter on GitHub](README.md#get-started).

## iOS 15 release with Python 3.15.0rc2

The [6.12.0-ios15-cp315 release](https://github.com/EchterAlsFake/PySide6-to-iOS/releases/tag/6.12.0-ios15-cp315)
used Qt and PySide6 6.12.0, Qt PDF source 6.140.0 and CPython 3.15.0rc2.
All three targets built from source with a minimum deployment target of
iOS 15.0. The Python XCFramework and host Shiboken generator came from
upstream binaries. The host Qt tools run on Intel macOS 15 or later.

Each target includes 52 Qt bindings, QtQmlFeatures, QtAsyncio, 105 QML
modules and 314 translation catalogs. All three passed the wheel integrity,
CPU, platform and minimum OS checks. The [test app](scripts/examples/matrix-smoke/)
linked for all three.

| Target | Runtime result |
| --- | --- |
| `ios_arm64` | On a stock iPhone 7 with iOS 15.8.8, the app imported all 52 bindings and the counter responded to taps. |
| `ios_arm64_simulator` | The Intel host could build the app but couldn't run this simulator. |
| `ios_x86_64_simulator` | On iOS 26.3.1 the imports passed and Qt reported a visible window. The screenshot was black in the VM without a GPU. |

The phone test covered imports, window creation and touch. Individual module
features and Rosetta support for the Intel host tools remain untested.
Support for iOS 15 is experimental.

The release includes signed checksums, source archives, build reports and
the device test IPA. The packaging report predates the successful phone test.
See the [validation data](https://github.com/EchterAlsFake/PySide6-to-iOS/blob/3f820ac88a96eadffca39533b66a189ef767150d/scripts/matrix-validation.json), the
[original phone tests](CURRENT_BUILD_NOTES.md) and the
[build and deployment patches](RELEASE_MATRIX.md) for UiTools and Remote Objects.
