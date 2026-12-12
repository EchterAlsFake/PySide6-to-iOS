# Python and native extensions on iOS

For app dependencies, [start with the CLI](TOOLCHAIN.md). This guide explains
how the build embeds Python and packages native extensions. The phone runs
the copy of Python inside the app. You install dependencies during the build.

## Prepare and audit Python.xcframework

Run these commands from the repository root on a Mac with [Xcode and Python 3.13](DEPLOYMENT.md#environment-setup-xcodesdk).

```bash
bash scripts/build-ios-runtime.sh
bash scripts/check-ios-runtime.sh "$PWD/work/python/3.15.2/Python.xcframework" ios_arm64
```

The first command downloads the official Python 3.15.2 runtime and checks
the archive against the SHA-256 digest
`0f9fc7f61ceb8278a69fc7ec6089aad81789a96fa42f31cfe6d2f5f860d20a62`.
Override `PYTHON_XCFRAMEWORK` to reuse an existing extraction. For a different
embedded Python release, update the pins, rebuild matching bindings/extensions
and follow CPython's `Platforms/Apple` instructions rather than renaming wheel tags.

The device and simulator slices share the Python standard library.

```text
Python.xcframework/
  lib/python3.15/
  ios-arm64/Python.framework/
  ios-arm64_x86_64-simulator/Python.framework/
```

The helper adds `include/python3.15` and `lib/libpython3.15.dylib` symlinks in
the slices for CMake discovery. Keep the common standard library and matching
native extensions alongside `Python.framework`.

The runtime audit checks the XCFramework metadata, selected CPU/platform,
headers and common standard library. It cannot prove that `_ssl`, `_ctypes`
or any third-party extension will work in an actual installed app.

## Packaging pure Python and native extensions

Copy the full package tree, including resources, certificates and `.dist-info`
metadata, into the app's `packages` directory. Include that path in `sys.path`.

For Xcode, add [`scripts/bundle-vendor.sh`](scripts/bundle-vendor.sh) **after**
the generated Python copy phases and **before** final app signing. Set
`VENDOR_DIR` to your staged iOS packages and `PYTHON_XCFRAMEWORK` to the same
runtime used by PySide. The script copies full package trees and calls the
runtime's `build/utils.sh` function `process_dylibs`.

That converts each `.so` extension into a separately signed framework under
`Frameworks/`, leaves a relative `.fwork` marker on the Python import path,
and records the corresponding `.origin`. Keep paths relative and check for
leftover `.so` files in the package directories.
See [CPython's packaging explanation](https://docs.python.org/3.15/using/ios.html).

Before stock IPA packaging, check that every framework declares
`CFBundlePackageType=FMWK`. The original runtime generated `APPL` for 74
extension frameworks. The IPA helper fixes these on a copy before signing.
Remove any object files and static archives from the app's resources.
The native launcher registers static Qt modules. CPython's framework loader
handles third-party extensions.

## Native dependency reference

These versions were tested on the [iPhone 7 with Python 3.15.0rc2](CURRENT_BUILD_NOTES.md).

| Dependency | Reference | Device result |
| --- | --- | --- |
| libffi / CFFI | 3.8.0 / 2.1.1 | libc call and callback passed |
| chompjs | 1.4.1 | Parsed JavaScript object |
| selectolax | 1.0.2 | Lexbor HTML/CSS query |
| curl-cffi / curl-impersonate | 0.17.0 / 2.3.1 | Certificate-verified HTTPS, sync and asyncio |
| cryptography / OpenSSL | 50.0.2 / 3.5.9 | Ed25519 verification and AES-GCM round trip |
| FFmpeg | 9.0.2 | TS→MP4, metadata, cover art, native playback and full decode |

Use target Python headers, `xcrun --sdk iphoneos`, and
`-target arm64-apple-ios15.0` for the experimental device build. A simulator
requires `iphonesimulator` and a `...-simulator` triple, even when ARM64.
CPython's packaging step moves each `.cpython-315-iphoneos.so` extension
into its own framework.

### CFFI and libffi

The first callback crashed in `ffi_prep_closure_loc` because CFFI's allocator
did not match the target libffi's Apple trampoline-table configuration. The
working CFFI build uses these flags.

```text
-DFFI_AVAILABLE_APPLE=1 -DFFI_EXEC_TRAMPOLINE_TABLE=1
```

alongside its existing libffi include/archive, `FFI_BUILDING`, threading and
synchronization definitions. Rebuilding only Python wrapper code is not enough.
The working build needed no JIT entitlement.

### chompjs and selectolax

chompjs compiles its C module/parser/buffer against target Python. For
selectolax, compile the generated Lexbor wrapper plus the Lexbor source set
with `LEXBOR_STATIC` and the correct include root. Use separate object
directories for each target. Limiting parallel compilation kept memory use
within 16 GB.

### curl-cffi

Generate the CFFI wrapper from the matching curl-cffi source and its `shim.h` /
`shim.c`, then link the target curl-impersonate static archive, C++/zlib/iconv/
resolver libraries and required Apple frameworks. Our device archive was
`libcurl-ios-arm64.tar.gz` from curl-impersonate 2.3.1, SHA-256
`16a3095fe0b107af2007be22b87c9f594658a04a22ad694abfd460f9bd70743e`.

Preserve `certifi` data, and test both synchronous requests and `AsyncSession`.
The device tests made HTTPS requests to example.com.

### cryptography / OpenSSL

Build static OpenSSL for the selected iOS target, then use the matching Rust
target (`aarch64-apple-ios` on the phone), SDKROOT, deployment minimum, target
Python sysconfig data, headers and libpython compatibility view. The host and
target Rust outputs must remain separate.

An existing build-script branch intended for macOS needed narrowing from all
Apple targets to `apple-darwin`. Applying macOS linker settings to iOS
broke cross-compilation. The resulting `_rust.abi3.so` still needs iOS
framework packaging. Do not mistake its `abi3` suffix for cross-platform binary compatibility.

The app logged OpenSSL's unavailable legacy provider. Modern HTTPS, Ed25519
and AES-GCM tests passed. Legacy ciphers remain untested.

See the current [cryptography build script](toolchain/build-cryptography.sh)
and [native package recipes](toolchain/native_build.py) for the flags and
versions the CLI uses today.

## In-process FFmpeg remuxing

An iOS Python app cannot rely on launching the desktop `ffmpeg` executable
through `subprocess`. The working solution links libavformat/libavcodec/libavutil
into `_ios_ffmpeg`, a small CPython extension. It releases the GIL during local
file I/O and copies the encoded streams into an MP4 with `+faststart`.

Use the bundled helper to build the extension for a device.

```bash
python3.13 scripts/ffmpeg/build.py \
    --xcframework /absolute/path/to/Python.xcframework \
    --target ios_arm64 --min-ios 15.0 \
    --work-root "$PWD/work-ios15/ffmpeg" \
    --output "$PWD/work-ios15/vendor" --jobs 4
```

Use `18.0` for the supported baseline. Device output has the matching CPython
3.15 suffix and must go through the vendor/framework packaging phase. The
iPhone tests used the device bridge. The simulator options in this helper
still need runtime testing.

After packaging, call the extension from Python with paths the app can write.

```python
import _ios_ffmpeg
packets = _ios_ffmpeg.remux('/writable/input.ts', '/writable/output.mp4',
                            {'title': 'Local video'}, None)
```

The fourth argument optionally names a JPEG/PNG cover file. Input and output
must be different files. For tagging an existing MP4, write a temporary output
and replace the original only after success. Run this blocking operation with
`await asyncio.to_thread(...)` in an asynchronous app.

FFmpeg's `aac_adtstoasc` filter is included for ADTS AAC, and the MP4 muxer
inserts the required conversion. [FFmpeg documents this behavior](https://ffmpeg.org/ffmpeg-bitstream-filters.html#aac_005fadtstoasc).
The build disables GPL/version3/nonfree/network features and all encoders.
It keeps licenses and configuration files beside the extension and the source
archive and static libraries in the work directory.

The iPhone test used a 425 MiB MPEG-TS file with an `.mp4` extension.
The remux took 4.893 seconds. AVFoundation then played the video with sound.
An independent check decoded 31,040 video frames and 44,562 audio frames
without corrupt packets or decoding errors. A second download remuxed automatically.

## Runtime limits

- Use app-owned Documents/Application Support/Cache paths. `sys.platform` is
  `ios` on both simulator and device. Avoid assuming that Darwin means macOS.
- Check for imports that assume a desktop service or a platform-specific API.
- No account, licensing or provider test runs automatically in these helpers.
- Background transfers and memory-pressure behavior remain unverified.
- Test native modules on a phone after packaging and signing.

## References

[CPython iOS](https://docs.python.org/3.15/using/ios.html),
[FFmpeg remuxing example](https://github.com/FFmpeg/FFmpeg/blob/n9.0.2/doc/examples/remux.c),
[Apple bundle types](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundlepackagetype).
