"""Read app settings without importing the user's project."""

import ast
import re
import shutil
import sys
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from . import kit, stage
from .stage import project_recipes, relative

# Use the most recently reviewed kit for new projects.
PYTHON = max(kit.RUNTIMES, key=lambda v: tuple(map(int, v.split("."))))
QT = max(
    (key.split("-")[0] for key in kit.MANIFESTS if key.endswith("-cp315")),
    key=lambda v: tuple(map(int, v.split("."))),
)
HERE = Path(__file__).parent
STARTER = HERE / "starter" if (HERE / "starter").exists() else HERE.parent / "scripts/examples/hello"


WORKFLOW = """name: iPhone
on: workflow_dispatch
permissions:
  contents: read
jobs:
  build:
    uses: EchterAlsFake/PySide6-to-iOS/.github/workflows/ios.yml@ios-cli
    with:
      project: .
"""


def initialize(root, bundle_id=None, github=False):
    root.mkdir(parents=True, exist_ok=True)
    name = re.sub("[^A-Za-z0-9]", "", root.name) or "Hello"
    if not name[0].isalpha():
        name = "App" + name
    files = {}
    if not (root / "pyproject.toml").exists():
        bundle_id = bundle_id or f"org.example.{name}"
        validate_bundle(bundle_id)
        files["pyproject.toml"] = f'''[project]
name = "{name}"
version = "1.0.0"
requires-python = ">=3.15,<3.16"
dependencies = ["PySide6=={QT}"]

[tool.pyside6-ios]
bundle-id = "{bundle_id}"
'''
        if not any(root.glob("*.py")) and not (root / "src").exists() and not (root / "Main.qml").exists():
            for asset in ("main.py", "Main.qml"):
                files[asset] = (STARTER / asset).read_text()
    elif bundle_id:
        raise ValueError("Set bundle-id under [tool.pyside6-ios] in your existing pyproject.toml.")
    if not (root / ".python-version").exists():
        files[".python-version"] = PYTHON + "\n"
    if not (root / ".gitignore").exists():
        files[".gitignore"] = ".pyside6-ios/\ndist/\n.venv/\n__pycache__/\n"
    if github:
        workflow = root / ".github/workflows/iphone.yml"
        if not workflow.resolve().is_relative_to(root):
            raise ValueError("Keep the workflow directory inside this repository.")
        if not workflow.exists():
            workflow.parent.mkdir(parents=True, exist_ok=True)
            files[str(workflow.relative_to(root))] = WORKFLOW
    for filename, content in files.items():
        with (root / filename).open("x") as stream:
            stream.write(content)
        print(f"Created {root / filename}")
    if not files:
        print("Your project files are already in place.")
    if not (root / "main.py").exists():
        print("Set entry in [tool.pyside6-ios] if your app starts somewhere other than main.py.")
    print("Next, run pyside6-ios check from the project folder.")
    if github:
        print("Commit .github/workflows/iphone.yml with your app, then open Actions → iPhone → Run workflow.")


def validate_bundle(value):
    if not re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", value):
        raise ValueError("Use a bundle ID such as com.example.Hello.")


