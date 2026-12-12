from io import BytesIO
from pathlib import Path

from PIL import Image

stream = BytesIO()
Image.new("RGB", (4, 3), (10, 20, 30)).save(stream, "PNG")
stream.seek(0)
with Image.open(stream) as image:
    assert image.size == (4, 3)
    assert image.getpixel((1, 1)) == (10, 20, 30)


documents = Path.home() / "Documents"
documents.mkdir(exist_ok=True)
(documents / "pillow-ok").write_text("PNG round trip passed")
