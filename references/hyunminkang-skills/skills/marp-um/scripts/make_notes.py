#!/usr/bin/env python3
"""Write the student or instructor notes of a Marp deck: one accessible HTML page.

Usage:
  python3 make_notes.py DECK.md --out OUT.html --edition student|instructor
                        --theme themes/umich.css [--offline]

The deck is the only source; it is never modified. Two editions come from it:

  student     every comment is left out, instructor callouts included
  instructor  the same notes plus the instructor callouts, each labelled by
              kind, where the deck has them; not for students

Instructor callouts are comments of these kinds (several lines and Markdown
allowed): note: (or instructor:) "Instructor note", timing: "Timing", ask:
"Ask the class", answer: "Expected answer", pitfall: "Common pitfall",
background: "Background", unverified: "Unverified output". A callout on its
own between paragraphs stays where it is; one inside a list, table or block
quote moves to the end of its slide. Every other comment, every Marp
directive and every <style> block reaches no edition. A slide holding
<!-- notes-skip --> (an intermediate step of a reveal) is left out.

Each slide becomes a <section> with a heading; a slide without one gets a
heading "Slide N" that only screen readers announce. The first slide, when it
is a lead slide (<!-- _class: lead -->), becomes the page header; every
other lead slide starts a part, under which the slide titles move one level
down. Background images (![bg right:40% fit](...)) become figures at the end
of their slide; Marp's image keywords (bg, fit, w:600, sepia, ...) leave the
alt text. Images are embedded as data URIs; a missing local image is an error.

Math: every $...$ and $$...$$ (and \\(...\\) and \\[...\\], which the notes
render too, though decks should use $ and $$ only) outside code is kept out
of Python-Markdown's reach (which would take \\( for an escaped parenthesis
and drop the backslash) and put back HTML-escaped, so no backslash or underscore is lost. The
build then checks that the TeX in the page equals the deck's, span for span,
and fails otherwise. MathJax (tex-mml-chtml, with assistive MathML) comes from
the jsDelivr CDN when the page is opened; --offline embeds the vendored
MathJax 3.2.2 (SVG output) instead, about 2.3 MB.

Code is colored with highlight.js and the theme's code colors: at build time
when node is on PATH (no script in the page), otherwise by the vendored
highlight.js inlined into the page, when it is opened. The theme's fonts and
palette style the page (single column, about 46em wide); on a dark theme
every rule that sets a text color states its background too, as the theme
does. A table's caption and label give each formula of its slide title as
readable text (a11y_tables.heading_text), as on the slides.

As a module: build_notes(md_path, theme_path, out_path, edition, offline=False)
writes the page and returns a summary; check_math(md_path, html_text, edition)
lists math mismatches; count_callouts(html_text) counts instructor callouts.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import shutil
import subprocess
import sys
import textwrap
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "_vendor"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(VENDOR))  # the vendored Markdown and PyYAML win over installed ones

import markdown  # noqa: E402
import yaml  # noqa: E402
from markdown.extensions.sane_lists import SaneListExtension  # noqa: E402
from markdown.extensions.tables import TableExtension  # noqa: E402

import a11y_tables  # noqa: E402
import engine  # noqa: E402
import make_theme  # noqa: E402

EDITIONS = ("student", "instructor")
LABELS = {
    "note": "Instructor note",
    "timing": "Timing",
    "ask": "Ask the class",
    "answer": "Expected answer",
    "pitfall": "Common pitfall",
    "background": "Background",
    "unverified": "Unverified output",
}
ALIASES = {"instructor": "note"}
CALLOUT = re.compile(r"\s*(" + "|".join(list(LABELS) + list(ALIASES)) + r")\s*:(.*)\Z", re.S | re.I)
CALLOUT_CLASS = "mu-callout"  # count_callouts() counts elements with this class
NOTES_SKIP = "notes-skip"

# Placeholders that Python-Markdown passes through untouched. The closing "xx"
# keeps one number from being a prefix of another (xxMUMATH1xx, xxMUMATH12xx).
TOKEN = "xxMU{kind}{n}xx"
TOKEN_RE = re.compile(r"xxMU(MATH|CODE|IMG|NOTE)(\d+)xx")

CDN_MATHJAX = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-mml-chtml.js"
# Must agree with find_math(): $...$ and \(...\) inline, $$...$$ and \[...\]
# display, \$ a literal dollar.
MATHJAX_CONFIG = ("MathJax = { tex: { inlineMath: [['$', '$'], ['\\\\(', '\\\\)']], "
                  "displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']], "
                  "processEscapes: true }, options: { enableAssistiveMml: true } };")
# View-time highlighting, when node was not there at build time.
HIGHLIGHT_RUN = ("document.querySelectorAll('pre > code[class*=\"language-\"]').forEach(function (el) {"
                 " var m = /language-(\\S+)/.exec(el.className);"
                 " if (m && hljs.getLanguage(m[1])) el.innerHTML ="
                 " hljs.highlight(el.textContent, {language: m[1], ignoreIllegals: true}).value; });")

# Marpit's image keywords (marpit/lib/markdown/image/parse.js and
# background_image/parse.js); they leave the alt text as Marp's own output does.
LENGTH = r"(?:\d*\.)?\d+(?:%|ch|cm|em|ex|in|mm|pc|pt|px)?|auto"
IMAGE_KEYWORDS = [re.compile(p) for p in (
    r"(?:\d*\.)?\d+%", rf"w(?:idth)?:({LENGTH})", rf"h(?:eight)?:(?:{LENGTH})",
    r"(?:blur|brightness|contrast|grayscale|hue-rotate|invert|opacity|saturate|sepia)(?::.+)?",
    r"drop-shadow(?::.+?,.+?(?:,.+?)?(?:,.+?)?)?")]
BG_KEYWORDS = re.compile(r"bg|auto|contain|cover|fit|vertical|horizontal|(?:left|right)(?::(?:\d*\.)?\d+%)?")
# A background that is a color, not an image: ![bg](#fff), ![bg](navy), ![bg](rgb(0,0,0))
BG_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+|(?:rgb|hsl)a?\(.*\)")
# Text width of a slide (1280px less the theme's side padding): a w:N image
# takes the same share of the notes column.
SLIDE_TEXT_WIDTH = 1156

HR = re.compile(r"^([-*_])(?:[ \t]*\1){2,}[ \t]*$")
SETEXT = re.compile(r"^-+[ \t]*$")
ATX = re.compile(r"^(#{1,6})(?:[ \t]|$)")
# Lines that are not paragraph text (a "---" below them is a slide break, not a heading).
NOT_TEXT = re.compile(r"^(\||[-*+][ \t]|\d{1,9}[.)][ \t]|>|#|<)")
# Lines inside a list, table or block quote: a callout there moves to the slide's end.
CONTAINER = re.compile(r"^(\||[-*+][ \t]|\d{1,9}[.)][ \t]|>|[ \t])")
LIST_ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +|$)")
QUOTE = re.compile(r"^ {0,3}> ?")
TABLE_SEP = re.compile(r"^ {0,3}\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
STYLE = re.compile(r"<style\b[^>]*>.*?</style\s*>", re.S | re.I)
# Raw HTML code: MathJax does not look inside <pre> or <code>.
RAW_CODE = re.compile(r"^[ \t]*<(pre|code)\b[^>]*>.*?</\1\s*>|<code\b[^>\n]*>[^\n]*?</code\s*>",
                      re.S | re.I | re.M)
HEADING = re.compile(r"<h([1-6])>(.*?)</h\1>", re.S)
BLANK_LINE = re.compile(r"\n[ \t]*\n")
QUOTE_BREAK = "xxMUQUOTExx"  # a paragraph between two block quotes or lists, removed after Markdown


# ---------------------------------------------------------------------------
# The deck: front matter, slides, comments


def read_deck(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")


def front_matter(md: str) -> tuple[dict, str]:
    """(front matter as a dict, the rest); a deck without one has an empty dict."""
    lines = md.split("\n")
    if lines[0].rstrip() == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip() in ("---", "..."):
                try:
                    data = yaml.safe_load("\n".join(lines[1:i]))
                except yaml.YAMLError as e:
                    print(f"warning: front matter is not valid YAML, ignored: {e}", file=sys.stderr)
                    data = None
                return (data if isinstance(data, dict) else {}), "\n".join(lines[i + 1:])
    return {}, md


def code_lines(text: str) -> list[tuple[str, bool]]:
    """Each line of text with whether it is inside a code block."""
    return [(line, code) for code, piece in engine.code_split(text) for line in piece.split("\n")]


def split_slides(body: str, divider) -> list[str]:
    """The slides, split as Marpit does: at a top-level thematic break ("---",
    "***", "___"; not a "---" under paragraph text, which is a heading), and,
    with headingDivider, before headings of the given levels."""
    levels = set(divider) if isinstance(divider, list) else \
        set(range(1, divider + 1)) if isinstance(divider, int) else set()
    slides: list[list[str]] = [[]]
    prev, prev_code = "", False
    for line, code in code_lines(body):
        if not code and HR.match(line) and not (
                SETEXT.match(line) and prev.strip() and not prev_code and not NOT_TEXT.match(prev)):
            slides.append([])
            prev, prev_code = "", False
            continue
        m = None if code else ATX.match(line)
        if m and len(m.group(1)) in levels and any(ln.strip() for ln in slides[-1]):
            slides.append([])
        slides[-1].append(line)
        prev, prev_code = line, code
    return ["\n".join(s) for s in slides]


def comments(text: str) -> list[tuple[int, int, str]]:
    """(start, end, body) of each HTML comment outside code."""
    found, offset = [], 0
    for code, piece in engine.code_split(text):
        if not code:
            for kind, a, b in engine.inline_parts(piece):
                if kind == "comment":
                    closed = b - a >= 7 and piece.startswith("-->", b - 3)
                    found.append((offset + a, offset + b, piece[a + 4:b - 3 if closed else b]))
        offset += len(piece) + 1
    return found


def callout_body(text: str) -> str:
    """A callout's Markdown: the text after "kind:", its later lines dedented."""
    first, _, rest = text.partition("\n")
    return (first.strip() + "\n" + textwrap.dedent(rest)).strip()


