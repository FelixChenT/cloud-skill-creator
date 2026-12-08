#!/usr/bin/env python3
"""Check the CSS of built pages and themes the way a static checker reads it.

Usage:
  python3 check_css_a11y.py FILE.html|THEME.css [...] [--theme THEME.css] [--json]

Canvas's accessibility checker reads the stylesheet without rendering the
page, which makes it strict in two ways that a browser audit never is:

  contrast   a rule that states a text color is measured against the
             background stated in the same rule; with none, against a
             default, because the checker does not walk up the page
  font size  em and rem sizes are taken against 16px, not the real parent

This script reports both, rule by rule:

  * a text color below 4.5:1 on its background. A rule with no background
    (or a transparent one) is measured against the theme's paper, read from
    its "/* @paper #.. @ink #.. */" metadata (--theme; white without one);
    alpha colors are composited first. When the paper is not white, rules
    that pass on the paper but not on white are counted in one warning: a
    checker that assumes white would report them. For a theme (a .css
    argument), and in the build for the theme, the deck's styles and the
    notes, each such rule is an error instead: a rule that states a text
    color must state its background beside it.
  * a font size below 9pt.

Severity: rules of the theme and of the deck's own <style> are errors (exit
code 1); the viewer chrome that marp-cli and the tier-3 viewer add (selectors
naming bespoke, html, body, script, or the mu- viewer) gives warnings only.
A .css argument is checked as a theme: every rule is the theme's. Styles
inside <script> elements are not styles and are skipped.

As a module this is also the shared reader of the a11y scripts:
outside_scripts(html, fn, also), style_blocks(html), css_rules(css),
parse_color(text), contrast(fg, bg), theme_colors(theme_css).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

MIN_CONTRAST = 4.5
MIN_POINTS = 9.0
ASSUMED_ROOT_PX = 16.0
WHITE = (1.0, 1.0, 1.0, 1.0)

SCRIPT = re.compile(r"<script\b.*?</script\s*>", re.DOTALL | re.IGNORECASE)
STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.DOTALL | re.IGNORECASE)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
TEXT_COLOR = re.compile(r"(?<![-\w])color\s*:\s*([^;}!]+)")
BACKGROUND = re.compile(r"(?<![-\w])background(?:-color)?\s*:\s*([^;}]+)")
COLOR_TOKEN = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:black|white|transparent)\b", re.IGNORECASE)
FONT_SIZE = re.compile(r"(?<![-\w])font-size\s*:\s*([0-9.]+)(px|em|rem|pt)\b")
METADATA = re.compile(r"@paper\s+(#[0-9a-fA-F]{6})\s+@ink\s+(#[0-9a-fA-F]{6})")
# Selectors of the viewer chrome (one comma-separated part each).
CHROME = re.compile(r"bespoke|^\s*(?:html|body|script|:root)\b|::view-transition|\.mu-|#mu-",
                    re.IGNORECASE)
NAMED = {"black": "#000000", "white": "#ffffff", "transparent": "#0000"}


# ---------------------------------------------------------------------------
# Reading HTML and CSS (shared with the other a11y scripts)


def outside_scripts(html: str, fn, also: tuple[str, ...] = ()) -> str:
    """html with fn applied to every stretch outside <script> elements (and
    outside the elements named in also, e.g. ("pre", "code"))."""
    skip = SCRIPT if not also else re.compile(
        r"<(script|%s)\b.*?</\1\s*>" % "|".join(also), re.DOTALL | re.IGNORECASE)
    out, last = [], 0
    for m in skip.finditer(html):
        out += [fn(html[last:m.start()]), m.group(0)]
        last = m.end()
    out.append(fn(html[last:]))
    return "".join(out)


def style_blocks(html: str) -> list[str]:
    """The contents of every <style> element outside scripts."""
    found: list[str] = []

    def collect(text: str) -> str:
        found.extend(m.group(2) for m in STYLE.finditer(text))
        return text

    outside_scripts(html, collect)
    return found


def css_rules(css: str) -> list[tuple[str, str]]:
    """(selector, declarations) of every innermost rule; comments removed."""
    return [(s.strip(), d) for s, d in RULE.findall(CSS_COMMENT.sub("", css))]


def parse_color(text: str) -> tuple[float, float, float, float] | None:
    """(r, g, b, alpha) in 0..1 of a hex color or black/white/transparent."""
    text = NAMED.get(text.strip().lower(), text.strip())
    if not re.fullmatch(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", text):
        return None
    h = text[1:]
    if len(h) <= 4:
        h = "".join(c * 2 for c in h)
    values = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
    return tuple(values) if len(values) == 4 else (*values, 1.0)


def over(color: tuple, ground: tuple) -> tuple:
    """color composited over an opaque ground."""
    a = color[3]
    return tuple(c * a + g * (1 - a) for c, g in zip(color[:3], ground[:3])) + (1.0,)


def luminance(color: tuple) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in color[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg) -> float:
    """WCAG contrast of two colors (hex strings or parse_color tuples)."""
    fg = parse_color(fg) if isinstance(fg, str) else fg
    bg = parse_color(bg) if isinstance(bg, str) else bg
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def to_hex(color: tuple) -> str:
    return "#" + "".join(f"{round(v * 255):02x}" for v in color[:3])


def theme_colors(theme_css: str | None) -> tuple[str, str] | None:
    """(paper, ink) from a theme's "/* @paper #.. @ink #.. */" metadata."""
    m = METADATA.search(theme_css or "")
    return (m.group(1).lower(), m.group(2).lower()) if m else None


