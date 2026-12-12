"""Report upstream changes that require an iOS compatibility review."""
import json
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parents[1]
versions = json.loads((root / "scripts/versions.json").read_text())


def fetch(url):
    return subprocess.check_output(["curl", "--retry", "3", "-fsSL", url], text=True)


def report(name, current, latest):
    print(f"{name} configured {current}, upstream {latest}")
    if current != latest:
        print(f"::warning::{name} {latest} is available. Review iOS 15 compatibility and rebuild the kit.")


qt = json.loads(fetch("https://pypi.org/pypi/PySide6/json"))["info"]["version"]
report("PySide6", versions["qt"], qt)
releases = re.findall(r'href="(\d+\.\d+\.\d+)/"', fetch("https://www.python.org/ftp/python/"))
patches = [v for v in releases if v.startswith(versions["python_abi"] + ".")]
report("CPython", versions["python_release"], max(patches, key=lambda v: tuple(map(int, v.split(".")))))