def callout(body: str) -> tuple[str, str] | None:
    m = CALLOUT.match(body)
    if not m:
        return None
    kind = m.group(1).lower()
    return ALIASES.get(kind, kind), callout_body(m.group(2))


def blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def mask(text: str) -> str:
    """text, same length, with code (fenced, indented, inline, raw <pre>/<code>)
    and Markdown images blanked: what is left is where MathJax would look."""
    out = []
    for code, piece in engine.code_split(text):
        if code:
            out.append(blank(piece))
        else:
            out.append("".join(blank(piece[a:b]) if kind == "code" else piece[a:b]
                               for kind, a, b in engine.inline_parts(piece)))
    masked = "\n".join(out)
    masked = RAW_CODE.sub(lambda m: blank(m.group(0)), masked)
    return engine.MD_IMAGE.sub(lambda m: blank(m.group(0)), masked)


def remove_styles(text: str) -> str:
    """text without its <style> blocks (outside code)."""
    spans = [m.span() for m in STYLE.finditer(mask(text))]
    for a, b in reversed(spans):
        text = text[:a] + text[b:]
    return text


# The delimiters MathJax looks for in the notes (MATHJAX_CONFIG): an opener and its closer.
DELIMITERS = (("$$", "$$"), ("$", "$"), ("\\(", "\\)"), ("\\[", "\\]"))


