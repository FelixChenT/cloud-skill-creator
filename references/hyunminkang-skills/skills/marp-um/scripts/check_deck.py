#!/usr/bin/env python3
"""Check a Marp deck before it is built, and estimate which slides overflow.

Usage:
  python3 check_deck.py DECK.md [--theme NAME|THEME.css] [--json]

Reads the deck and never changes it. Errors (exit code 1):
  * the theme is neither a built-in theme (themes/*.css), nor a <name>.css
    beside the deck, nor a CSS file given with --theme;
  * a local image does not exist: a Markdown image (its alt text may hold
    balanced brackets, as in "x on [0, 1]"), or a CSS url(...) in a
    directive such as _backgroundImage or in a <style> block.
Warnings:
  * no front matter (the build then uses its defaults);
  * a code fence without a language label;
  * an image without alt text once Marp's keywords (bg, right:40%, fit,
    w:600, filters, ...) are taken out;
  * an odd number of $ or $$ on a slide, outside code: a formula that does
    not close, or a dollar sign that needs a backslash (\\$);
  * math written with \\( \\) or \\[ \\] anywhere outside code, comments
    included: Marp slides render only $ and $$ (write $...$ and $$...$$, in
    the slides and in the notes alike);
  * slides whose estimated height exceeds the slide (report only).
Also listed: every <!-- unverified: ... --> and <!-- retyped: ... -->
marker with its slide, every instructor note that says "kept as in the
source" (an apparent source error a faithful conversion kept, for the
hand-over), and the number of comments of each kind, grouped:
callouts, which go to the instructor notes (note, with its alias
instructor; timing, ask, answer, pitfall, background); markers, which the
build, the notes and the review page read (unverified, retyped,
notes-skip); Marp directives; and plain comments, which reach no output.

The overflow estimate is a line-count heuristic, not a rendering: about
630px of content fit under the 27px theme text. Headings (and the lines a
long heading wraps onto), text lines (their visible text, each formula as
its readable text, wrapped at about 100 characters across the full width,
95% of it inside a box), code blocks and lines, tables, rows and the lines
a wide row wraps onto, boxes, display formulas and their rows, and images
each add a height, with weights fitted to measured slides. A display row
with a fraction, a large operator with limits or a binomial counts as a tall
row, a display formula inside a box adds a little, and a text line with an
inline fraction is a little taller. A ![bg] image takes no height, and with
left:N% or right:N% (50% when no size is given) the text column narrows to
(100 - N)%. A > box counts once plus its lines. An inline image counts its
displayed height: h: as given; else w: (or the image's own width), at most
the column, times the aspect ratio read from the PNG, GIF, JPEG, WebP or
SVG file; images on one line count once, the tallest; a picture in a table
cell makes its row that tall. A slide whose <style scoped> sets a section
font size in px is scaled by it. build_deck.py measures the real heights in
a headless browser when one is installed, as the review page does.

--json prints the whole report as JSON (slides, size, errors, warnings,
unverified, retyped, kept, comments, overflow with every slide's estimate). Slides are numbered
from 1.

As a module: check_deck(md, deck_dir, theme=None) -> report dict.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
from a11y_math import tex_plain  # noqa: E402

THEMES = HERE.parent / "themes"
DEFAULT_THEME = "umich"
FRONT_MATTER = re.compile(r"\A---[ \t]*\n((?:.*?\n)?)---[ \t]*(?:\n|\Z)", re.DOTALL)
THEMATIC_BREAK = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
NOT_PARAGRAPH = re.compile(r"^\s*(#|>|\||<|[-*+][ \t]|\d{1,9}[.)][ \t])")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t#]*$")
COMMENT_MARK = re.compile(r"<!--(?:-?>)?|-->")
CALLOUT = re.compile(r"^\s*(note|instructor|timing|ask|answer|pitfall|background|unverified)\s*:\s*",
                     re.IGNORECASE)
# Markers: read by the build, the notes and the review page, never shown on a slide.
RETYPED = re.compile(r"^\s*retyped\s*:\s*", re.IGNORECASE)
# The first line of an output placeholder that fill_outputs.py fills.
PLACEHOLDER = re.compile(r"^\[output: run (snippets/[^\]\s]+)\]\s*$", re.MULTILINE)
NOTES_SKIP = re.compile(r"^\s*notes-skip\s*$", re.IGNORECASE)
KEPT = re.compile(r"kept as in the source", re.IGNORECASE)
# \( ... \) or \[ ... \] after an even run of backslashes (\\[4pt] is a row
# break with spacing, not a delimiter); MathJax's other delimiters.
OTHER_MATH = re.compile(r"(?<!\\)(?:\\\\)*\\(\(|\[)")
INLINE_CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1", re.DOTALL)
KINDS = ("note", "timing", "ask", "answer", "pitfall", "background", "unverified", "retyped",
         "notes-skip", "directive", "plain")
CALLOUT_KINDS = ("note", "timing", "ask", "answer", "pitfall", "background")
MARKER_KINDS = ("unverified", "retyped", "notes-skip")
# Marp image keywords: everything else in the brackets is alt text.
IMAGE_KEYWORD = re.compile(
    r"^(?:bg|contain|cover|fit|auto|vertical|left|right|(?:left|right):\d+(?:\.\d+)?%"
    r"|\d+(?:\.\d+)?%|(?:w|h|width|height):\S+|(?:blur|brightness|contrast|drop-shadow|grayscale"
    r"|hue-rotate|invert|opacity|saturate|sepia)(?::\S+)?)$", re.IGNORECASE)
SPLIT = re.compile(r"(?:^|\s)(left|right)(?::(\d+(?:\.\d+)?)%)?(?=\s|$)", re.IGNORECASE)
STYLE_FONT = re.compile(r"section\s*\{[^}]*?font-size\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)

# Overflow heuristic (px at the themes' 27px text, 1280x720 slide). The weights
# were fitted to the content heights of about 1,150 lecture and test slides
# measured in headless Chrome (umich theme), by least squares: mean absolute
# error about 15px (about 27px on slides with display math).
BUDGET = 630          # 720 minus the 42px + 48px vertical padding
BASE_FONT = 27
CHARS_PER_LINE = 100  # of visible text, across the full 1156px text column
COLUMN_PX = 1156
NARROW = 836 / 1156   # the text column of a 4:3 slide
IMAGE_DEFAULT = 200
# px per feature counted by features()
WEIGHTS = {
    "slide": 50, "h1": 85, "h2": 50, "h3": 52, "heading_lines": 23, "text_lines": 41,
    "tall_text_lines": 6, "paragraphs": 15, "code_blocks": 35, "code_lines": 23, "tables": 21,
    "table_rows": 42, "table_row_lines": 25, "boxes": 38, "math_blocks": 44, "math_rows": 23,
    "math_tall_rows": 46, "boxed_math": 4, "image_px": 1.0,
}
# A heading's text is this many times the body text's width per character
# (font size and bold), so it wraps sooner.
HEADING_SCALE = {1: 1.7, 2: 1.43, 3: 1.2}
BOX_WIDTH = 0.95      # a box's text column, of the slide's
TABLE_WIDTH = 0.9     # a table row's text, of the slide's (cell padding)
# Inline formulas ($...$, not $$) and the constructs that make a formula
# taller than a line of text (inline) or than a plain row (display).
INLINE_MATH = re.compile(r"(?<![\\$])\$(?!\$)((?:\\.|[^$\\])+)\$")
TALL_INLINE = re.compile(r"\\(?:d?frac|cfrac|binom|dbinom|begin\{[pbvBV]?matrix\}|begin\{cases\}"
                         r"|overset|underset|stackrel|displaystyle)(?![a-zA-Z])")
TALL_DISPLAY = re.compile(r"\\(?:d?frac|cfrac|binom|dbinom|sum|prod|coprod|int|iint|oint|bigcup|bigcap"
                          r"|lim|underbrace|overbrace|underset|overset|stackrel)(?![a-zA-Z])"
                          r"|\\(?:max|min|sup|inf|argmax|argmin)\s*_")


# ---------------------------------------------------------------------------
# Slides


def front_matter(md: str) -> tuple[dict | None, str]:
    """({key: value} or None when absent, the body after it)."""
    m = FRONT_MATTER.match(md)
    if not m:
        return None, md
    fields = {}
    for line in m.group(1).split("\n"):
        kv = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$", line)
        if kv:
            fields[kv.group(1)] = kv.group(2).strip("\"'")
    return fields, md[m.end():]


def split_slides(body: str, heading_divider: int | None = None) -> list[str]:
    """The deck body cut at its slide breaks: --- (or *** / ___) lines outside
    code and comments, except a --- under a paragraph line (a setext
    heading), and before headings when headingDivider is set."""
    slides: list[list[str]] = [[]]
    in_comment = False
    previous = ""
    for code, piece in engine.code_split(body):
        for line in piece.split("\n"):
            starts_in_comment = in_comment
            if not code:
                for m in COMMENT_MARK.finditer(line):
                    in_comment = m.group(0) == "<!--" or (in_comment and m.group(0) != "-->")
            top = not code and not starts_in_comment
            setext = line.strip().startswith("-") and previous.strip() and not NOT_PARAGRAPH.match(previous)
            heading = HEADING.match(line) if top else None
            if top and THEMATIC_BREAK.match(line) and not setext:
                slides.append([])
                previous = ""
                continue
            if heading and heading_divider and len(heading.group(1)) <= heading_divider and \
                    any(ln.strip() and not re.fullmatch(r"\s*<!--.*-->\s*", ln) for ln in slides[-1]):
                slides.append([])
            slides[-1].append(line)
            # a line that ends a comment is no paragraph text once comments are stripped
            previous = "" if code else "<" if starts_in_comment else line
    return ["\n".join(s) for s in slides]


def comments(slide: str) -> list[str]:
    """The bodies of the slide's HTML comments outside code."""
    found = []
    for code, piece in engine.code_split(slide):
        if not code:
            found += [piece[a + 4:b - 3] for kind, a, b in engine.inline_parts(piece)
                      if kind == "comment" and piece.startswith("-->", b - 3)]
    return found


