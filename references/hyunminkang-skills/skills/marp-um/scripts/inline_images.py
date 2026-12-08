#!/usr/bin/env python3
"""Put the local images of an HTML file inside it as data URIs, in place.

Usage:
  python3 inline_images.py FILE.html [...] [--base DIR ...] [-q]

Rewrites src="..." and poster="..." attributes and every CSS url(...) whose
target is a local file, including the forms Marp writes for background
images inside style attributes: url(&quot;images/x.png&quot;) and
url(&#39;images/x.png&#39;), as well as url("..."), url('...') and url(...).
URLs (http:, https:, //), data: URIs and in-page anchors stay as they are,
as does everything inside <script>, <pre> and <code> elements (code that
shows a url(...) is text, not an image).

A relative path is looked up in each --base folder in turn (the deck's
folder, when the HTML is written elsewhere), then next to the HTML file; a
percent-encoded path (Marp writes "my%20plot.png") is decoded when the
literal name is not found. A local image that is not found is fatal: the
file is left unchanged and the script exits with code 1, naming each
missing path, so no page ships with a broken image.

As a module: inline_html(html, bases) -> (html, inlined, missing).
"""
from __future__ import annotations

import argparse
import base64
import html as htmllib
import mimetypes
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_css_a11y import outside_scripts  # noqa: E402

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
        ".svg": "image/svg+xml", ".webp": "image/webp", ".bmp": "image/bmp",
        ".ico": "image/x-icon", ".avif": "image/avif",
        # Marp writes <video src=... poster=...> for video links; explicit, so the
        # result does not depend on the system's MIME registry
        ".mp4": "video/mp4", ".webm": "video/webm"}
# Not files: URLs with a scheme, protocol-relative URLs, in-page anchors.
NOT_LOCAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.IGNORECASE)
ATTRIBUTE = re.compile(r"""(\s(?:src|poster)\s*=\s*)(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
# url(&quot;x&quot;), url(&#39;x&#39;), url("x"), url('x') or url(x)
CSS_URL = re.compile(r"""(url\(\s*)(&quot;|&#39;|&#x27;|"|'|)(.*?)(\2\s*\))""", re.IGNORECASE)


def data_uri(path: Path) -> str:
    kind = MIME.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def find(ref: str, bases: list[Path]) -> Path | None:
    ref = ref.split("#")[0].split("?")[0]
    for name in dict.fromkeys((ref, unquote(ref))):
        for base in bases:
            path = base / name
            if path.is_file():
                return path
    return None


def inline_html(html: str, bases: list[Path]) -> tuple[str, int, list[str]]:
    """(html, images inlined, local paths not found); relative paths are
    looked up in each of bases in turn."""
    inlined = 0
    missing: list[str] = []

    def replace(prefix: str, target: str, suffix: str, whole: str) -> str:
        nonlocal inlined
        ref = htmllib.unescape(target).strip()
        if not ref or NOT_LOCAL.match(ref):
            return whole
        path = find(ref, bases)
        if path is None:
            missing.append(ref)
            return whole
        inlined += 1
        return prefix + data_uri(path) + suffix

    def attribute(m: re.Match) -> str:
        quote = '"' if m.group(2) is not None else "'"
        target = m.group(2) if m.group(2) is not None else m.group(3)
        return replace(f"{m.group(1)}{quote}", target, quote, m.group(0))

    def css_url(m: re.Match) -> str:
        return replace(m.group(1) + m.group(2), m.group(3), m.group(4), m.group(0))

    html = outside_scripts(html, lambda text: CSS_URL.sub(css_url, ATTRIBUTE.sub(attribute, text)),
                           ("pre", "code"))
    return html, inlined, missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--base", type=Path, action="append", default=[],
                    help="folder to look up relative paths in (repeatable), before the HTML's own folder")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    status = 0
    for path in a.files:
        if not path.is_file():
            print(f"inline_images: {path} not found", file=sys.stderr)
            return 1
        html, inlined, missing = inline_html(path.read_text(encoding="utf-8"), a.base + [path.parent])
        if missing:
            for ref in dict.fromkeys(missing):
                print(f"error: {path}: image not found: {ref}", file=sys.stderr)
            status = 1
            continue
        path.write_text(html, encoding="utf-8")
        if not a.quiet:
            print(f"{path}: {inlined} image(s) inlined")
    return status


if __name__ == "__main__":
    sys.exit(main())