def find_math(text: str) -> list[tuple[int, int]]:
    r"""(start, end) of the $...$, $$...$$, \(...\) and \[...\] spans MathJax
    would typeset in text, following MathJax's own scan: \$ is a literal
    dollar, $$ is tried before $, a closing delimiter counts only outside
    braces and when not backslash-escaped, and an opener with no closer is
    plain text. A span never crosses a blank line (Markdown would split it
    into two paragraphs). The slides render only $ and $$ (check_deck warns
    about the others), but notes written with \( \) or \[ \] keep their
    backslashes and render too."""
    spans, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\" and text.startswith(("\\(", "\\["), i):
            delim = text[i:i + 2]
        elif c == "\\":
            i += 2 if text.startswith("$", i + 1) else 1
            continue
        elif c == "$":
            delim = "$$" if text.startswith("$$", i) else "$"
        else:
            i += 1
            continue
        close = dict(DELIMITERS)[delim]
        j, braces, end = i + len(delim), 0, None
        while j < n:
            ch = text[j]
            if braces == 0 and text.startswith(close, j):
                end = j + len(close)
                break
            if ch == "\\":
                j += 2
                continue
            if ch == "\n" and BLANK_LINE.match(text, j):
                break
            if ch == "{":
                braces += 1
            elif ch == "}" and braces:
                braces -= 1
            j += 1
        if end is None:
            i += len(delim)
        else:
            spans.append((i, end))
            i = end
    return spans


def math_spans(text: str) -> list[str]:
    return [text[a:b] for a, b in find_math(mask(text))]


# ---------------------------------------------------------------------------
# Python-Markdown and CommonMark


def commonmark_blocks(text: str) -> str:
    """text with the CommonMark habits that Python-Markdown reads otherwise
    rewritten: a list or table right after a line of text gets a blank line
    before it, list items nested by 2 or 3 spaces (and their continuation
    lines) are indented by 4 per level, and a top-level list item with another
    bullet or delimiter starts a new list. Block quotes get the same, inside."""
    lines = text.split("\n")
    out: list[str] = []
    items: list[tuple[int, int]] = []  # open list items: (indent, content column)
    prev_blank, indented_code = True, False
    top_kind = ""  # the bullet ("-", "*", "+") or delimiter (".", ")") of the open top-level list
    i = 0
    while i < len(lines):
        line = lines[i]
        indent = len(line) - len(line.lstrip(" "))
        if items and line.strip() and not indent and not LIST_ITEM.match(line) \
                and (prev_blank or NOT_TEXT.match(line)):
            items = []  # the list has ended
        if not items and QUOTE.match(line):
            j = i
            while j < len(lines) and QUOTE.match(lines[j]):
                j += 1
            inner = commonmark_blocks("\n".join(QUOTE.sub("", ln, count=1) for ln in lines[i:j]))
            if next((ln for ln in reversed(out) if ln.strip()), "").startswith(">"):
                out += [QUOTE_BREAK, ""]  # Python-Markdown would join the two block quotes
            out += [("> " + ln) if ln else ">" for ln in inner.split("\n")]
            i, prev_blank = j, False
            continue
        i += 1
        if not line.strip():
            out.append("")
            prev_blank = True
            continue
        if indented_code and indent >= 4:
            out.append(line)
            continue
        indented_code = not items and prev_blank and indent >= 4
        m = LIST_ITEM.match(line)
        if m and (items or indent < 4) and not indented_code:
            if not items and out and out[-1].strip():
                out.append("")
            was_list = bool(items)
            while items and indent < items[-1][1]:
                items.pop()
            kind = m.group(2)[-1] if m.group(2)[-1] in ".)" else m.group(2)
            if not items:
                if was_list and kind != top_kind:
                    # another bullet ("-" then "+") starts a new list in CommonMark;
                    # Python-Markdown would join the two lists
                    out += ["", QUOTE_BREAK, ""]
                top_kind = kind
            items.append((indent, indent + len(m.group(2)) + max(1, len(m.group(3)))))
            line = " " * (4 * (len(items) - 1)) + line.lstrip(" ")
        elif items and indent:
            # a continuation line: under the deepest item whose content it reaches
            level = max((k for k, (_, col) in enumerate(items) if col <= indent), default=len(items) - 1)
            line = " " * (4 * (level + 1) + max(0, indent - items[level][1])) + line.lstrip(" ")
        elif not items and "|" in line and i < len(lines) and TABLE_SEP.match(lines[i]) \
                and out and out[-1].strip():
            out.append("")
        out.append(line)
        prev_blank = False
    return "\n".join(out)


class Renderer:
    """Markdown to HTML for one deck. Code blocks and images become tokens; finish()
    puts them in once every block is known, so that one node run highlights all."""

    def __init__(self, base: Path, label: str):
        self.md = markdown.Markdown(extensions=[TableExtension(), SaneListExtension()],
                                    output_format="html")
        self.base, self.label = base, label
        self.code: list[tuple[str, str]] = []
        self.images: list[str] = []

    def token(self, kind: str, store: list, value) -> str:
        store.append(value)
        return TOKEN.format(kind=kind, n=len(store) - 1)

    def take_images(self, text: str, slide: int) -> tuple[str, list[str]]:
        """text with each image as a token (background images taken out); the
        background images' tokens."""
        backgrounds: list[str] = []

        def one(m: re.Match) -> str:
            alt_text = m.group(1)[2:m.group(1).rindex("]")]
            target = m.group(2).strip("<>")
            alt, bg, width = marp_alt(alt_text)
            path = engine.local_image(target, self.base)
            if bg and BG_COLOR.fullmatch(target) and not (path and path.is_file()):
                return ""  # a background color
            src = target if path is None else data_uri(path, target, self.label, slide)
            if not alt:
                print(f"warning: {self.label}: slide {slide}: an image has no alt text: {target}",
                      file=sys.stderr)
            style = f' style="width:{min(100.0, 100 * width / SLIDE_TEXT_WIDTH):.0f}%"' if width else ""
            tag = f'<img src="{html.escape(src)}" alt="{html.escape(alt)}"{style}>'
            tok = self.token("IMG", self.images, tag)
            if bg:
                backgrounds.append(tok)
                return ""
            return tok

        return engine.map_images(text, one), backgrounds

    def take_code(self, text: str) -> str:
        """text with each fenced code block (also in block quotes and lists) as a
        token on a line of its own."""
        out = []
        for code, seg in engine.split_fences(text):
            if not code:
                out.append(seg)
                continue
            lines = seg.split("\n")
            m = engine.FENCE.match(lines[0])
            prefix, fence = lines[0][:m.start(1)], m.group(1)
            close = engine.FENCE.match(lines[-1]) if len(lines) > 1 else None
            closed = close and close.group(1)[0] == fence[0] and len(close.group(1)) >= len(fence) \
                and not close.group(2).strip()
            body = lines[1:-1] if closed else lines[1:]
            info = m.group(2).strip().split()
            code_text = "".join(unprefix(ln, prefix) + "\n" for ln in body)
            tok = self.token("CODE", self.code, (info[0] if info else "", code_text))
            gap = prefix.rstrip()
            out.append(f"{gap}\n{prefix}{tok}\n{gap}")
        return "\n".join(out)

    def convert(self, text: str) -> str:
        """Markdown to HTML, with math, code and images kept whole."""
        text = self.take_code(text)
        stash: list[str] = []
        masked, out, pos = mask(text), [], 0
        for a, b in find_math(masked):
            out += [text[pos:a], self.token("MATH", stash, text[a:b])]
            pos = b
        text = "".join(out) + text[pos:]
        self.md.reset()
        page = self.md.convert(commonmark_blocks(text)).replace(f"<p>{QUOTE_BREAK}</p>\n", "")
        return TOKEN_RE.sub(lambda m: html.escape(stash[int(m.group(2))], quote=False)
                            if m.group(1) == "MATH" else m.group(0), page)

    def finish(self, page: str, highlighted: list | None) -> str:
        """page with its code blocks and images in place of their tokens."""
        def code(i: int) -> str:
            lang, text = self.code[i]
            body = highlighted[i] if highlighted and highlighted[i] is not None \
                else html.escape(text, quote=False)
            cls = f' class="language-{html.escape(lang)}"' if lang else ""
            return f'<pre tabindex="0"><code{cls}>{body}</code></pre>'

        page = re.sub(r"<p>\s*xxMUCODE(\d+)xx\s*</p>", lambda m: code(int(m.group(1))), page)
        page = re.sub(r"<p>\s*((?:xxMUIMG\d+xx\s*)+)</p>",
                      lambda m: f'<figure class="mu-figure">{m.group(1).strip()}</figure>', page)
        return TOKEN_RE.sub(lambda m: code(int(m.group(2))) if m.group(1) == "CODE"
                            else self.images[int(m.group(2))] if m.group(1) == "IMG" else m.group(0), page)


def unprefix(line: str, prefix: str) -> str:
    """A code line without the block quote markers and indentation of its fence."""
    if line.startswith(prefix):
        return line[len(prefix):]
    if line.strip() == prefix.strip() and prefix.strip():
        return ""  # a blank line inside a quoted fence ("> ```" ... ">")
    if not prefix.strip():
        return line[min(len(prefix), len(line) - len(line.lstrip(" "))):]
    return line


def marp_alt(alt: str) -> tuple[str, bool, float | None]:
    """(alt text without Marp's keywords, is a background, width in px or None),
    following Marpit: keywords are whole words; bg-only keywords count with bg."""
    words = re.findall(r"(\s*)(\S+)", alt)
    used = [any(k.fullmatch(w) for k in IMAGE_KEYWORDS) for _, w in words]
    bg = any(w == "bg" and not u for (_, w), u in zip(words, used))
    if bg:
        used = [u or bool(BG_KEYWORDS.fullmatch(w)) for (_, w), u in zip(words, used)]
    width = None
    for (_, w), u in zip(words, used):
        m = re.fullmatch(r"w(?:idth)?:((?:\d*\.)?\d+)(px)?", w)
        if u and m:
            width = float(m.group(1))
    kept = "".join(lead + w for (lead, w), u in zip(words, used) if not u)
    return kept.strip(), bg, width


def data_uri(path: Path, target: str, label: str, slide: int) -> str:
    kind = engine.IMAGE_TYPES.get(path.suffix.lower())
    if not path.is_file():
        sys.exit(f"{label}: slide {slide}: image not found: {target}")
    if not kind:
        print(f"warning: {label}: slide {slide}: not embedded (unknown type): {target}",
              file=sys.stderr)
        return target
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


# ---------------------------------------------------------------------------
# Highlighting


def highlight(blocks: list[tuple[str, str]]) -> list | None:
    """Each block highlighted by node with the vendored highlight.js (None for a
    language it does not know), or None when node is missing or fails."""
    node = shutil.which("node")
    if not blocks or not node:
        return None
    cmd = [node, str(engine.skill_file(HERE, "highlight_node.js")),
           str(engine.skill_file(VENDOR, "highlight.min.js"))]
    try:
        run = subprocess.run(cmd, input=json.dumps(blocks), capture_output=True, text=True,
                             timeout=300, check=True)
        result = json.loads(run.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        detail = getattr(e, "stderr", "") or e
        print(f"warning: node could not highlight the code ({detail}); highlighting when the page "
              "is opened instead", file=sys.stderr)
        return None
    return result if isinstance(result, list) and len(result) == len(blocks) else None


# ---------------------------------------------------------------------------
# The theme


def css_rules(css: str) -> list[tuple[list[str], str]]:
    """([selectors], declarations) of each plain rule (not @font-face)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = []
    for m in re.finditer(r"([^{}@;]+)\{([^{}]*)\}", css):
        selectors = [" ".join(s.split()) for s in m.group(1).split(",")]
        rules.append((selectors, m.group(2)))
    return rules


def theme_value(rules, selector: str, prop: str) -> str | None:
    """The last value the theme gives prop on selector, or None."""
    value = None
    for selectors, body in rules:
        if selector in selectors:
            for m in re.finditer(rf"(?:^|;)\s*{re.escape(prop)}\s*:\s*([^;]+)", body):
                value = m.group(1).strip()
    return value


def theme_color(rules, selector: str, prop: str, default: str) -> str:
    m = re.search(r"#[0-9a-fA-F]{6}\b", theme_value(rules, selector, prop) or "")
    return m.group(0).lower() if m else default


def theme_palette(css: str) -> dict:
    """The colors and fonts the notes take from a theme. A marp-um theme has
    them all; for another theme, what is missing falls back to its paper and ink."""
    rules = css_rules(css)
    meta = re.search(r"@paper\s+(#[0-9a-fA-F]{6})\s+@ink\s+(#[0-9a-fA-F]{6})", css)
    paper = meta.group(1).lower() if meta else theme_color(rules, "section", "background-color", "#ffffff")
    ink = meta.group(2).lower() if meta else theme_color(rules, "section", "color", "#1c1917")
    heading = theme_color(rules, "h2", "color", ink)
    p = {
        "paper": paper, "ink": ink, "heading": heading,
        "accent": theme_color(rules, "h2", "border-bottom", heading),
        "link": theme_color(rules, "a", "color", heading),
        "strong": theme_color(rules, "strong", "color", ink),
        "code_bg": theme_color(rules, "pre", "background-color", make_theme.mix(paper, ink, 0.04)),
        "code_ink": theme_color(rules, "pre", "color", ink),
        "code_border": theme_color(rules, "pre", "border", make_theme.mix(paper, ink, 0.2)),
        "th_bg": theme_color(rules, "th", "background-color", heading),
        "th_ink": theme_color(rules, "th", "color", paper),
        "table_border": theme_color(rules, "td", "border", make_theme.mix(paper, ink, 0.2)),
        "table_stripe": theme_color(rules, "tr:nth-child(even) td", "background-color", paper),
        "box_bg": theme_color(rules, "blockquote", "background-color", make_theme.mix(paper, ink, 0.05)),
        "box_bar": theme_color(rules, "blockquote", "border-left", heading),
        "box_code_bg": theme_color(rules, "blockquote code", "background-color",
                                   make_theme.mix(paper, ink, 0.1)),
        "lead_bg": theme_color(rules, "section.lead", "background-color", heading),
        "lead_ink": theme_color(rules, "section.lead", "color", paper),
        "body_font": theme_value(rules, "section", "font-family") or "system-ui, sans-serif",
        "code_font": theme_value(rules, "pre", "font-family") or "ui-monospace, monospace",
    }
    # The callouts' background: a tint of the accent that keeps text at 4.5:1.
    for t in (0.14, 0.1, 0.06, 0.03, 0.0):
        note_bg = make_theme.mix(paper, p["accent"], t)
        if min(make_theme.contrast(p[k], note_bg) for k in ("ink", "heading", "link")) \
                >= make_theme.MIN_CONTRAST:
            break
    p["note_bg"] = note_bg
    p["scheme"] = "dark" if make_theme.luminance(paper) < 0.18 else "light"
    for fg, bg in (("ink", "paper"), ("heading", "paper"), ("link", "paper"), ("code_ink", "code_bg"),
                   ("th_ink", "th_bg"), ("ink", "box_bg"), ("lead_ink", "lead_bg")):
        if make_theme.contrast(p[fg], p[bg]) < make_theme.MIN_CONTRAST:
            print(f"warning: theme: {fg} {p[fg]} on {bg} {p[bg]} is below "
                  f"{make_theme.MIN_CONTRAST}:1 in the notes", file=sys.stderr)
    return p


def theme_fonts(css: str) -> str:
    return "\n".join(re.findall(r"@font-face\s*\{[^}]*\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)))


def theme_code_colors(css: str) -> str:
    """The theme's highlight.js color rules (code .hljs-...), as they are; not a
    dark theme's background-only rules for code in boxes, which the notes do not
    need (their code blocks keep the code background inside boxes too)."""
    return "\n".join(f"{', '.join(sel)} {{{body.strip()}}}" for sel, body in css_rules(css)
                     if any("hljs" in s for s in sel) and re.search(r"(?<![-\w])color\s*:", body))


NOTES_CSS = """
:root { color-scheme: {{scheme}}; }
html { font-size: 100%; }
body { margin: 0; background-color: {{paper}}; color: {{ink}}; font-family: {{body_font}};
  font-size: 1.0625rem; line-height: 1.6; }
.mu-page { max-width: 46em; margin: 0 auto; padding: 1.5rem 1.25rem 4rem; }
.mu-skip { position: absolute; left: -10000px; top: 0; }
.mu-skip:focus { left: 1rem; top: 1rem; z-index: 10; padding: .4em .8em;
  background-color: {{paper}}; color: {{link}}; }
:focus-visible { outline: 3px solid {{link}}; outline-offset: 2px; }
h1, h2, h3, h4, h5, h6 { color: {{heading}};{{on_paper}} line-height: 1.25; margin: 1.2em 0 .5em; }
h1 { font-size: 2rem; margin-top: .4em; padding-bottom: .3rem; border-bottom: 4px solid {{accent}}; }
h2 { font-size: 1.5rem; }
h3 { font-size: 1.25rem; }
h4, h5, h6 { font-size: 1.05rem; }
.mu-subtitle { margin: .3em 0; font-size: 1.2rem; font-weight: 700; color: {{heading}};{{on_paper}} }
.mu-slide { margin-top: 2.6rem; }
.mu-slide > .mu-title { margin-top: 0; padding-bottom: .2em; border-bottom: 2px solid {{accent}}; }
.mu-part { margin-top: 3.4rem; }
.mu-part > .mu-title { padding: .45em .75em; color: {{lead_ink}}; background-color: {{lead_bg}};
  border: none; border-left: 10px solid {{accent}}; border-radius: 4px; }
p, ul, ol { margin: .6em 0; }
li { margin: .2em 0; }
a { color: {{link}};{{on_paper}} }
strong { color: {{strong}};{{on_paper}} }
em strong, strong em { color: inherit; }
pre, code { font-family: {{code_font}}; font-variant-ligatures: none;
  font-feature-settings: "liga" 0, "calt" 0;  /* keep <- and != as typed */
  background-color: {{code_bg}}; color: {{code_ink}}; border: 1px solid {{code_border}};
  border-radius: 6px; }
code { font-size: .88em; padding: .08em .3em; }
pre { font-size: .9rem; line-height: 1.45; padding: .75em 1em; overflow-x: auto; }
blockquote :not(pre) > code { background-color: {{box_code_bg}}; }
pre code { border: none; padding: 0; font-size: inherit; background-color: transparent; }
{{code_colors}}
.mu-table { overflow-x: auto; margin: 1em 0; }
table { border-collapse: collapse; }
th { background-color: {{th_bg}}; color: {{th_ink}}; border: 1px solid {{th_bg}};
  padding: .35em .7em; text-align: left; }
td { border: 1px solid {{table_border}}; padding: .3em .7em; background-color: {{paper}}; color: {{ink}}; }
tr:nth-child(even) td { background-color: {{table_stripe}}; }
blockquote { margin: 1em 0; padding: .5em 1em; color: {{ink}}; background-color: {{box_bg}};
  border-left: 6px solid {{box_bar}}; border-radius: 0 8px 8px 0; }
blockquote > p:first-child > strong:first-child { display: block; color: {{heading}};{{on_box}} }
blockquote a { color: {{link}};{{on_box}} }
.mu-figure { margin: 1.2em 0; text-align: center; }
img { max-width: 100%; height: auto; }
.mu-bg img { max-height: 28rem; width: auto; }  /* a background image: shown at a reading size */
.mu-callout { margin: 1em 0; padding: .6em 1em; color: {{ink}}; background-color: {{note_bg}};
  border-left: 6px solid {{accent}}; border-radius: 0 8px 8px 0; }
.mu-callout > p { margin: .35em 0; }
.mu-callout > .mu-callout-label { margin: 0 0 .2em; font-weight: 700; color: {{heading}};{{on_note}} }
.mu-banner { padding: .6em 1em; color: {{ink}}; background-color: {{note_bg}};
  border: 2px solid {{accent}}; border-radius: 6px; }
.mu-toc { margin: 1.2em 0; padding: .6em 1em; color: {{ink}}; background-color: {{box_bg}};
  border-radius: 6px; }
.mu-toc summary { cursor: pointer; font-weight: 700; color: {{heading}};{{on_box}} }
.mu-toc ol { margin: .3em 0; padding-left: 1.5em; }
.mu-toc a { color: {{link}};{{on_box}} }
.mu-hidden { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden;
  clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; border: 0; }
mjx-container[display="true"] { overflow-x: auto; overflow-y: hidden; }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }{{dark_overrides}}
"""
# On a dark paper every rule above that sets a text color states its background
# ({{on_...}}), as the theme does; these rules then give text nested in a
# container that container's background, so those backgrounds draw nothing new.
DARK_OVERRIDES = [
    ("blockquote", "box_bg"), (".mu-toc", "box_bg"), (".mu-callout", "note_bg"),
    (".mu-banner", "note_bg"), (".mu-part > .mu-title", "lead_bg"), ("th", "th_bg"),
    ("tr:nth-child(even) td", "table_stripe"),
]
NESTED = ("h1", "h2", "h3", "h4", "h5", "h6", "strong", "a")


def background_fields(p: dict) -> dict:
    """{{on_paper}}, {{on_box}}, {{on_note}} and {{dark_overrides}} for the
    palette p: background declarations on a dark paper, empty on a light one."""
    if p["scheme"] != "dark":
        return {"on_paper": "", "on_box": "", "on_note": "", "dark_overrides": ""}
    overrides = "".join(f"\n{', '.join(f'{where} {tag}' for tag in NESTED)} "
                        f"{{ background-color: {p[key]}; }}" for where, key in DARK_OVERRIDES)
    return {"on_paper": f" background-color: {p['paper']};", "on_box": f" background-color: {p['box_bg']};",
            "on_note": f" background-color: {p['note_bg']};", "dark_overrides": overrides}


def notes_css(theme_css: str) -> str:
    palette = theme_palette(theme_css)
    fields = dict(palette, code_colors=theme_code_colors(theme_css), **background_fields(palette))
    return theme_fonts(theme_css) + "\n" + re.sub(r"\{\{(\w+)\}\}", lambda m: fields[m.group(1)],
                                                   NOTES_CSS)


# ---------------------------------------------------------------------------
# The page


def plain(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def headings(page: str, top: int, anchor: str) -> tuple[str, str | None]:
    """page with its headings moved so that the first is <h{top}> (the slide
    title, with id anchor) and the others keep their distance below it; the
    title's inner HTML, or None for a slide without a heading."""
    found = list(HEADING.finditer(page))
    if not found:
        return page, None
    first = int(found[0].group(1))

    def move(m: re.Match) -> str:
        level = min(6, max(top, top + int(m.group(1)) - first))
        attrs = f' id="{anchor}" class="mu-title"' if m.start() == found[0].start() else ""
        return f"<h{level}{attrs}>{m.group(2)}</h{level}>"

    return HEADING.sub(move, page), found[0].group(2)


def tables(page: str, title: str, counter: list[int]) -> str:
    """Tables with scope="col" headers, a caption for screen readers and a
    scrolling frame that the keyboard can reach."""
    def one(m: re.Match) -> str:
        counter[0] += 1
        name = f"Table {counter[0]}" + (f". {title}" if title else "")
        table = re.sub(r"<th(?=[\s>])(?![^>]*\bscope=)", '<th scope="col"', m.group(0))
        table = table.replace("<table>", f'<table>\n<caption class="mu-hidden">{html.escape(name)}</caption>', 1)
        return f'<div class="mu-table" role="region" tabindex="0" aria-label="{html.escape(name)}">{table}</div>'

    return re.sub(r"<table>.*?</table>", one, page, flags=re.S)


def callout_html(kind: str, inner: str) -> str:
    return (f'<div class="{CALLOUT_CLASS} {CALLOUT_CLASS}-{kind}" role="note">\n'
            f'<p class="mu-callout-label">{html.escape(LABELS[kind])}</p>\n{inner}\n</div>')


class Slide:
    def __init__(self, number: int):
        self.number = number
        self.text = ""
        self.lead = False
        self.skip = False
        self.notes: list[tuple[str, str, bool]] = []  # (kind, Markdown, in place)


def read_slides(md: str, keep_notes: bool) -> tuple[dict, list[Slide]]:
    """The front matter and each slide's Markdown without comments, <style>
    blocks or directives; callouts kept in place appear as NOTE tokens."""
    meta, body = front_matter(md)
    classes = str(meta.get("class") or "").split()
    slides = []
    for number, text in enumerate(split_slides(body, meta.get("headingDivider")), start=1):
        slide = Slide(number)
        out, pos, here = [], 0, classes
        for start, end, body_text in comments(text):
            out.append(text[pos:start])
            pos = end
            note = callout(body_text)
            if body_text.strip() == NOTES_SKIP:
                slide.skip = True
            for line in body_text.split("\n"):
                m = re.match(r"\s*(_?)class\s*:\s*(.*?)\s*$", line)
                if m and not note:
                    value = m.group(2).strip("\"'").split()
                    here = value
                    if not m.group(1):
                        classes = value  # "class:" also applies to the slides after
            if note and keep_notes and standalone(text, start, end):
                slide.notes.append(note + (True,))
                out.append(f"\n\n{TOKEN.format(kind='NOTE', n=len(slide.notes) - 1)}\n\n")
                continue
            if note and keep_notes:
                slide.notes.append(note + (False,))
            out.append("<!--~-->")  # not a directive: strip_comments removes it
        out.append(text[pos:])
        slide.text = remove_styles(engine.strip_comments("".join(out)))
        slide.lead = "lead" in here
        slides.append(slide)
    return meta, slides


def standalone(text: str, start: int, end: int) -> bool:
    """Whether the comment at text[start:end] fills its lines outside a list,
    table or block quote (a callout there can stay where it is)."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end < 0 else line_end
    if text[line_start:start] or text[end:line_end].strip():
        return False
    above = text[:line_start - 1].rsplit("\n", 1)[-1] if line_start else ""
    return not above.strip() or not CONTAINER.match(above)


def build_page(md: str, base: Path, theme_css: str, edition: str, offline: bool,
               name: str) -> tuple[str, dict]:
    keep = edition == "instructor"
    meta, slides = read_slides(md, keep)
    r = Renderer(base, name)
    title = str(meta.get("title") or "").strip()
    header, sections, toc = [], [], []
    in_part, table_count, n_notes = False, [0], 0
    for slide in slides:
        if slide.skip:
            continue
        text, backgrounds = r.take_images(slide.text, slide.number)
        if not text.strip() and not backgrounds and not slide.notes:
            continue
        page = r.convert(text)
        anchor = f"slide-{slide.number}"
        is_title = slide is slides[0] and slide.lead
        if is_title:
            page, title_html = title_block(page, title)
            title = title or plain(title_html or "")
        else:
            part = slide.lead
            in_part = in_part or part
            page, heading = headings(page, 2 if part or not in_part else 3, f"{anchor}-title")
            if heading is None:
                level = 2 if part or not in_part else 3
                heading = f"Slide {slide.number}"
                page = f'<h{level} id="{anchor}-title" class="mu-title mu-hidden">{heading}</h{level}>\n' + page
            toc.append((anchor, heading, part))
            # each formula as readable text, as the slides' captions have it
            page = tables(page, " ".join(a11y_tables.heading_text(heading).split()), table_count)
        page += "".join(f'\n<figure class="mu-figure mu-bg">{tok}</figure>' for tok in backgrounds)
        notes = [callout_html(kind, r.convert(body)) for kind, body, _ in slide.notes]
        n_notes += len(notes)
        for pattern in (r"<p>\s*xxMUNOTE(\d+)xx\s*</p>", r"xxMUNOTE(\d+)xx"):
            page = re.sub(pattern, lambda m: notes[int(m.group(1))], page)
        page += "".join("\n" + notes[i] for i, (_, _, here) in enumerate(slide.notes) if not here)
        if is_title:
            header.append(page)
        else:
            cls = "mu-slide mu-part" if slide.lead else "mu-slide"
            sections.append(f'<section class="{cls}" id="{anchor}" aria-labelledby="{anchor}-title">\n'
                            f"{page}\n</section>")
    if not title:
        title = next((plain(h) for _, h, _ in toc if h), name)
    if not header:
        header.append(f"<h1 data-mu-copy>{html.escape(title)}</h1>")
    body = "\n".join(sections)
    highlighted = highlight(r.code)
    header_html, body = r.finish("\n".join(header), highlighted), r.finish(body, highlighted)
    page = assemble(meta, title, edition, theme_css, header_html, toc_html(toc), body,
                    offline, bool(r.code) and highlighted is None)
    stats = {"edition": edition, "slides": len(sections), "callouts": n_notes, "code": len(r.code),
             "highlight": "none" if not r.code else "view time" if highlighted is None else "build time"}
    return page, stats


def title_block(page: str, title: str) -> tuple[str, str | None]:
    """The title slide's HTML for the page header: the heading that matches the
    title (or the first, when the deck has no title) becomes the <h1>, the other
    headings subtitles; without a match the title is added as the <h1>."""
    found = list(HEADING.finditer(page))
    match = next((m for m in found if plain(m.group(2)) == " ".join(title.split())), None) if title \
        else (found[0] if found else None)

    def one(m: re.Match) -> str:
        if match is not None and m.start() == match.start():
            return f"<h1>{m.group(2)}</h1>"
        return f'<p class="mu-subtitle">{m.group(2)}</p>'

    page = HEADING.sub(one, page)
    if match is None:
        page = f"<h1 data-mu-copy>{html.escape(title or 'Notes')}</h1>\n" + page
    return page, match.group(2) if match else None


def toc_html(toc: list[tuple[str, str, bool]]) -> str:
    """A collapsed list of the slides, nested under their parts."""
    if not toc:
        return ""
    groups: list[list[str]] = []  # [top-level link, links under it...]
    in_part = False
    for anchor, heading, part in toc:
        link = f'<a href="#{anchor}">{html.escape(plain(heading))}</a>'
        in_part = in_part or part
        if part or not in_part:
            groups.append([link])
        else:
            groups[-1].append(link)
    items = []
    for top, *under in groups:
        nested = "\n<ol>\n" + "\n".join(f"<li>{x}</li>" for x in under) + "\n</ol>" if under else ""
        items.append(f"<li>{top}{nested}</li>")
    return ('<nav class="mu-toc" aria-label="Contents" data-mu-copy>\n<details><summary>Contents</summary>\n'
            "<ol>\n" + "\n".join(items) + "\n</ol>\n</details>\n</nav>")


def assemble(meta: dict, title: str, edition: str, theme_css: str, header: str, toc: str,
             body: str, offline: bool, view_highlight: bool) -> str:
    lang = html.escape(str(meta.get("lang") or engine.LANG))
    page_title = title + (" (instructor notes)" if edition == "instructor" else " (notes)")
    author = f'\n<meta name="author" content="{html.escape(str(meta["author"]))}">' \
        if meta.get("author") else ""
    if offline:
        mathjax = (f"<script>{MATHJAX_CONFIG}</script>\n<script>"
                   f"{engine.script_safe(engine.skill_text(VENDOR, 'mathjax-tex-svg.js'), 'MathJax')}</script>")
    else:
        mathjax = f'<script>{MATHJAX_CONFIG}</script>\n<script defer src="{CDN_MATHJAX}"></script>'
    banner = ('<p class="mu-banner" role="note"><strong>Instructor notes.</strong> They include the '
              "instructor callouts, which the student notes leave out. Do not post this file for "
              "students.</p>\n") if edition == "instructor" else ""
    scripts = ""
    if view_highlight:
        hljs = engine.script_safe(engine.skill_text(VENDOR, "highlight.min.js"), "highlight.js")
        scripts = f"<script>{hljs}</script>\n<script>{HIGHLIGHT_RUN}</script>\n"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>{author}
<meta name="generator" content="marp-um make_notes.py">
<style>
{notes_css(theme_css)}
</style>
{mathjax}
</head>
<body>
<a class="mu-skip" href="#main">Skip to the notes</a>
<div class="mu-page">
<header class="mu-header">
{banner}{header}
</header>
{toc}
<main id="main" tabindex="-1">
{body}
</main>
</div>
{scripts}</body>
</html>
"""


# ---------------------------------------------------------------------------
# Checks


def expected_math(md: str, edition: str) -> Counter:
    """The math spans of the deck that an edition must carry: on the slides it
    includes, outside code, comments and <style>; callouts in the instructor
    edition only."""
    _, slides = read_slides(md, keep_notes=False)  # slide texts without any comment
    meta, body = front_matter(md)
    raw = split_slides(body, meta.get("headingDivider"))
    out: Counter = Counter()
    for slide in slides:
        if slide.skip:
            continue
        out.update(math_spans(slide.text))
        if edition == "instructor":
            for _, _, text in comments(raw[slide.number - 1]):
                note = callout(text)
                if note:
                    out.update(math_spans(note[1]))
    return out


class _Text(HTMLParser):
    """The text strings MathJax scans: one per run between tags, inside <body>,
    outside code, scripts, table captions (copies of headings) and elements
    marked data-mu-copy (the contents and an added title)."""

    SKIP = {"script", "noscript", "style", "textarea", "pre", "code", "caption"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.strings, self.cur, self.skip, self.in_body = [], [], [], False

    def flush(self):
        if self.cur:
            self.strings.append("".join(self.cur))
            self.cur = []

    def handle_starttag(self, tag, attrs):
        if tag == "br":  # MathJax reads across <br>
            self.cur.append("\n")
            return
        self.flush()
        if tag == "body":
            self.in_body = True
        if self.skip and tag == self.skip[-1][0]:
            self.skip[-1][1] += 1
        elif tag in self.SKIP or any(k == "data-mu-copy" for k, _ in attrs):
            self.skip.append([tag, 1])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)  # <br/> must not end the string

    def handle_endtag(self, tag):
        self.flush()
        if self.skip and tag == self.skip[-1][0]:
            self.skip[-1][1] -= 1
            if not self.skip[-1][1]:
                self.skip.pop()

    def handle_data(self, data):
        if self.in_body and not self.skip:
            self.cur.append(data)


def found_math(page: str) -> Counter:
    p = _Text()
    p.feed(page)
    p.close()
    p.flush()
    out: Counter = Counter()
    for s in p.strings:
        out.update(s[a:b] for a, b in find_math(s))
    return out


def check_math(md_path, page: str, edition: str) -> tuple[int, list[str]]:
    """(math spans in the deck for this edition, problems): each problem a span
    that the page lost or damaged, or one it has that the deck does not."""
    want, got = expected_math(read_deck(Path(md_path)), edition), found_math(page)
    problems = [f"damaged or lost (x{k}): {snippet(t)}" for t, k in (want - got).items()]
    problems += [f"not in the deck (x{k}): {snippet(t)}" for t, k in (got - want).items()]
    return sum(want.values()), problems


def snippet(tex: str) -> str:
    tex = " ".join(tex.split())
    return tex if len(tex) <= 90 else tex[:87] + "..."


def count_callouts(page: str) -> int:
    return len(re.findall(rf'class="{CALLOUT_CLASS} ', page))


# ---------------------------------------------------------------------------


def build_notes(md_path, theme_path, out_path, edition: str, offline: bool = False) -> dict:
    """Write one edition of the notes; returns {"edition", "slides", "callouts",
    "code", "highlight", "math"}. Exits on a missing image or a math mismatch
    (the page is written first, for a look)."""
    if edition not in EDITIONS:
        sys.exit(f"edition must be one of {', '.join(EDITIONS)}, not {edition!r}")
    deck, out = Path(md_path).resolve(), Path(out_path)
    theme_css = Path(theme_path).read_text(encoding="utf-8")
    page, stats = build_page(read_deck(deck), deck.parent, theme_css, edition, offline, deck.stem)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    n, problems = check_math(deck, page, edition)
    if problems:
        sys.exit(f"{out}: the notes' math differs from {deck.name} ({len(problems)} span(s)):\n  "
                 + "\n  ".join(problems))
    if edition == "student" and count_callouts(page):
        sys.exit(f"{out}: instructor callouts in the student notes")
    stats["math"] = n
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path, help="the Marp deck (.md)")
    ap.add_argument("--out", type=Path, required=True, help="the notes HTML to write")
    ap.add_argument("--edition", choices=EDITIONS, required=True)
    ap.add_argument("--theme", type=Path, required=True, help="a theme CSS file, e.g. themes/umich.css")
    ap.add_argument("--offline", action="store_true",
                    help="embed MathJax (about 2.3 MB) instead of loading it from a CDN")
    a = ap.parse_args()
    s = build_notes(a.deck, a.theme, a.out, a.edition, a.offline)
    print(f"wrote {a.out}: {s['slides']} slides, {s['callouts']} instructor callout(s), "
          f"{s['math']} math span(s) checked, {s['code']} code block(s) (highlighted: {s['highlight']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
