# PySide6 on iOS

Turn a Python app into an iPhone app. You can try it with a tiny Qt Quick counter, then use the same commands in your own project.

Have an Apple Silicon Mac with Xcode? You can run the app in Simulator or build an IPA locally. On Linux or Windows, check your dependencies locally and [let GitHub build the IPA](#build-on-github-without-a-mac).

## Try it with a new app

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. The CLI currently lives on the `ios-cli` branch. Run this once in your terminal.

```sh
uv tool install --python 3.15.2 git+https://github.com/EchterAlsFake/PySide6-to-iOS.git@ios-cli
```

If your shell can't find `pyside6-ios`, run `uv tool update-shell` and open a new terminal.

```sh
pyside6-ios init Hello
cd Hello
pyside6-ios check
```

You'll find the Python entry point in `main.py` and the counter in `Main.qml`. The kit already includes PySide6 and Shiboken.

### Run in Simulator

Open Xcode once to finish setup. Install an iOS simulator runtime under **Xcode → Settings → Components**, then run the following from the app folder.

```sh
pyside6-ios run
```

Tap the button and watch the count change. To pick a specific simulator, use `pyside6-ios run --device "iPhone 16"`. The first build downloads Python, Qt and the deployment tools.

### Build for your iPhone

```sh
pyside6-ios package
```

Take **`dist/Hello.ipa`** to iLoader or your usual sideloader. It needs to sign and provision the app with your Apple account before it can run on a stock iPhone. The IPA has an ad hoc signature and is meant for sideloading. Use the [Xcode guide](DEPLOYMENT.md) for signing and distribution through Apple.

## Use your own app

From the folder containing `main.py`, run `pyside6-ios init`. It keeps existing files. If you already have a `pyproject.toml`, add PySide6 to your existing dependencies and make sure `.python-version` contains `3.15.2`.

For example, an app that edits pictures could use this `pyproject.toml`.

```toml
[project]
name = "PhotoNotes"
version = "1.0.0"
dependencies = ["PySide6==6.12.0", "Pillow"]

[tool.pyside6-ios]
bundle-id = "com.example.photonotes"
```

Choose your own bundle ID. Run `pyside6-ios check`, then `pyside6-ios package`. Your IPA will be in `dist/PhotoNotes.ipa`.

By default the CLI picks up top-level Python and QML files plus `src/`, `qml/` and `assets/`. If your files live elsewhere, add these settings under the same `[tool.pyside6-ios]` heading. Change the paths to match your app. `include` replaces the defaults.

```toml
entry = "src/start.py"
include = ["src", "images", "translations"]
```

Keep credentials and private data outside the folders you ship. The CLI discovers Qt modules from imports and QML. For dynamic imports, you can list them explicitly with `modules = ["Core", "Gui", "Widgets"]`.

## Build on GitHub without a Mac

Run this from the root of your app repository.

```sh
pyside6-ios init --github
```

Commit the generated `.github/workflows/iphone.yml` with your code, `.python-version` and `pyproject.toml` on your default branch.

Open **Actions → iPhone → Run workflow**. Download **ios-app** from the finished run and unzip it. The IPA is inside `dist/`.

<details>
<summary>Already have a workflow, or keep your app in a subfolder?</summary>

You can call the build job directly. Change `project` to the path of your app.

```yaml
name: iPhone
on: workflow_dispatch
permissions:
  contents: read
jobs:
  build:
    uses: EchterAlsFake/PySide6-to-iOS/.github/workflows/ios.yml@ios-cli
    with:
      project: .
```

</details>

## Will my dependencies work?

Run `pyside6-ios check` for a phone or `pyside6-ios check --simulator` for Simulator. Each run resolves the latest versions your project allows. The current kit pairs Python 3.15.2 with PySide6 6.12.0 and targets ARM64 with a minimum of iOS 15.

| What the check finds | What happens |
| --- | --- |
| Pure Python wheel | The CLI installs it into the app's package directory. |
| Native wheel, such as Pillow | The CLI picks the wheel for your device or simulator. |
| Built-in recipe | Xcode builds cryptography, chompjs, curl-cffi or selectolax from source for iPhone. For cryptography, install [Rust with rustup](https://rustup.rs/) on your Mac. |
| Unsupported package | The check lists missing packages together. Try a version with an iOS wheel or [add a recipe in your app](TOOLCHAIN.md#add-a-project-recipe). |

A successful check covers dependency staging. To exercise your code, try `pyside6-ios check --smoke smoke.py` with a [short offline test](examples/dependencies/smoke.py). That test runs on your computer. Use Simulator or a phone to test the actual iOS binaries.

## Useful commands

| Command | When to use it |
| --- | --- |
| `pyside6-ios doctor` | Check your Python, uv and Xcode setup. |
| `pyside6-ios build` | Get a device `.app` in `dist/` without creating an IPA. |
| `pyside6-ios build --simulator` | Get a simulator `.app` under `dist/simulator/`. |
| `pyside6-ios verify dist/Hello.ipa` | Compare bundled packages and framework links with `dependencies.json` beside the IPA. |
| `pyside6-ios --help` | See all commands. Add `--help` after a command to see its options. |

Keep `dependencies.json` and `pylock.ios.toml` with the IPA you tested. A later build can pick up newer packages. The compatibility reports and full Xcode logs live in `.pyside6-ios/`. Add that folder and `dist/` to your `.gitignore`.

For the lower-level tools, see the [dependency guide](TOOLCHAIN.md), [manual deployment guide](DEPLOYMENT.md) and [Qt build matrix](RELEASE_MATRIX.md).