def split_selector(selector: str) -> list[str]:
    """The comma-separated parts of a selector (commas inside :is() stay)."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(selector):
        depth += (c == "(") - (c == ")")
        if c == "," and depth == 0:
            parts.append(selector[start:i])
            start = i + 1
    return parts + [selector[start:]]


def is_chrome(selector: str) -> bool:
    return all(CHROME.search(part) for part in split_selector(selector))


# ---------------------------------------------------------------------------
# The checks


def check_rules(rules: list[tuple[str, str]], paper: str, theme_only: bool = False,
                require_background: bool = False) -> dict:
    """{"errors": [...], "warnings": [...]} for the rules; paper is the
    background of a rule that states none. With require_background, a
    non-chrome rule whose color has no background beside it and fails on white
    is an error (else such rules are counted in one warning)."""
    ground = parse_color(paper)
    errors: list[str] = []
    warnings: list[str] = []
    white_only = 0
    for selector, decl in rules:
        where = selector[-70:]
        bucket = warnings if not theme_only and is_chrome(selector) else errors
        m = TEXT_COLOR.search(decl)
        fg = parse_color(m.group(1)) if m else None
        if fg:
            bg_decl = BACKGROUND.search(decl)
            token = COLOR_TOKEN.search(bg_decl.group(1)) if bg_decl else None
            bg = parse_color(token.group(0)) if token else None
            stated = bg is not None and bg[3] > 0
            bg = over(bg, ground) if stated else ground
            ratio = contrast(over(fg, bg), bg)
            if ratio < MIN_CONTRAST:
                on = f"on {to_hex(bg)}" if stated else f"with no background (paper {to_hex(bg)})"
                bucket.append(f"{ratio:5.2f}:1  color {m.group(1).strip()} {on}  <-  {where}")
            elif not stated and bucket is errors and contrast(over(fg, WHITE), WHITE) < MIN_CONTRAST:
                if require_background:
                    errors.append(f"{contrast(over(fg, WHITE), WHITE):5.2f}:1  color {m.group(1).strip()} "
                                  f"with no background: reads on the paper {paper}, not on the white "
                                  f"a checker assumes; state background-color beside it  <-  {where}")
                else:
                    white_only += 1
        for value, unit in FONT_SIZE.findall(decl):
            px = float(value) * {"px": 1, "em": ASSUMED_ROOT_PX, "rem": ASSUMED_ROOT_PX, "pt": 4 / 3}[unit]
            if px * 0.75 < MIN_POINTS:
                bucket.append(f"{px * 0.75:5.1f}pt  font-size {value}{unit}  <-  {where}")
    if white_only:
        warnings.append(f"{white_only} rule(s) state a text color with no background; it reads on the "
                        f"paper {paper}, but a checker that assumes white would report it")
    return {"errors": errors, "warnings": warnings}


def check_file(path: Path, paper: str = "#ffffff") -> dict:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if path.suffix.lower() == ".css":
        colors = theme_colors(text)
        return check_rules(css_rules(text), colors[0] if colors else paper, theme_only=True,
                           require_background=True)
    return check_rules([r for css in style_blocks(text) for r in css_rules(css)], paper)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path, help="built HTML pages or theme CSS files")
    ap.add_argument("--theme", type=Path,
                    help="the deck's theme CSS: its paper backs rules with no background")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    a = ap.parse_args()
    paper = "#ffffff"
    if a.theme:
        colors = theme_colors(a.theme.read_text(encoding="utf-8"))
        if not colors:
            print(f"warning: {a.theme} has no '/* @paper #.. @ink #.. */' metadata; "
                  "measuring against white", file=sys.stderr)
        paper = colors[0] if colors else paper
    report = {}
    for path in a.files:
        if not path.is_file():
            print(f"check_css_a11y: {path} not found", file=sys.stderr)
            return 1
        report[str(path)] = check_file(path, paper)
    if a.json:
        print(json.dumps(report, indent=2))
    else:
        for name, r in report.items():
            print(f"{name}: {len(r['errors'])} error(s), {len(r['warnings'])} warning(s) "
                  f"(contrast below {MIN_CONTRAST}:1, font sizes below {MIN_POINTS:g}pt)")
            for e in r["errors"]:
                print(f"  error: {e}")
            for w in r["warnings"]:
                print(f"  warning: {w}")
    return 1 if any(r["errors"] for r in report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
