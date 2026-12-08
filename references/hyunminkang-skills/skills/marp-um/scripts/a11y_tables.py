#!/usr/bin/env python3
"""Give every HTML table a caption and header scopes, in place.

Usage:
  python3 a11y_tables.py FILE.html [...] [--captions hidden|visible] [-q]

Canvas's checker flags two things on every table that Markdown makes:
"The scope attribute is missing from the headers" and "Table does not have
a caption". For each <table> outside scripts this script

  1. adds scope="col" to header cells in <thead> (or in a first row of
     header cells when there is no <thead>), and scope="row" to every other
     header cell;
  2. adds a caption, unless the table has one: the text of the nearest
     heading above it in the same <section> (a slide), or in the page when
     there are no sections, else "Table N" (N counts every table in the
     page, from 1). Formulas in the heading become readable text
     (a11y_math.tex_plain): in slides from each formula's aria-label (run
     a11y_math.py first; an unlabeled formula adds nothing, as its text is
     empty), in notes from the $...$ or \\(...\\) TeX.

--captions hidden (the default, for slides) keeps the caption for screen
readers only, with the visually-hidden style the tier-3 viewer uses, so a
table in tiers 1-2 gets the same caption, character for character, as in
tier 3. --captions visible shows it above the table.

Re-running is safe: captions and scopes already present are kept.

As a module: fix_html(html, mode="hidden") -> (html, stats), caption_text().
"""
from __future__ import annotations

import argparse
import html as htmllib
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from a11y_math import tex_plain  # noqa: E402
from check_css_a11y import outside_scripts  # noqa: E402

# The tier-3 viewer's visually-hidden style (scripts/viewer/viewer.js, SR_ONLY).
HIDDEN_STYLE = ("position:absolute;width:1px;height:1px;margin:-1px;padding:0;border:0;"
                "overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap")
VISIBLE_STYLE = "caption-side:top;text-align:left;font-weight:700;padding:0 0 0.35em"

TABLE = re.compile(r"<table\b[^>]*>.*?</table\s*>", re.DOTALL | re.IGNORECASE)
TABLE_OPEN = re.compile(r"<table\b[^>]*>", re.IGNORECASE)
THEAD = re.compile(r"<thead\b[^>]*>.*?</thead\s*>", re.DOTALL | re.IGNORECASE)
ROW = re.compile(r"<tr\b[^>]*>.*?</tr\s*>", re.DOTALL | re.IGNORECASE)
TH = re.compile(r"<th\b([^>]*)>", re.IGNORECASE)
CELL = re.compile(r"<t[hd]\b", re.IGNORECASE)
HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.DOTALL | re.IGNORECASE)
SECTION = re.compile(r"<section\b", re.IGNORECASE)
MATH_BOX = re.compile(r"<mjx-container\b[^>]*>\s*<svg\b([^>]*)>.*?</mjx-container>",
                      re.DOTALL | re.IGNORECASE)
ARIA_LABEL = re.compile(r'\saria-label="([^"]*)"')
TEX = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.DOTALL)


def math_text(m: re.Match) -> str:
    label = ARIA_LABEL.search(m.group(1))
    return htmllib.escape(tex_plain(htmllib.unescape(label.group(1)))) if label else ""


def heading_text(inner: str) -> str:
    """A heading's text as the DOM's textContent gives it (trimmed), with
    each formula as readable text."""
    inner = MATH_BOX.sub(math_text, inner)
    text = htmllib.unescape(re.sub(r"<[^>]+>", "", inner))
    return TEX.sub(lambda m: tex_plain(next(g for g in m.groups() if g is not None)), text).strip()


def caption_text(document: str, start: int, number: int) -> str:
    """The caption of the table at document[start:], the number-th table."""
    sections = [m.start() for m in SECTION.finditer(document, 0, start)]
    found = ""
    for m in HEADING.finditer(document, sections[-1] if sections else 0, start):
        found = heading_text(m.group(2))
    return found or f"Table {number}"


def add_scope(tag_attrs: str, scope: str) -> tuple[str, bool]:
    if re.search(r"\sscope\s*=", tag_attrs, re.IGNORECASE):
        return f"<th{tag_attrs}>", False
    return f'<th{tag_attrs} scope="{scope}">', True


def add_scopes(table: str) -> tuple[str, int]:
    """scope="col" in <thead> (or a first row of only <th> without one), "row" elsewhere."""
    added = 0
    head = THEAD.search(table)
    if head:
        header = (head.start(), head.end())
    else:
        first = ROW.search(table)
        cells = CELL.findall(first.group(0)) if first else []
        all_th = first and cells and len(TH.findall(first.group(0))) == len(cells)
        header = (first.start(), first.end()) if all_th else (-1, -1)

    def scope(m: re.Match) -> str:
        nonlocal added
        tag, new = add_scope(m.group(1), "col" if header[0] <= m.start() < header[1] else "row")
        added += new
        return tag

    return TH.sub(scope, table), added


def fix_html(document: str, mode: str = "hidden") -> tuple[str, dict]:
    """(html, {"tables", "captions", "scopes"}); mode "hidden" or "visible"."""
    stats = {"tables": 0, "captions": 0, "scopes": 0}
    style = HIDDEN_STYLE if mode == "hidden" else VISIBLE_STYLE

    def fix_part(part: str) -> str:
        out: list[str] = []
        last = 0
        for m in TABLE.finditer(part):
            stats["tables"] += 1
            table, added = add_scopes(m.group(0))
            stats["scopes"] += added
            if not re.search(r"<caption\b", table, re.IGNORECASE):
                text = caption_text(part, m.start(), stats["tables"])
                opening = TABLE_OPEN.match(table).group(0)
                table = (f'{opening}<caption style="{style}">{htmllib.escape(text, quote=False)}'
                         f"</caption>{table[len(opening):]}")
                stats["captions"] += 1
            out += [part[last:m.start()], table]
            last = m.end()
        return "".join(out) + part[last:]

    return outside_scripts(document, fix_part), stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path, help="HTML files to repair")
    ap.add_argument("--captions", choices=("hidden", "visible"), default="hidden",
                    help="hidden (default, for slides): for screen readers only")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    for path in a.files:
        if not path.is_file():
            print(f"a11y_tables: {path} not found", file=sys.stderr)
            return 1
        html, stats = fix_html(path.read_text(encoding="utf-8"), a.captions)
        path.write_text(html, encoding="utf-8")
        if not a.quiet:
            print(f"{path}: {stats['tables']} table(s), {stats['captions']} caption(s) and "
                  f"{stats['scopes']} scope attribute(s) added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
