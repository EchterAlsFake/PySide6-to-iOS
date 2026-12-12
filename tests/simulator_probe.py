from io import BytesIO
from pathlib import Path

import humanize
from PIL import Image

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