def comment_kind(body: str) -> str:
    """One of KINDS: a callout (note, with its alias instructor, timing, ask,
    answer, pitfall, background), a marker (unverified, retyped, notes-skip), a
    Marp directive, or a plain comment (which reaches no output)."""
    m = CALLOUT.match(body)
    if m:
        kind = m.group(1).lower()
        return "note" if kind == "instructor" else kind
    if RETYPED.match(body):
        return "retyped"
    if NOTES_SKIP.match(body):
        return "notes-skip"
    return "directive" if engine.directive_body(body) is not None else "plain"


CLOSER = {"\\(": "\\)", "\\[": "\\]"}


def other_math(text: str) -> set[str]:
    """The MathJax delimiters other than $ and $$ that text opens and closes
    (\\( with \\), \\[ with \\]), as a set of openers."""
    found = set()
    opens = {m.group(1) for m in OTHER_MATH.finditer(text)}
    closes = {m.group(1) for m in re.finditer(r"(?<!\\)(?:\\\\)*\\(\)|\])", text)}
    if "(" in opens and ")" in closes:
        found.add("\\(")
    if "[" in opens and "]" in closes:
        found.add("\\[")
    return found


def text_outside_code(slide: str) -> str:
    """The slide's text with fenced, indented and inline code removed."""
    out = []
    for code, piece in engine.code_split(slide):
        if not code:
            out += [piece[a:b] for kind, a, b in engine.inline_parts(piece) if kind == "text"]
    return "\n".join(out)


