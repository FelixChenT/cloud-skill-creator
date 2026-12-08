#!/usr/bin/env python3
"""Make the links of an HTML file open in a new tab, in place.

Usage:
  python3 links_new_tab.py FILE.html [...] [-q]

Adds target="_blank" rel="noopener noreferrer" to every <a> whose href is a
destination: in-page anchors (#...), javascript: and mailto: links are left
alone. A target already present becomes _blank; a rel already present stays.
Links inside <script> elements are not links and are skipped. (Canvas shows
course files in a frame, where a link that replaces the frame strands the
reader.) Re-running is safe.

As a module: fix_html(html) -> (html, links changed).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_css_a11y import outside_scripts  # noqa: E402

SKIP = ("#", "javascript:", "mailto:")
ANCHOR = re.compile(r"<a\s+([^>]*?)(\s*/?)>", re.IGNORECASE)
HREF = re.compile(r"""\shref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
TARGET = re.compile(r"""(?<![-\w])target\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.IGNORECASE)


def fix_html(html: str) -> tuple[str, int]:
    count = 0

    def anchor(m: re.Match) -> str:
        nonlocal count
        attrs = m.group(1)
        href = HREF.search(" " + attrs)
        target = href and next(g for g in href.groups() if g is not None).strip()
        if not href or target.lower().startswith(SKIP):
            return m.group(0)
        new = TARGET.sub('target="_blank"', attrs) if TARGET.search(attrs) else attrs + ' target="_blank"'
        if not re.search(r"(?<![-\w])rel\s*=", new, re.IGNORECASE):
            new += ' rel="noopener noreferrer"'
        count += new != attrs
        return f"<a {new}{m.group(2)}>"

    html = outside_scripts(html, lambda text: ANCHOR.sub(anchor, text))
    return html, count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    for path in a.files:
        if not path.is_file():
            print(f"links_new_tab: {path} not found", file=sys.stderr)
            return 1
        html, count = fix_html(path.read_text(encoding="utf-8"))
        path.write_text(html, encoding="utf-8")
        if not a.quiet:
            print(f"{path}: {count} link(s) set to open in a new tab")
    return 0


if __name__ == "__main__":
    sys.exit(main())
