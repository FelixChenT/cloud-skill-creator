#!/usr/bin/env python3
"""Fail when an HTML table has no caption or a header cell has no scope; warn about empty headers.

Usage:
  python3 check_tables.py FILE.html [...] [--json]

The build's gate for the two problems Canvas's checker reports on tables;
a11y_tables.py fixes them. Tables inside <script> elements are not tables
and are skipped. Exit code 1 when any table fails. A tier-3 page has no
tables until it is opened, so its result says nothing about the slides:
the build reports this check as "not run (tier 3)" for it.

A table whose header row has an empty cell (no text, image or formula) is
a warning, not a failure: a screen reader announces that column without a
name. It is often a two-column layout written as a table (the layout belongs
in <!-- _class: cols -->). The slide is read from the enclosing <section>'s
id: "N" in a slides page, "slide-N" in the notes.

As a module: table_problems(html) -> {"tables", "no_caption", "no_scope",
"empty_header"} (empty_header: the slide number of each such table, or None
when the page has no numbered sections).
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_css_a11y import outside_scripts  # noqa: E402

TABLE = re.compile(r"<table\b.*?</table\s*>", re.DOTALL | re.IGNORECASE)
TH = re.compile(r"<th\b([^>]*)>", re.IGNORECASE)
ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr\s*>", re.DOTALL | re.IGNORECASE)
CELL = re.compile(r"<(t[hd])\b[^>]*>(.*?)</\1\s*>", re.DOTALL | re.IGNORECASE)
SECTION_ID = re.compile(r'<section\b[^>]*\sid="(?:slide-)?(\d+)"', re.IGNORECASE)
CONTENT = re.compile(r"<(?:img|svg|math|mjx-container)\b", re.IGNORECASE)


def header_row(table: str) -> list[tuple[str, str]]:
    """(tag, inner HTML) of each cell of the table's first row (its header row)."""
    m = ROW.search(table)
    return [(c.group(1).lower(), c.group(2)) for c in CELL.finditer(m.group(1))] if m else []


def empty_cell(inner: str) -> bool:
    """No text, image or formula in a cell's inner HTML."""
    text = htmllib.unescape(re.sub(r"<[^>]+>", "", inner)).replace("\u00a0", " ")
    return not text.strip() and not CONTENT.search(inner)


def empty_headers(html: str) -> list:
    """The slide number (None when unknown) of each table whose header row
    has an empty cell."""
    found: list = []

    def scan(text: str) -> str:
        for m in TABLE.finditer(text):
            cells = header_row(m.group(0))
            if any(tag == "th" for tag, _ in cells) and any(empty_cell(c) for _, c in cells):
                ids = SECTION_ID.findall(text, 0, m.start())
                found.append(int(ids[-1]) if ids else None)
        return text

    outside_scripts(html, scan)
    return found


def table_problems(html: str) -> dict:
    tables: list[str] = []
    outside_scripts(html, lambda text: tables.extend(TABLE.findall(text)) or text)
    return {
        "tables": len(tables),
        "no_caption": sum(1 for t in tables if not re.search(r"<caption\b", t, re.IGNORECASE)),
        "no_scope": sum(1 for t in tables for attrs in TH.findall(t)
                        if not re.search(r"\sscope\s*=", attrs, re.IGNORECASE)),
        "empty_header": empty_headers(html),
    }


def empty_header_warning(slide) -> str:
    where = f"slide {slide}" if slide is not None else "a table"
    return (f"{where}: a table header cell is empty (a screen reader names no column); "
            "give every column a header, or lay out two columns with <!-- _class: cols -->")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    a = ap.parse_args()
    report = {}
    for path in a.files:
        if not path.is_file():
            print(f"check_tables: {path} not found", file=sys.stderr)
            return 1
        report[str(path)] = table_problems(path.read_text(encoding="utf-8"))
    if a.json:
        print(json.dumps(report, indent=2))
    else:
        for name, r in report.items():
            print(f"{name}: {r['tables']} table(s), {r['no_caption']} without a caption, "
                  f"{r['no_scope']} header cell(s) without scope")
            for slide in r["empty_header"]:
                print(f"  warning: {empty_header_warning(slide)}")
    return 1 if any(r["no_caption"] or r["no_scope"] for r in report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