def images(slide: str) -> list[tuple[str, str]]:
    """(alt, target) of each Markdown image outside code."""
    found: list[tuple[str, str]] = []

    def collect(m: re.Match) -> str:
        found.append((m.group(1)[2:m.group(1).rindex("]")], m.group(2).strip("<>")))
        return m.group(0)

    engine.map_images(slide, collect)
    return found


def missing_images(text: str, deck_dir: Path, where: str) -> list[str]:
    """An error for each local image of text (comments already stripped) that
    does not exist: Markdown images and CSS url(...) targets alike."""
    errors = []
    for target in dict.fromkeys(engine.image_refs(text)):
        path = engine.local_image(target, deck_dir)
        if path is not None and not path.is_file():
            errors.append(f"{where}: image not found: {target}")
    return errors


def fence_label(code: str) -> str | None:
    """The language label of a fenced code block ("" for none), None for indented code."""
    m = engine.FENCE.match(code.split("\n", 1)[0])
    return m.group(2).strip() if m else None


def alt_text(alt: str) -> str:
    return " ".join(word for word in alt.split() if not IMAGE_KEYWORD.match(word))


# ---------------------------------------------------------------------------
# Overflow


def image_size(path: Path | None) -> tuple[float, float] | None:
    """(width, height) in px of a PNG, GIF, JPEG, WebP or SVG file, else None."""
    try:
        data = path.read_bytes() if path else b""
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    if data[:2] == b"\xff\xd8":
        return jpeg_size(data)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X":
            return (int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1)
        if chunk == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
        return None
    if path and path.suffix.lower() == ".svg":
        return svg_size(data[:4096].decode("utf-8", "replace"))
    return None


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a JPEG's first start-of-frame marker."""
    at = 2
    while at + 9 < len(data):
        if data[at] != 0xFF:
            return None
        marker = data[at + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            at += 2
            continue
        length = struct.unpack(">H", data[at + 2:at + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", data[at + 5:at + 9])
            return (w, h)
        at += 2 + length
    return None


def svg_size(head: str) -> tuple[float, float] | None:
    """(width, height) of an SVG from its width/height attributes (px or
    unitless), else its viewBox."""
    tag = re.search(r"<svg\b[^>]*>", head, re.IGNORECASE)
    if not tag:
        return None

    def attr(name: str) -> float | None:
        m = re.search(r'\s%s\s*=\s*["\']\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*["\']' % name, tag.group(0))
        return float(m.group(1)) if m else None

    w, h = attr("width"), attr("height")
    if w and h:
        return (w, h)
    box = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', tag.group(0))
    return (float(box.group(1)), float(box.group(2))) if box else None


def px(alt: str, keys: tuple[str, ...]) -> float | None:
    m = re.search(r"(?:^|\s)(?:%s):(\d+(?:\.\d+)?)(?:px)?(?=\s|$)" % "|".join(keys), alt)
    return float(m.group(1)) if m else None


def image_height(alt: str, path: Path | None, column: float) -> float:
    """Displayed height of an inline image. h: is kept as given (Marp sets the
    height; the width shrinks to fit). Otherwise the width is w: or the
    image's own width, at most the column (the themes cap images at
    max-width: 100%), times the image's aspect ratio; 200px when the image's
    size is unknown (w: alone then gives a square at most 200px tall)."""
    h, w = px(alt, ("h", "height")), px(alt, ("w", "width"))
    if h:
        return h
    size = image_size(path)
    if not size or not size[0]:
        return min(IMAGE_DEFAULT, w) if w else IMAGE_DEFAULT
    width = min(w or size[0], column)
    return width * size[1] / size[0]


def line_images(text: str, deck_dir: Path, column: float) -> float:
    """The height the inline images of one line take: images on one line sit
    side by side, so the tallest counts (backgrounds take none)."""
    heights = [image_height(alt, engine.local_image(target, deck_dir), column)
               for alt, target in images(text) if alt.split()[:1] != ["bg"]]
    return max(heights, default=0.0)


def visible(text: str) -> str:
    """Roughly the text a line shows: link targets, markup and image syntax
    removed, and each formula as its readable text."""
    text = engine.MD_IMAGE.sub("", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\$([^$]+)\$", lambda m: tex_plain(m.group(1)), text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+|[*`]", "", text)


def tall_inline(text: str) -> bool:
    """Whether an inline formula of the line is taller than the text: a
    fraction, a binomial, a stacked sum or a matrix."""
    return any(TALL_INLINE.search(m.group(1)) for m in INLINE_MATH.finditer(text))


def math_rows(tex: str) -> tuple[int, int]:
    """(rows, tall rows) of a display formula: rows split at \\\\, tall rows
    hold a fraction, a large operator with limits, a binomial or the like."""
    rows = [r for r in re.split(r"\\\\(?:\[[^\]]*\])?", tex)
            if r.strip() and not re.fullmatch(r"\s*\\(?:begin|end)\{[^}]*\}(?:\{[^}]*\})?\s*", r)]
    rows = rows or [tex]
    return len(rows), sum(1 for r in rows if TALL_DISPLAY.search(r))


def features(slide: str, deck_dir: Path, wide: bool = True) -> dict:
    """What one slide (comments removed) holds, counted for the estimate."""
    f = dict.fromkeys(WEIGHTS, 0.0)
    f["slide"] = 1.0  # margins around the content
    column = 1.0
    for alt, _ in images(slide):
        split = SPLIT.search(alt) if alt.split()[:1] == ["bg"] else None
        if split:
            column = min(column, 1 - float(split.group(2) or 50) / 100)
    width = column * (1.0 if wide else NARROW)
    previous = "blank"  # the kind of the line above
    in_html = False
    math: list[str] | None = None  # the lines of an open display formula

    def close_math(lines: list[str], boxed: bool) -> None:
        rows, tall = math_rows("\n".join(lines).replace("$$", " "))
        f["math_blocks"] += 1
        f["math_rows"] += rows
        f["math_tall_rows"] += tall
        if boxed:
            f["boxed_math"] += 1

    math_boxed = False
    for code, piece in engine.code_split(slide):
        if code:
            lines = piece.rstrip("\n").split("\n")
            fenced = bool(engine.FENCE.match(lines[0]))
            f["code_blocks"] += 1
            f["code_lines"] += len(lines) - (2 if fenced and len(lines) > 1 else 1 if fenced else 0)
            previous = "code"
            continue
        for raw in piece.split("\n"):
            boxed = raw.lstrip().startswith(">")
            text = re.sub(r"^(\s*>\s?)+", "", raw).strip() if boxed else raw.strip()
            if boxed and previous != "box":
                f["boxes"] += 1
            if in_html:
                in_html = not re.search(r"</style>|-->", text, re.IGNORECASE)
                continue
            if math is not None:
                math.append(text)
                if text.endswith("$$"):
                    close_math(math, math_boxed)
                    math = None
                continue
            kind = "box" if boxed else "text"
            if not text:
                kind = "box" if boxed else "blank"
            elif text.startswith("$$"):
                if len(text) > 3 and text.endswith("$$"):
                    close_math([text], boxed)
                else:
                    math, math_boxed = [text], boxed
            elif text.startswith(("<style", "<!--")):
                in_html = not re.search(r"</style>|-->", text, re.IGNORECASE)
            elif text.startswith("<"):
                pass
            elif HEADING.match(text):
                level = min(3, len(HEADING.match(text).group(1)))
                f["h1" if level == 1 else "h2" if level == 2 else "h3"] += 1
                title = visible(HEADING.match(text).group(2))
                f["heading_lines"] += int(len(title) * HEADING_SCALE[level] // (CHARS_PER_LINE * width))
            elif text.startswith("![") and images(text) and not visible(text).strip():
                f["image_px"] += line_images(text, deck_dir, COLUMN_PX * width)
            elif text.startswith("|"):
                if previous != "table":
                    f["tables"] += 1
                if not re.fullmatch(r"[|:\-\s]+", text):  # the separator row takes no height
                    f["table_rows"] += 1
                    # cells wrap when the row's visible text (each formula as
                    # its readable text, not its TeX) is wider than the slide
                    cells = [c for c in re.split(r"(?<!\\)\|", text.strip().strip("|"))]
                    shown = sum(len(visible(c).strip()) for c in cells)
                    f["table_row_lines"] += int(shown // (CHARS_PER_LINE * width * TABLE_WIDTH))
                    # a picture in a cell makes the row as tall as the picture
                    cells = max(1, len(cells))
                    f["image_px"] += line_images(text, deck_dir, COLUMN_PX * width / cells)
                kind = "table" if not boxed else kind
            else:
                if previous in ("blank", "code", "table"):
                    f["paragraphs"] += 1
                chars = CHARS_PER_LINE * width * (BOX_WIDTH if boxed else 1.0)
                f["text_lines"] += max(1, int(len(visible(text)) // chars) + 1)
                if tall_inline(text):
                    f["tall_text_lines"] += 1
                f["image_px"] += line_images(text, deck_dir, COLUMN_PX * width)
            previous = kind
    if math is not None:  # a formula that never closes still takes room
        close_math(math, math_boxed)
    return f


def estimate(slide: str, deck_dir: Path, wide: bool = True) -> float:
    """Estimated content height in px of one slide (comments already removed);
    a <style scoped> section font size in px scales it."""
    f = features(slide, deck_dir, wide)
    height = sum(WEIGHTS[k] * v for k, v in f.items())
    style = re.search(r"<style\s+scoped[^>]*>(.*?)</style>", slide, re.DOTALL | re.IGNORECASE)
    font = STYLE_FONT.search(style.group(1)) if style else None
    return height * (float(font.group(1)) / BASE_FONT if font else 1.0)


def first_heading(slide: str) -> str:
    for line in slide.split("\n"):
        m = HEADING.match(line.strip())
        if m:
            return m.group(2).strip()
    return "(no heading)"


# ---------------------------------------------------------------------------
# The report


def known_themes() -> dict[str, Path]:
    found = {}
    for path in sorted(THEMES.glob("*.css")):
        m = re.search(r"@theme\s+([^\s*]+)", path.read_text(encoding="utf-8")[:2000])
        if m:
            found[m.group(1)] = path
    return found


def resolve_theme(name: str | None, given: str | None,
                  deck_dir: Path) -> tuple[str | None, Path | None, str | None]:
    """(theme name, CSS file, error)."""
    if given and given.lower().endswith(".css"):
        path = Path(given)
        if not path.is_file():
            return None, None, f"theme file not found: {given}"
        m = re.search(r"@theme\s+([^\s*]+)", path.read_text(encoding="utf-8")[:2000])
        if not m:
            return None, None, f"{given} has no '/* @theme name */' comment"
        return m.group(1), path, None
    name = given or name or DEFAULT_THEME
    themes = known_themes()
    if name in themes:
        return name, themes[name], None
    beside = deck_dir / f"{name}.css"
    if beside.is_file():
        return name, beside, None
    return name, None, (f"unknown theme '{name}': built-in themes are {', '.join(themes)}; "
                        f"for another theme, put {name}.css beside the deck or pass --theme FILE.css")


def check_deck(md: str, deck_dir: Path, theme: str | None = None) -> dict:
    """The full report for the deck text md, whose images are relative to deck_dir."""
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    fields, body = front_matter(md)
    has_front_matter = fields is not None
    errors: list[str] = []
    warnings: list[str] = []
    if not has_front_matter:
        warnings.append("no front matter (--- ... --- at the top): the build uses its defaults "
                        f"(theme {DEFAULT_THEME}, MathJax)")
    fields = fields or {}
    name, css, error = resolve_theme(fields.get("theme"), theme, deck_dir)
    if error:
        errors.append(error)
    divider = fields.get("headingDivider", "")
    slides = split_slides(body, int(divider) if divider.isdigit() else None)
    wide = fields.get("size", "16:9").strip() != "4:3"
    errors += missing_images(md[:len(md) - len(body)], deck_dir, "front matter")

    counts = dict.fromkeys(KINDS, 0)
    unverified = []
    retyped = []
    kept = []
    overflow = []
    for number, slide in enumerate(slides, 1):
        where = f"slide {number}"
        delimiters = other_math(text_outside_code(engine.strip_comments(slide)))
        for comment in comments(slide):
            kind = comment_kind(comment)
            counts[kind] += 1
            if kind == "unverified":
                unverified.append({"slide": number, "reason": CALLOUT.sub("", comment, count=1).strip()})
            elif kind == "retyped":
                retyped.append({"slide": number, "source": RETYPED.sub("", comment, count=1).strip()})
            elif kind == "note" and KEPT.search(comment):
                kept.append({"slide": number, "note": " ".join(CALLOUT.sub("", comment, count=1).split())})
            if kind != "directive":
                delimiters |= other_math(INLINE_CODE_SPAN.sub("", comment))
        if delimiters:
            pairs = " and ".join(f"{d} {CLOSER[d]}" for d in sorted(delimiters))
            warnings.append(f"{where}: math written with {pairs}: Marp slides render only $ and $$; "
                            "write $...$ (inline) or $$...$$ (display), in notes too")
        unlabeled = sum(1 for code, piece in engine.code_split(slide) if code and fence_label(piece) == "")
        if unlabeled:
            warnings.append(f"{where}: {unlabeled} code fence(s) without a language label "
                            "(```r, ```py, ```cpp, ```text, ...)")
        shown = engine.strip_comments(slide)
        for alt, target in images(shown):
            if not alt_text(alt):
                warnings.append(f"{where}: image without alt text: {target}")
        errors += missing_images(shown, deck_dir, where)
        text = text_outside_code(shown).replace("\\\\", "").replace("\\$", "")
        if text.count("$$") % 2:
            warnings.append(f"{where}: odd number of $$ (a display formula that does not close?)")
        singles = text.replace("$$", "").count("$")
        if singles % 2:
            warnings.append(f"{where}: odd number of $ ({singles}): a formula that does not close, "
                            "or a dollar sign to write as \\$")
        height = round(estimate(shown, deck_dir, wide))
        overflow.append({"slide": number, "heading": first_heading(shown), "estimate": height,
                         "budget": BUDGET, "over": height > BUDGET})
    for o in overflow:
        if o["over"]:
            warnings.append(f"slide {o['slide']}: may overflow (~{o['estimate']}px of {BUDGET}px) "
                            f"\"{o['heading'][:60]}\": consider splitting it")
    return {
        "slides": len(slides),
        "front_matter": has_front_matter,
        "theme": {"name": name, "file": str(css) if css else None},
        "errors": errors,
        "warnings": warnings,
        "unverified": unverified,
        "retyped": retyped,
        "kept": kept,
        "size": "16:9" if wide else "4:3",
        "comments": counts,
        "overflow": overflow,
    }


def unverified_outputs(md: str, deck_dir: Path) -> dict:
    """The deck's unverified output, for the hand-over: {"slides": numbers of
    the slides with an unverified marker or an output placeholder,
    "snippets": the snippets the placeholders name, "orphans": files in
    snippets/ that no placeholder names (fill_outputs.py never runs them;
    they are not unverified output), "missing": named snippets that do not
    exist, "line": one sentence listing the slides, to copy as is}."""
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    fields, body = front_matter(md)
    divider = (fields or {}).get("headingDivider", "")
    slides, named = set(), []
    for number, slide in enumerate(split_slides(body, int(divider) if divider.isdigit() else None), 1):
        if any(comment_kind(c) == "unverified" for c in comments(slide)):
            slides.add(number)
        for code, piece in engine.code_split(slide):
            found = PLACEHOLDER.findall(piece) if code else []
            if found:
                slides.add(number)
                named += found
    named = sorted(set(named))
    folder = deck_dir / "snippets"
    present = sorted(p.relative_to(deck_dir).as_posix() for p in folder.rglob("*")
                     if p.is_file() and not any(part.startswith(".") or part == "__pycache__"
                                                for part in p.relative_to(folder).parts)) \
        if folder.is_dir() else []
    numbers = sorted(slides)
    if numbers:
        which = (f"slide {numbers[0]}" if len(numbers) == 1
                 else "slides " + ", ".join(str(n) for n in numbers))
        line = (f"Unverified output: {which}" + (f" ({', '.join(named)})" if named else "")
                + ": run fill_outputs.py, then rebuild.")
    else:
        line = "Unverified output: none."
    return {"slides": numbers, "snippets": named,
            "orphans": [p for p in present if p not in named],
            "missing": [p for p in named if p not in present], "line": line}


def comment_summary(counts: dict) -> str:
    """The comment counts in one line, grouped: callouts (instructor notes),
    markers (read by the build), directives, and plain comments."""
    def group(kinds):
        return ", ".join(f"{k} {counts[k]}" for k in kinds if counts.get(k))
    parts = []
    if group(CALLOUT_KINDS):
        parts.append(f"callouts ({group(CALLOUT_KINDS)})")
    if group(MARKER_KINDS):
        parts.append(f"markers ({group(MARKER_KINDS)})")
    if counts.get("directive"):
        parts.append(f"directives {counts['directive']}")
    if counts.get("plain"):
        parts.append(f"plain {counts['plain']} (reach no output)")
    return "; ".join(parts) or "none"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--theme", help="theme name or CSS file (default: the deck's theme:, else umich)")
    ap.add_argument("--json", action="store_true", help="print the whole report as JSON")
    a = ap.parse_args()
    if not a.deck.is_file():
        print(f"check_deck: {a.deck} not found", file=sys.stderr)
        return 1
    report = check_deck(a.deck.read_text(encoding="utf-8"), a.deck.resolve().parent, a.theme)
    if a.json:
        print(json.dumps({"deck": str(a.deck), **report}, indent=2, ensure_ascii=False))
    else:
        print(f"{a.deck}: {report['slides']} slides, theme {report['theme']['name']}, "
              f"{len(report['errors'])} error(s), {len(report['warnings'])} warning(s)")
        for e in report["errors"]:
            print(f"  error: {e}")
        for w in report["warnings"]:
            print(f"  warning: {w}")
        for u in report["unverified"]:
            print(f"  unverified output, slide {u['slide']}: {u['reason']}")
        for r in report["retyped"]:
            print(f"  retyped from the source, slide {r['slide']}: {r['source']}")
        print("  comments: " + comment_summary(report["comments"]))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
