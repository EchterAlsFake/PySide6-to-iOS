"""Portable offline check using the staged Python packages and host extensions."""
from pathlib import Path

import certifi
import chompjs
from cryptography.hazmat.primitives import hashes
from curl_cffi import Curl
from selectolax.lexbor import LexborHTMLParser

assert Path(certifi.where()).is_file()
assert chompjs.parse_js_object("{ok: true}") == {"ok": True}
assert len(hashes.Hash(hashes.SHA256()).finalize()) == 32
assert LexborHTMLParser("<p>device</p>").css_first("p").text() == "device"
Curl().close()
