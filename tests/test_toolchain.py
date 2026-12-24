"""No network or Xcode required."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from toolchain import kit, native_build, stage, verify


class ToolchainTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.vendor = self.root / "vendor"
        self.vendor.mkdir()

    def test_selects_target_wheel_instead_of_building_source(self):
        package = {"name": "cryptography", "version": "51", "sdist": {}, "wheels": [
            {"url": "test-ios_13_0_arm64_iphoneos.whl", "hashes": {"sha256": "abc"}},
            {"url": "test-ios_13_0_arm64_iphonesimulator.whl", "hashes": {"sha256": "wrong"}}]}
        self.assertEqual(stage.split([package]), (["cryptography==51 --hash=sha256:abc"], {}))
        package.pop("wheels")
        self.assertEqual(stage.split([package]), ([], {"cryptography": package}))
        package["name"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown==51"):
            stage.split([package])

    def test_no_hidden_desktop_runtime(self):
        (self.vendor / "provider.py").write_text("from base import new_symbol\n")
        (self.vendor / "base.py").write_text("old_symbol = 1\n")
        with self.assertRaises(subprocess.CalledProcessError):
            stage.smoke(self.vendor, self.root, {}, {}, "import provider")

    def test_versions_fail_for_stale_or_duplicate_metadata(self):
        for version in ("1", "2"):
            folder = self.vendor / f"some_dep-{version}.dist-info"
            folder.mkdir()
            (folder / "METADATA").write_text(f"Name: Some_Dep\nVersion: {version}\n")
            with self.assertRaisesRegex(ValueError, "expected 2" if version == "1" else "Duplicate"):
                stage.check_versions(self.vendor, {"some-dep": "2"})

    def test_kit_follows_project_and_rejects_unknown_abi(self):
        project = Path(__file__).resolve().parents[1] / "examples/dependencies"
        self.assertEqual(kit.versions(project)[-1], "cp315")
        shutil.copy2(project / "pyproject.toml", self.root)
        (self.root / ".python-version").write_text("3.16.0")
        with self.assertRaisesRegex(ValueError, "cp316"):
            kit.versions(self.root)

    def test_cli_and_release_inputs_match(self):
        repo = Path(__file__).resolve().parents[1]
        pins = json.loads((repo / "scripts/versions.json").read_text())
        python, qt, tag, abi = kit.versions(repo / "examples/dependencies")
        self.assertEqual(python, pins["python_release"])
        self.assertEqual(qt, pins["qt"])
        self.assertEqual(abi, "cp" + pins["python_abi"].replace(".", ""))
        self.assertEqual(kit.RUNTIMES[python], pins["python_xcframework_sha256"])
        self.assertRegex(kit.MANIFESTS[tag], r"^[0-9a-f]{64}$")
        self.assertIn(f"/{python}/python-{python}-iOS-XCframework.tar.gz", pins["python_xcframework_url"])
        self.assertIn(f"shiboken6_generator-{qt}-", pins["host_generator_url"])

    def test_embedded_runtime_pin_is_checked_independently_of_app_requirements(self):
        (self.root / "pyproject.toml").write_text('[project]\ndependencies = ["PySide6"]\n')
        (self.root / ".python-version").write_text("3.14.0")
        pin = self.root / "ios-python-version"
        pin.write_text(sys.version.split()[0])
        with self.assertRaisesRegex(ValueError, "3.14.0"):
            stage.resolve(self.root, self.root)
        self.assertEqual(stage.resolve(self.root, self.root, version_file=pin), [])
        pin.write_text("3.15.1")
        with self.assertRaisesRegex(ValueError, "3.15.1"):
            stage.resolve(self.root, self.root, version_file=pin)

    def test_rejects_changed_archive(self):
        archive = self.root / "code.tar.gz"
        archive.write_bytes(b"bad")
        with patch("subprocess.run"), self.assertRaisesRegex(ValueError, "SHA-256"):
            native_build.download("https://example.com/archive", "0" * 64, archive)

    def test_staged_manifest_checks_native_links_and_every_file_in_ipa(self):
        (self.vendor / "example.py").write_text("value = 1")
        (self.vendor / "_parser.abi3.so").write_bytes(b"native")
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(stage.manifest(self.vendor, {})))
        app = self.root / "Payload/Example.app"
        app.mkdir(parents=True)
        (app / "Info.plist").touch()
        packages = app / "packages"
        packages.mkdir()
        shutil.copy2(self.vendor / "example.py", packages)
        marker = packages / "_parser.abi3.fwork"
        marker.write_text("Frameworks/_parser.framework/_parser\n")
        with self.assertRaisesRegex(ValueError, "Broken"):
            verify.check_app(app, manifest)
        binary = app / marker.read_text().strip()
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"native")
        verify.check_app(app, manifest)
        (packages / "example.py").write_text("value = 2")
        ipa = self.root / "example.ipa"
        with zipfile.ZipFile(ipa, "w") as archive:
            for path in app.rglob("*"):
                if path.is_file():
                    archive.write(path, path.relative_to(self.root).as_posix())
        with self.assertRaisesRegex(ValueError, "Modified"):
            verify.check_app(ipa, manifest)
