#!/usr/bin/env python3
"""Rewrite marp-cli's chrome CSS so a static checker can read every color, in place.

Usage:
  python3 a11y_css.py SLIDES.html [...] [--theme THEME.css] [-q]

For the slides HTML of tiers 1-2 (marp-cli 4.5.1's bespoke template). A
checker that reads the stylesheet without rendering it cannot composite
alpha colors or read every color syntax, so it scores the text of those
rules against nothing. The theme itself needs no fix (make_theme.py writes
literal hex colors only); marp-cli's bespoke.css does:

  * the translucent controller, presenter-note and overview backdrops
    (#000000a6) become solid in the theme's dark color (the darker of its
    @paper and @ink metadata), the color a11y_slides.py paints the
    controller with; the other alpha colors become their solid equivalents
    over what sits behind them, and #0000 becomes "transparent";
  * a "background" shorthand holding a single color becomes
    "background-color", so a checker that reads only the longhand can pair
    it with the rule's text color (equivalent: no rule here relies on the
    shorthand resetting another rule's background image).

Each replacement is an exact string of marp-cli 4.5.1's CSS; one that is not
found (another marp-cli version) is reported as a warning, not an error.
Only <style> elements outside scripts change. Re-running is safe: the first
run marks the page and later runs leave it alone.

As a module: fix_html(html, theme_css=None) -> (html, warnings).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from a11y_slides import bar_color  # noqa: E402
from check_css_a11y import STYLE, outside_scripts  # noqa: E402

MARKER = "/* marp-um a11y_css */"
BAR = "{bar}"  # replaced by the theme's dark color


# (marp-cli 4.5.1 CSS, replacement)
REPLACEMENTS = (
    ("background:#000000a6", f"background-color:{BAR}"),       # controller, note buttons, overview
    ("scrollbar-color:#eeeeee80 #0000", "scrollbar-color:#eeeeee #161616"),  # presenter notes
    ("background:#eeeeee80", "background-color:#888888"),      # note scrollbar thumb on #222
    ("#222222d9", "#222222"),                                  # overview header backdrop
    ("background:#0000 ", "background:transparent "),          # icon buttons
    ("background:#0000;", "background:transparent;"),
    ("background:#0000}", "background:transparent}"),
)
SHORTHAND = re.compile(r"(?<![-\w])background:(\s*#[0-9a-fA-F]{3,8}\s*[;}!])")


def fix_html(html: str, theme_css: str | None = None) -> tuple[str, list[str]]:
    """(fixed html, warnings): one warning per replacement that was not found."""
    if MARKER in html:
        return html, []
    found = dict.fromkeys((old for old, _ in REPLACEMENTS), 0)
    bar = bar_color(theme_css)
    first = True

    def fix_css(m: re.Match) -> str:
        nonlocal first
        css = m.group(2)
        for old, new in REPLACEMENTS:
            found[old] += css.count(old)
            css = css.replace(old, new.replace(BAR, bar))
        css = SHORTHAND.sub(r"background-color:\1", css)
        if first:
            css, first = MARKER + css, False
        return m.group(1) + css + m.group(3)

    html = outside_scripts(html, lambda text: STYLE.sub(fix_css, text))
    return html, [f"not found in the CSS (another marp-cli version?): {old}"
                  for old, n in found.items() if not n]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path, help="slides HTML (tiers 1-2)")
    ap.add_argument("--theme", type=Path, help="the deck's theme CSS (its @paper/@ink metadata)")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    theme = a.theme.read_text(encoding="utf-8") if a.theme else None
    for path in a.files:
        if not path.is_file():
            print(f"a11y_css: {path} not found", file=sys.stderr)
            return 1
        original = path.read_text(encoding="utf-8")
        html, warnings = fix_html(original, theme)
        path.write_text(html, encoding="utf-8")
        for w in warnings:
            print(f"warning: {path}: {w}", file=sys.stderr)
        if not a.quiet:
            done = "already readable" if MARKER in original else \
                f"chrome CSS made readable, {len(warnings)} pattern(s) not found"
            print(f"{path}: {done}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
