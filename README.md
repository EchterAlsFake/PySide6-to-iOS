# [![PySide6 on iOS — build an iPhone app without a Mac](assets/readme/hero.png)](assets/readme/counter.png)

Build a **PySide6** app for iPhone from Linux, Windows or macOS. GitHub Actions runs Xcode for you. Preview the [first screen in a simulator](assets/readme/counter.png) or build an **IPA**, the app file you sign and install on an iPhone.

[Your app](#use-your-own-app) · [GitHub builds](#build-on-github-without-a-mac) · [Local builds](#build-on-a-mac)

## Get started

With an up-to-date [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Git](https://git-scm.com/downloads) installed, run this once.

```sh
uv tool install --python 3.15.3 pyside6-ios-toolchain==0.1.1
```

Upgrading from 0.1.0? Add `--force` to the install command, set your app's `.python-version` to `3.15.3` and update pinned PySide6 and Shiboken requirements to `6.12.1`.

If your terminal can't find `pyside6-ios`, run `uv tool update-shell` and reopen the terminal.

Choose one of the two setups below.

### Try the counter

Start outside any existing Git repository. These commands create a [Qt Quick counter](scripts/examples/hello/) and check its dependencies.

```sh
pyside6-ios init Hello --github
cd Hello
pyside6-ios check --simulator
```

You can now [build the counter on GitHub](#build-on-github-without-a-mac).

### Use your own app

Run these commands in your app folder.

```sh
pyside6-ios init --github
pyside6-ios check --simulator
```

`init` keeps your files. List PySide6 and your packages in `pyproject.toml` under `[project]`. If you only have `requirements.txt`, `init` copies simple requirements once. Make future edits in `pyproject.toml`.

If your app starts somewhere other than `main.py` or loads extra files, [tell the build what to include](TOOLCHAIN.md#choose-the-files-to-bundle).

For a physical iPhone, run `pyside6-ios check` instead. Some packages only work on a phone. Both commands check dependencies locally without launching the app.

## Build on GitHub without a Mac

Push your app, `pyproject.toml` and `.python-version` to GitHub. Include `.github/workflows/iphone.yml` on your **default branch**. Keep secrets, `dist/` and `.pyside6-ios/` out of Git.

<details>
<summary>First time pushing the counter to GitHub?</summary>

Install [GitHub CLI](https://cli.github.com/) and run these commands inside `Hello`. Choose a different repository name if you already have one called Hello.

```sh
gh auth login
git init -b main
git add .gitignore .python-version pyproject.toml main.py Main.qml
git add .github/workflows/iphone.yml
git commit -m "Add the counter and iPhone build"
gh repo create Hello --private --source=. --remote=origin --push
```

If GitHub rejects the workflow file because your login lacks the `workflow` permission, run `gh auth refresh -s workflow` and retry `git push -u origin main`.

</details>

Sign in with [GitHub CLI](https://cli.github.com/) using `gh auth login`. Run one of the following commands in your app folder. Both build your current branch on `origin` and download the result to `dist/github/<run-id>/`.

**Get a screenshot** without an iPhone or Apple account. Open `screen.png` to see how the app starts. You can't interact with the hosted simulator.

```sh
pyside6-ios github --simulator
```

**Build an IPA** for a physical iPhone. Once the CLI checks the downloaded file and its packages, [sign and install the app](#install-on-an-iphone).

```sh
pyside6-ios github
```

<details>
<summary>Run the build in your browser without GitHub CLI</summary>

Open **Actions → iPhone → Run workflow** on GitHub. Select the simulator checkbox for a screenshot or leave it clear for an IPA. Download the matching artifact from the finished run and unzip it.

- **simulator-check** contains `dist/simulator/screen.png`.
- **ios-app** contains the IPA under `dist/`, for example `dist/Hello.ipa`.

</details>

Builds can count against your GitHub Actions allowance. Keep sensitive data out of screenshots and logs.

### Install on an iPhone

Connect your iPhone to your computer. Use a sideloader you trust, such as [iLoader](https://github.com/nab138/iloader), to sign the IPA with your Apple account and install it. Keep your Apple credentials off GitHub. If prompted, follow [Apple's Developer Mode instructions](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device).

You can [try a prebuilt sample](TOOLCHAIN.md#test-the-example-on-an-iphone) before building your own app. See [what passed on an iPhone 7 with iOS 15.8.8](MATRIX_RELEASE_RESULTS.md#physical-iphone-test-on-12-december-2026).

## Build on a Mac

On an Apple Silicon Mac, open Xcode once to finish setup. For an interactive preview, install an iOS runtime in **Xcode → Settings → Components**, then run `pyside6-ios run` in your app folder. Run `pyside6-ios package` to build an IPA. See [local commands](TOOLCHAIN.md#local-commands) for more options.

## Troubleshooting

If uv cannot find Python 3.15.3, update uv and retry the install.

The CLI uses **Python 3.15.3** and **PySide6 6.12.1**. Check `.python-version` and `pyproject.toml` if your versions differ. The minimum target is iOS 15, with [experimental support for older devices](MATRIX_RELEASE_RESULTS.md).

- **Missing import** — Check your dependencies and the files you include. For example, `from PIL import Image` needs Pillow.
- **No wheel or recipe** — A native extension needs a build for your target. Check [supported packages](TOOLCHAIN.md#check-your-dependencies) or [add a recipe](TOOLCHAIN.md#add-a-project-recipe).
- **Missing Run workflow button** — Check [the default branch and your permissions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).
- **Build or launch fails** — Open **simulator-check** for the simulator logs, including `stderr.log`. For a device build, check **ios-diagnostics**.

## Guides and examples

[Python dependencies](TOOLCHAIN.md) · [Manual Xcode deployment](DEPLOYMENT.md) · [Build Qt from source](RELEASE_MATRIX.md) · [Test results](MATRIX_RELEASE_RESULTS.md)

[Native dependency example](examples/dependencies/) · [Repository layout and tests](TOOLCHAIN.md#repository-layout-and-tests) · [Contributing](DEPLOYMENT.md#contributing)

## License

PySide6-to-iOS is licensed under the [GNU Affero General Public License, version 3 only](LICENSE). Qt, PySide6, Python and other third-party components have their own licenses.
