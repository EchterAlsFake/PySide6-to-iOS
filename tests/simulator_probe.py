import sys
from io import BytesIO
from pathlib import Path

import humanize
import PySide6
from PySide6.QtCore import QSysInfo, qVersion
from PIL import Image

versions = (sys.version.split()[0], PySide6.__version__, qVersion())
print(f"Simulator runtime: Python {versions[0]}, PySide6 {versions[1]}, Qt {versions[2]}, "
      f"{QSysInfo.productType()} {QSysInfo.productVersion()} ({QSysInfo.currentCpuArchitecture()})", flush=True)
if versions != ("3.15.3", "6.12.1", "6.12.1") or sys.platform != "ios":
    raise RuntimeError(f"Unexpected iOS runtime: {sys.platform} {versions}")

# Test an actual call through a package using Python 3.15 lazy from-imports.
assert humanize.intcomma(1234) == "1,234"

stream = BytesIO()
Image.new("RGB", (4, 3), (10, 20, 30)).save(stream, "PNG")
stream.seek(0)
with Image.open(stream) as image:
    assert image.size == (4, 3)
    assert image.getpixel((1, 1)) == (10, 20, 30)


documents = Path.home() / "Documents"
documents.mkdir(exist_ok=True)
(documents / "pillow-ok").write_text("PNG round trip passed")
