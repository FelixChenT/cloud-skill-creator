#!/usr/bin/env python3
"""Make marp-cli's slide chrome measurable by accessibility checkers, in place.

Usage:
  python3 a11y_slides.py SLIDES.html [...] [--theme THEME.css] [-q]

For the slides HTML of tiers 1-2 (marp-cli 4.5.1's bespoke template, which
render_node.js reproduces byte for byte). Only the viewer chrome changes;
slide content is left alone.

1. The on-screen controller (previous, page counter, next, full screen,
   overview, presenter) is reported once per control as "Insufficient
   contrast between foreground text and background", for three reasons:
   the bar's background is translucent (#000000a6), so what is behind its
   white text depends on the slide; each button hides its label with
   text-indent and shows an icon as a background image; and the counter
   inherits line-height 0 from the bar, so its box has no height to sample.
   An appended stylesheet makes the bar and its buttons opaque in the
   theme's dark color (the darker of its @paper and @ink, which white text
   reads on at 4.5:1 or more), states color and background together, and
   gives the counter the buttons' 32px line box.
2. marp-cli rules that state a light text color with no background, in the
   presenter and overview views, get the background those views paint
   (#161616), so a checker that reads each rule alone can pair them. Nothing
   changes on screen.
3. The controller becomes a navigation landmark.

Patterns not found (another marp-cli version) are reported as warnings.
Re-running is safe: the stylesheet is added once, marked by a comment.

As a module: fix_html(html, theme_css=None) -> (html, notes, warnings).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_css_a11y import (MIN_CONTRAST, RULE, STYLE, TEXT_COLOR, contrast,  # noqa: E402
                            outside_scripts, theme_colors)

MARKER = "/* marp-um a11y_slides: opaque on-screen controller */"
FALLBACK_BAR = "#1c1917"  # used without a theme (umich's ink)
OSC_DIV = '<div class="bespoke-marp-osc">'
OSC_NAV = '<div class="bespoke-marp-osc" role="navigation" aria-label="Slide navigation">'
OSC_PREFIXES = (
    'body[data-bespoke-view=""] .bespoke-marp-parent > .bespoke-marp-osc',
    'body[data-bespoke-view="next"] .bespoke-marp-parent > .bespoke-marp-osc',
)
# marp-cli paints the presenter and overview views on #161616
CONTEXT_BACKGROUNDS = (("presenter", "#161616"), ("overview", "#161616"))


def bar_color(theme_css: str | None) -> str:
    """The darker of the theme's paper and ink, if white text reads on it."""
    colors = theme_colors(theme_css)
    if colors:
        best = max(colors, key=lambda c: contrast("#ffffff", c))
        if contrast("#ffffff", best) >= MIN_CONTRAST:
            return best
    return FALLBACK_BAR


def selector(suffix: str = "") -> str:
    return ",\n".join(prefix + suffix for prefix in OSC_PREFIXES)


def override(bar: str) -> str:
    return f"""<style>
{MARKER}
{selector()} {{
  background-color: {bar} !important;  /* was #000000a6, translucent */
  color: #ffffff !important;
}}
{selector(" > button")},
button.bespoke-marp-overview-close {{
  background-color: {bar} !important;  /* solid, so the pair is measurable */
  color: #ffffff !important;
  opacity: 1 !important;
  /* font-size stays: zeroing it hides the off-canvas label from axe, but a
     checker that measures every element then reports "smaller than 9 points" */
}}
{selector(" > span")} {{
  color: #ffffff !important;
  background-color: {bar} !important;
  opacity: 1 !important;
  line-height: 32px !important;        /* the bar sets 0: nothing to sample */
}}
script {{
  /* a checker that reads the DOM can take script text for black text on the
     black <body>; never rendered */
  color: #eeeeee;
  background-color: #222222;
}}
</style>
"""


def pair_backgrounds(css: str) -> tuple[str, int]:
    """Give marp-cli's unpaired presenter/overview colors their real background."""
    paired = 0

    def repair(m: re.Match) -> str:
        nonlocal paired
        sel, decl = m.group(1), m.group(2)
        color = TEXT_COLOR.search(decl)
        if not color or re.search(r"background(?:-color)?\s*:", decl):
            return m.group(0)
        value = color.group(1).strip()
        if not value.startswith("#") or contrast(value, "#ffffff") >= MIN_CONTRAST:
            return m.group(0)
        for key, background in CONTEXT_BACKGROUNDS:
            if key in sel:
                paired += 1
                return f"{sel}{{background-color:{background};{decl}}}"
        return m.group(0)

    return RULE.sub(repair, css), paired


def fix_html(html: str, theme_css: str | None = None) -> tuple[str, list[str], list[str]]:
    """(fixed html, what was done, warnings)."""
    notes: list[str] = []
    warnings: list[str] = []
    if MARKER in html:
        return html, ["slide chrome already fixed"], warnings
    if OSC_DIV in html:
        html = html.replace(OSC_DIV, OSC_NAV)
        notes.append("controller is a navigation landmark")
    else:
        warnings.append(f"not found: {OSC_DIV} (another marp-cli version?)")
    paired = 0

    def styles(text: str) -> str:
        def one(m: re.Match) -> str:
            nonlocal paired
            css, n = pair_backgrounds(m.group(2))
            paired += n
            return m.group(1) + css + m.group(3)

        return STYLE.sub(one, text)

    html = outside_scripts(html, styles)
    if paired:
        notes.append(f"{paired} unpaired color(s) given their real background")
    if "</head>" not in html:
        warnings.append("not found: </head>; the controller stylesheet was not added")
        return html, notes, warnings
    bar = bar_color(theme_css)
    html = html.replace("</head>", override(bar) + "</head>", 1)
    notes.insert(0, f"on-screen controller made opaque ({bar})")
    return html, notes, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path, help="slides HTML (tiers 1-2)")
    ap.add_argument("--theme", type=Path, help="the deck's theme CSS (its @paper/@ink metadata)")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    theme = a.theme.read_text(encoding="utf-8") if a.theme else None
    for path in a.files:
        if not path.is_file():
            print(f"a11y_slides: {path} not found", file=sys.stderr)
            return 1
        html, notes, warnings = fix_html(path.read_text(encoding="utf-8"), theme)
        path.write_text(html, encoding="utf-8")
        for w in warnings:
            print(f"warning: {path}: {w}", file=sys.stderr)
        if not a.quiet:
            print(f"{path}: {'; '.join(notes) or 'nothing to fix'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
