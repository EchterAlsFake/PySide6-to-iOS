"""Portable offline check using the staged Python packages and host extensions."""

from io import BytesIO
from pathlib import Path

import certifi
import chompjs
import msgpack
import xxhash
from cryptography.hazmat.primitives import hashes
from curl_cffi import Curl
from PIL import Image
from selectolax.lexbor import LexborHTMLParser

assert Path(certifi.where()).is_file()
assert chompjs.parse_js_object("{ok: true}") == {"ok": True}
assert len(hashes.Hash(hashes.SHA256()).finalize()) == 32
assert LexborHTMLParser("<p>device</p>").css_first("p").text() == "device"
Curl().close()

stream = BytesIO()
Image.new("RGB", (4, 3), (10, 20, 30)).save(stream, "PNG")
stream.seek(0)
with Image.open(stream) as image:
    assert image.size == (4, 3)
    assert image.getpixel((1, 1)) == (10, 20, 30)

assert msgpack.Packer.__module__ == "msgpack._cmsgpack"
assert msgpack.unpackb(msgpack.packb([1, 2])) == [1, 2]
assert xxhash.xxh64(b"").hexdigest() == "ef46db3751d8e999"
