"""Exercise the CLI without downloads, Apple SDKs or a connected device."""

import io
import json
import plistlib
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from toolchain import apple, cli, project, stage


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.app = self.root / "Test App"
        self.run_cli("init", self.app, "--bundle-id", "org.example.Test")

    def run_cli(self, *args, status=0):
        stream = io.StringIO()
        with (
            patch.object(sys, "argv", ["pyside6-ios", *map(str, args)]),
            redirect_stdout(stream),
            redirect_stderr(stream),
        ):
            self.assertEqual(cli.main(), status, stream.getvalue())
        return stream.getvalue()

    def test_init_is_safe_to_repeat(self):
        self.assertIn("org.example.Test", (self.app / "pyproject.toml").read_text())
        self.assertTrue((self.app / "Main.qml").exists())
        (self.app / "main.py").write_text("print(1)")
        (self.app / ".python-version").write_text("3.14")
        self.run_cli("init", self.app)
        self.assertEqual((self.app / "main.py").read_text(), "print(1)")
        self.assertEqual((self.app / ".python-version").read_text(), "3.14")
        message = self.run_cli("check", "--project", self.app, status=1)
        self.assertIn(".python-version", message)
        self.assertNotIn("Traceback", message)

    def test_generate_workflow_only_when_requested(self):
        workflow = self.app / ".github/workflows/iphone.yml"
        self.assertFalse(workflow.exists())
        self.run_cli("init", "--github", self.app)
        self.assertIn(
            "uses: EchterAlsFake/PySide6-to-iOS/.github/workflows/ios.yml@master", workflow.read_text()
        )
        workflow.write_text("# user-owned")
        self.run_cli("init", "--github", self.app)
        self.assertEqual(workflow.read_text(), "# user-owned")

    def test_warn_about_styles_missing_from_qml(self):
        main = self.app / "main.py"
        self.assertNotIn("setStyle", main.read_text())
        main.write_text('QQuickStyle.setStyle("Material")')
        self.assertIn("QtQuick.Controls.Material", self.run_cli("check", "--project", self.app))
        (self.app / "Main.qml").write_text("import QtQuick.Controls.Material")
        self.assertNotIn("Warning", self.run_cli("check", "--project", self.app))

    def test_existing_app_and_entrypoint(self):
        (self.app / "src").mkdir()
        (self.app / "src/start.py").write_text("from PySide6 import QtWidgets\nimport PySide6.QtNetwork")
        (self.app / "src/.env").write_text("hidden")
        (self.app / "src/other.pem").touch()
        (self.app / "src/link.py").symlink_to(self.app / "main.py")
        with (self.app / "pyproject.toml").open("a") as stream:
            stream.write('entry = "src/start.py"\ninclude = ["src"]\n')
        payload = self.root / "payload"
        modules = project.Project(self.app).copy_app(payload)
        self.assertEqual(set(modules), {"Core", "Gui", "Widgets", "Network"})
        self.assertEqual(list((payload / "src").iterdir()), [payload / "src/start.py"])
        self.assertIn("src/start.py", (payload / "main.py").read_text())
        self.assertFalse((payload / "Main.qml").exists())

    def test_empty_app_needs_no_network(self):
        with patch("subprocess.run", side_effect=AssertionError):
            text = self.run_cli("check", "--project", self.app)
        self.assertIn("Qt is included", text)
        self.assertFalse((self.app / "dist").exists())

    def test_all_unsupported_packages_are_reported(self):
        packages = [{"name": n, "version": "1", "sdist": {}} for n in ("one", "two")]
        with patch.object(stage, "resolve", return_value=packages):
            message = self.run_cli("check", "--project", self.app, status=1)
        self.assertIn("one==1, two==1", message)
        report = json.loads((self.app / ".pyside6-ios/device.json").read_text())
        self.assertEqual([p["method"] for p in report["packages"]], ["unsupported", "unsupported"])

    def test_simulator_cannot_use_device_wheel_or_recipe(self):
        pkg = {
            "name": "cryptography",
            "version": "1",
            "sdist": {},
            "wheels": [{"url": "a_arm64_iphoneos.whl", "hashes": {"sha256": "device"}}],
        }
        with self.assertRaisesRegex(ValueError, "iPhones only"):
            stage.split([pkg], target=stage.SIMULATOR)
        pkg["wheels"].append({"url": "b_arm64_iphonesimulator.whl", "hashes": {"sha256": "sim"}})
        self.assertEqual(
            stage.split([pkg], target=stage.SIMULATOR), (["cryptography==1 --hash=sha256:sim"], {})
        )

    def test_recipe_cannot_escape_and_official_wheel_wins(self):
        item = {"binary": "foo/_native.so", "c-sources": ["../foo.c"]}
        with self.assertRaisesRegex(ValueError, "inside"):
            stage.project_recipes(self.app, {"foo": item})
        item["c-sources"] = ["foo.c"]
        recipes = stage.project_recipes(self.app, {"Foo": item})
        pkg = {"name": "foo", "version": "1", "sdist": {}}
        self.assertEqual(stage.split([pkg], recipes=recipes), ([], {"foo": pkg}))
        pkg["wheels"] = [{"url": "foo_arm64_iphoneos.whl", "hashes": {"sha256": "ok"}}]
        self.assertEqual(stage.split([pkg], recipes=recipes)[1], {})
        item["script"] = "run.py"
        with self.assertRaisesRegex(ValueError, "either"):
            stage.project_recipes(self.app, {"foo": item})

    def test_patches_only_the_expected_phase(self):
        app = project.Project(self.app)
        xcode = self.root / "Test.xcodeproj"
        xcode.mkdir()
        plist = self.root / "Info.plist"
        plist.write_bytes(plistlib.dumps({"Test": 1}))
        pbx = xcode / "project.pbxproj"
        pbx.write_text('/* Copy Python Packages */ = { shellScript = "old"; };')
        apple.customize(app, xcode, self.app, self.root / "a'b", self.root)
        self.assertIn("VENDOR_DIR=", pbx.read_text())
        self.assertNotIn('"old"', pbx.read_text())
        self.assertEqual(plistlib.loads(plist.read_bytes())["CFBundleIdentifier"], app.bundle)
        pbx.write_text("changed generator")
        with self.assertRaisesRegex(ValueError, "Copy Python Packages"):
            apple.customize(app, xcode, self.app, self.root, self.root)

    def test_installed_application_verification(self):
        app = self.root / "Test.app"
        app.mkdir()
        (app / "Info.plist").touch()
        vendor = self.root / "vendor"
        vendor.mkdir()
        (vendor / "ok.py").write_text("print('ok')")
        shutil.copytree(vendor, app / "packages")
        (self.root / "dependencies.json").write_text(json.dumps(stage.manifest(vendor, {})))
        self.run_cli("verify", app)
        (app / "packages/ok.py").unlink()
        self.assertIn("Missing staged", self.run_cli("verify", app, status=1))