class Project:
    def __init__(self, root):
        self.root = root
        if not all((root / p).is_file() for p in ("pyproject.toml", ".python-version")):
            raise ValueError("Run pyside6-ios init in the folder containing your app first.")
        data = tomllib.loads((root / "pyproject.toml").read_text())
        metadata = data["project"]
        self.settings = settings = data.get("tool", {}).get("pyside6-ios", {})
        groups = metadata.get("optional-dependencies", {})
        requirements = list(metadata.get("dependencies", []))
        for group in set(settings.get("extras", [])) | {"gui"}:
            requirements.extend(groups.get(group, []))
        bindings = [
            r for r in map(Requirement, requirements) if stage.normalize(r.name) in ("pyside6", "shiboken6")
        ]
        if not any(r.name.lower() == "pyside6" for r in bindings):
            raise ValueError(f'Add "PySide6=={QT}" to your project dependencies.')
        if any(QT not in r.specifier or r.url for r in bindings):
            raise ValueError(f"This kit provides PySide6 and Shiboken {QT}. Check your Qt requirements.")
        python = (root / ".python-version").read_text().strip()
        if python != PYTHON or python not in SpecifierSet(metadata.get("requires-python", "")):
            raise ValueError(f"This kit needs Python {PYTHON}. Check .python-version and requires-python.")
        if sys.version.split()[0] != python:
            raise ValueError(f"Reinstall pyside6-ios-toolchain with --python {python}.")
        self.python, self.qt, self.tag, _ = kit.versions(root, qt=QT)
        self.title = re.sub("[^a-zA-Z0-9]", "", metadata["name"])
        if not self.title or not self.title[0].isalpha():
            self.title = "App" + self.title
        self.bundle = settings.get("bundle-id", "org.example." + self.title)
        validate_bundle(self.bundle)
        self.version = settings.get("version", metadata.get("version", "1.0"))
        if not re.fullmatch(r"\d+(?:\.\d+){0,2}", self.version):
            raise ValueError('Set version = "1.0.0" in [tool.pyside6-ios] for a numeric iOS version.')
        for key in ("include", "modules", "extras", "exclude"):
            if key in settings and (
                not isinstance(settings[key], list)
                or any(not isinstance(value, str) for value in settings[key])
            ):
                raise ValueError(f"{key} must be a list of strings in [tool.pyside6-ios].")
        self.entry = relative(settings.get("entry", "main.py"))
        self.recipes = project_recipes(root, settings.get("recipes", {}))

    def files(self):
        if not (self.root / self.entry).is_file() or self.entry.suffix != ".py":
            raise ValueError(f"Cannot find {self.entry}. Set entry under [tool.pyside6-ios].")
        include = self.settings.get("include", ["*.py", "*.qml", "src", "assets", "qml"])
        selected = {self.entry}
        for pattern in include:
            if not relative(pattern).parts:
                raise ValueError("List the files and folders to bundle in include.")
            for item in self.root.glob(pattern):
                for path in item.rglob("*") if item.is_dir() else [item]:
                    selected.add(path.relative_to(self.root))
        for item in sorted(selected):
            path = self.root / item
            if (
                not path.is_file()
                or path.resolve() != path
                or any(
                    p.startswith(".") or p in {"__pycache__", "dist", "build", "deployment", "venv"}
                    for p in item.parts
                )
                or item.suffix.lower() in {".pem", ".key", ".p12", ".pyc", ".so", ".dylib"}
            ):
                if item == self.entry:
                    raise ValueError("Use a regular Python file inside your project for entry.")
                continue
            if item == Path("main.py") and self.entry != item:
                continue
            if item.parts[0] in {"packages", "Frameworks", "Info.plist", self.title}:
                raise ValueError(f"Choose another location for {item}. Xcode owns this path.")
            yield item

    def copy_app(self, destination):
        destination.mkdir()
        modules = {"Core", "Gui"}
        styles = set()
        qml_styles = set()
        for item in self.files():
            target = destination / item
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.root / item, target)
            if item.suffix == ".py":
                tree = ast.parse(target.read_bytes(), filename=str(item))
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "setStyle"
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "QQuickStyle"
                        and node.args
                        and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)
                    ):
                        styles.add(node.args[0].value)
                    if isinstance(node, ast.ImportFrom) and node.module == "PySide6":
                        modules.update(a.name[2:] for a in node.names if a.name.startswith("Qt"))
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        for package in (
                            [node.module or ""]
                            if isinstance(node, ast.ImportFrom)
                            else [a.name for a in node.names]
                        ):
                            if package.startswith("PySide6.Qt"):
                                modules.add(package.split(".")[1][2:])
            if item.suffix == ".qml":
                qml_styles.update(
                    re.findall(r"^\s*import\s+QtQuick\.Controls\.(\w+)", target.read_text(), re.MULTILINE)
                )
                modules.update(["Network", "Qml", "Quick", "QuickControls2", "OpenGL", "Svg"])
        for style in sorted(styles - qml_styles - {"Basic", "iOS"}):
            print(
                f"Warning — Qt may skip the {style} style during static linking. "
                f"Add 'import QtQuick.Controls.{style}' to your QML or use the default iOS style."
            )
        if self.entry != Path("main.py"):
            (destination / "main.py").write_text(
                "import runpy, sys\nfrom pathlib import Path\n"
                f"entry = Path(__file__).parent / {str(self.entry)!r}\n"
                'sys.path.insert(0, str(entry.parent))\nrunpy.run_path(str(entry), run_name="__main__")\n'
            )
        selected = self.settings.get("modules", sorted(modules))
        if not selected or not all(re.fullmatch(r"[A-Za-z0-9]+", m) for m in selected):
            raise ValueError('Use Qt module names such as ["Core", "Gui", "Widgets"].')
        return selected
