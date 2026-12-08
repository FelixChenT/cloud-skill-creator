#!/usr/bin/env python3
"""Write a marp-um theme (one flat CSS file) from a palette, checking contrast.

Usage:
  python3 make_theme.py --palette umich [--out DIR]          a built-in palette
  python3 make_theme.py --name osu --primary '#BB0000' --accent '#666666'
                        [--dark] [--title "Ohio State"] [--out DIR]
  python3 make_theme.py --palette-file my_palette.json [--out DIR]
  python3 make_theme.py --all                                rebuild themes/*.css
  add --report to print every checked text/background pair

A theme is theme_template.css with the palette's colors and the embedded
fonts (_vendor/fonts/fonts.css) filled in: literal hex colors only, no
var(), no @import, so Marp, VS Code and accessibility checkers all read it
the same way. Register it with the deck as `theme: <name>`.

--primary/--accent derive a full palette from two colors, starting from the
built-in "classic" palette (or "chalk" with --dark). The primary color is
darkened (or lightened, on a dark theme) until text in it reads at 4.5:1;
the accent is used for rules and bars, and for text only on the title slides,
where it is adjusted the same way.

On a dark paper (chalk, --dark) every rule that sets a text color also
states its background: a static checker such as Canvas's reads one rule at
a time and assumes white otherwise. Rules at the end of such a theme give
text inside boxes, tables and title slides its container's background, so
the stated backgrounds draw nothing new. A light theme needs neither.

Every text/background pair the theme uses is checked for at least 4.5:1
(WCAG AA for normal text). Nothing is written if a pair fails; the failing
pairs are listed. Output: <out>/<name>.css (default: the current directory;
--all writes to the skill's themes/ folder).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "theme_template.css"
PALETTES = HERE / "palettes.json"
FONTS = HERE / "_vendor" / "fonts" / "fonts.css"
THEMES = HERE.parent / "themes"

MIN_CONTRAST = 4.5
DARK_PAPER = 0.18  # relative luminance below which a paper counts as dark (as in make_notes)
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
# (text, background, where it appears)
PAIRS = [
    ("ink", "paper", "body text"),
    ("heading", "paper", "headings, bold text"),
    ("link", "paper", "links"),
    ("muted", "paper", "footer, page number"),
    ("code_ink", "code_bg", "code"),
    ("hl_comment", "code_bg", "code comments"),
    ("hl_keyword", "code_bg", "code keywords"),
    ("hl_string", "code_bg", "code strings"),
    ("hl_title", "code_bg", "code names"),
    ("hl_number", "code_bg", "code numbers"),
    ("hl_builtin", "code_bg", "code built-ins"),
    ("hl_addition", "code_bg", "diff additions"),
    ("hl_deletion", "code_bg", "diff deletions"),
    ("th_ink", "th_bg", "table header"),
    ("ink", "table_stripe", "table striped rows"),
    ("ink", "box_bg", "box text"),
    ("heading", "box_bg", "box title"),
    ("link", "box_bg", "links in a box"),
    ("code_ink", "box_code_bg", "code in a box"),
    ("ink", "chat_bg", "conversation turns"),
    ("code_ink", "chat_code_bg", "code in a conversation turn"),
    ("slot_ink", "paper", "screenshot placeholder"),
    ("lead_ink", "lead_bg", "title-slide headings"),
    ("lead_sub", "lead_bg", "title-slide text"),
    ("lead_accent", "lead_bg", "title-slide bold text, links"),
    ("lead_muted", "lead_bg", "title-slide footer"),
]
KEYS = sorted({k for a, b, _ in PAIRS for k in (a, b)} |
              {"accent", "box_bar", "code_border", "table_border", "slot_border"})
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def rgb(hexcolor: str) -> tuple[float, float, float]:
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(c: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, v)) * 255):02x}" for v in c)


def luminance(hexcolor: str) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in rgb(hexcolor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg: str, bg: str) -> float:
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """t of the way from a to b."""
    return to_hex(tuple(x + (y - x) * t for x, y in zip(rgb(a), rgb(b))))


def readable(color: str, bg: str, target: float = MIN_CONTRAST + 0.3) -> str:
    """color moved toward black or white, whichever reads better on bg, until it reaches target."""
    if contrast(color, bg) >= target:
        return color
    toward = "#000000" if luminance(bg) > 0.18 else "#ffffff"
    for i in range(1, 101):
        c = mix(color, toward, i / 100)
        if contrast(c, bg) >= target:
            return c
    return toward


def dark_enough_for_white(color: str) -> str:
    """color darkened until white text on it reaches 4.8:1."""
    for i in range(0, 101):
        c = mix(color, "#000000", i / 100)
        if contrast("#ffffff", c) >= MIN_CONTRAST + 0.3:
            return c
    return "#000000"


def derive(name: str, primary: str, accent: str, dark: bool, base: dict) -> dict:
    p = dict(base)
    paper = p["paper"]
    p["heading"] = p["link"] = readable(primary, paper)
    p["accent"] = accent
    p["box_bar"] = primary
    p["box_bg"] = mix(paper, primary, 0.07 if not dark else 0.12)
    p["box_code_bg"] = mix(p["box_bg"], primary, 0.08)
    p["chat_bg"] = mix(paper, primary, 0.06 if not dark else 0.1)
    p["chat_code_bg"] = mix(p["chat_bg"], primary, 0.08)
    p["slot_border"] = accent
    lead = dark_enough_for_white(primary) if not dark else mix(paper, "#000000", 0.35)
    p["lead_bg"] = p["th_bg"] = lead
    p["lead_accent"] = readable(accent, lead)
    p["lead_sub"] = readable(mix("#ffffff", lead, 0.18), lead)
    p["lead_muted"] = readable(mix("#ffffff", lead, 0.42), lead)
    p["title"] = name
    return p


def check(palette: dict) -> list[tuple[str, str, str, float]]:
    """[(text key, background key, where, ratio)] for every pair."""
    return [(a, b, where, contrast(palette[a], palette[b])) for a, b, where in PAIRS]


def selectors(prefix: str, *items: str) -> str:
    return ", ".join(f"{prefix} {item}" for item in items)


def background_fields(palette: dict) -> dict:
    """The template's {{on_paper}}, {{on_code}} and {{on_box}} (a background
    declaration after a text color) and {{dark_overrides}} (the container
    backgrounds of nested text); all empty on a light paper."""
    if luminance(palette["paper"]) >= DARK_PAPER:
        return {"on_paper": "", "on_code": "", "on_box": "", "dark_overrides": ""}
    c = {k: v.lower() for k, v in palette.items() if isinstance(v, str)}
    nested = HEADINGS + ("strong", "a")
    title = "> p:first-child > strong:first-child"
    rules = [
        ("dark paper: text nested in a container takes the container's background", None),
        (selectors("blockquote", *nested), c["box_bg"]),
        (selectors("section.chat blockquote", *nested, title), c["chat_bg"]),
        (selectors("section.slot blockquote", *nested, title), c["paper"]),
        (selectors("section.lead", "h4", "h5", "h6"), c["lead_bg"]),
        (selectors("th", "strong", "a"), c["th_bg"]),
        (selectors("tr:nth-child(even) td", "strong", "a"), c["table_stripe"]),
        ("blockquote code [class*='hljs-']", c["box_code_bg"] + " !important"),
        ("section.chat blockquote code [class*='hljs-']", c["chat_code_bg"] + " !important"),
    ]
    text = "".join(f"\n/* {sel} */" if bg is None else f"\n{sel} {{ background-color: {bg}; }}"
                   for sel, bg in rules)
    return {"on_paper": f" background-color: {c['paper']};", "on_code": f" background-color: {c['code_bg']};",
            "on_box": f" background-color: {c['box_bg']};", "dark_overrides": text}


# The cols classes: a block goes to column 2 when more blocks come before it
# than after it (the first half, and an odd middle block, stay in column 1).
# Blocks are the slide's children other than header, footer and the title.
COLS_CLASSES = ("cols", "cols-wide-left", "cols-wide-right")
COLS_BLOCK = ":not(header):not(footer):not(h1):not(h2)"
# cols-span: the block right after the title spans both columns; the rest split
COLS_SPAN_BLOCK = COLS_BLOCK + ":not(h1 + *):not(h2 + *)"
COLS_MAX_BLOCKS = 12  # blocks per slide that split in half; more stay in column 1


def cols_split() -> str:
    """The template's {{cols_split}}: the selectors of the column-2 blocks,
    the k-th block among the last k - 1 blocks, for k = 2..COLS_MAX_BLOCKS."""
    return ",\n".join(f"section.{c} > :nth-child({k} of {COLS_BLOCK})"
                       f":nth-last-child(-n+{k - 1} of {COLS_BLOCK})"
                       for c in COLS_CLASSES for k in range(2, COLS_MAX_BLOCKS + 1))


def cols_span_split() -> str:
    """The template's {{cols_span_split}}: as cols_split, for cols-span's
    blocks after the spanning one."""
    return ",\n".join(f"section.cols-span > :nth-child({k} of {COLS_SPAN_BLOCK})"
                       f":nth-last-child(-n+{k - 1} of {COLS_SPAN_BLOCK})"
                       for k in range(2, COLS_MAX_BLOCKS + 1))


def render(name: str, palette: dict) -> str:
    missing = [k for k in KEYS if k not in palette]
    if missing:
        sys.exit(f"palette {name!r} lacks: {', '.join(missing)}")
    bad = [k for k in KEYS if not HEX.match(palette[k])]
    if bad:
        sys.exit(f"palette {name!r}: not #rrggbb: {', '.join(f'{k}={palette[k]}' for k in bad)}")
    css = TEMPLATE.read_text(encoding="utf-8")
    fields = dict(palette, name=name, title=palette.get("title", name),
                  fonts=FONTS.read_text(encoding="utf-8").strip(), cols_split=cols_split(),
                  cols_span_block=COLS_SPAN_BLOCK, cols_span_split=cols_span_split(),
                  **background_fields(palette))
    out = re.sub(r"\{\{(\w+)\}\}", lambda m: fields[m.group(1)].lower()
                 if HEX.match(str(fields[m.group(1)])) else str(fields[m.group(1)]), css)
    left = re.findall(r"\{\{\w+\}\}", out)
    if left:
        sys.exit(f"template placeholders without a palette value: {sorted(set(left))}")
    return out


def write(name: str, palette: dict, out_dir: Path, report: bool) -> bool:
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        sys.exit(f"theme name {name!r}: use lowercase letters, digits and hyphens")
    results = check(palette)
    fails = [r for r in results if r[3] < MIN_CONTRAST]
    if report or fails:
        print(f"{name}:")
        for a, b, where, ratio in results:
            flag = "FAIL" if ratio < MIN_CONTRAST else "ok  "
            print(f"  {flag} {ratio:5.2f}:1  {a} {palette[a]} on {b} {palette[b]}  ({where})")
    if fails:
        print(f"{name}: {len(fails)} pair(s) below {MIN_CONTRAST}:1; nothing written", file=sys.stderr)
        return False
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.css"
    path.write_text(render(name, palette), encoding="utf-8")
    print(f"wrote {path} (lowest contrast {min(r[3] for r in results):.2f}:1)")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--palette", help="built-in palette name (see palettes.json)")
    src.add_argument("--palette-file", type=Path, help="JSON file with one palette (all keys)")
    src.add_argument("--primary", help="main color, #rrggbb (with --name and --accent)")
    src.add_argument("--all", action="store_true", help="rebuild every built-in theme into themes/")
    ap.add_argument("--name", help="theme name for --primary or --palette-file")
    ap.add_argument("--accent", help="accent color, #rrggbb, for rules and bars")
    ap.add_argument("--dark", action="store_true", help="dark paper (start from the chalk palette)")
    ap.add_argument("--title", help="display name written into the CSS comment")
    ap.add_argument("--out", type=Path, default=Path.cwd(), help="output folder")
    ap.add_argument("--report", action="store_true", help="print every checked pair")
    args = ap.parse_args()

    builtins = json.loads(PALETTES.read_text(encoding="utf-8"))
    if args.all:
        ok = all([write(n, p, THEMES, args.report) for n, p in builtins.items()])
        return 0 if ok else 1
    if args.palette:
        if args.palette not in builtins:
            sys.exit(f"unknown palette {args.palette!r}; built-in: {', '.join(builtins)}")
        return 0 if write(args.palette, builtins[args.palette], args.out, args.report) else 1
    if args.palette_file:
        palette = json.loads(args.palette_file.read_text(encoding="utf-8"))
        name = args.name or args.palette_file.stem
        return 0 if write(name, palette, args.out, args.report) else 1
    if not (args.name and args.accent):
        sys.exit("--primary needs --name and --accent")
    for c in (args.primary, args.accent):
        if not HEX.match(c):
            sys.exit(f"{c!r} is not a #rrggbb color")
    base = builtins["chalk" if args.dark else "classic"]
    palette = derive(args.title or args.name, args.primary.lower(), args.accent.lower(), args.dark, base)
    return 0 if write(args.name, palette, args.out, args.report) else 1


if __name__ == "__main__":
    sys.exit(main())
