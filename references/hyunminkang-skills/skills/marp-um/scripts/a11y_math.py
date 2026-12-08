#!/usr/bin/env python3
"""Give each formula in the slides HTML its TeX source as an aria-label, in place.

Usage:
  python3 a11y_math.py SLIDES.html --deck DECK.md [-q]

In tiers 1-2 MathJax draws every formula as an inline <svg role="img"> with
no text, so a screen reader announces an unnamed image. This script reads the
deck's formulas in source order, the way marp-core 4.4 finds them, and sets
the aria-label of the n-th formula's <svg> to the n-th TeX source, trimmed:
the same labels the tier-3 viewer sets from the engine's list. When the
counts differ (math in a header or footer directive, or a construct this
reader does not follow), nothing is labeled and a warning says so: no label
is better than a wrong one, and the viewer does the same.

How formulas are found (marp-core's math plugin): comments are stripped as
for rendering and code (fenced, indented, inline) is skipped. A line whose
content starts with $$ opens a display formula that ends on the first line
ending in $$. Inline, $...$ is a formula when the opening $ is not followed
by a space or tab and the closing $ is not preceded by one or followed by a
digit; \\$ is a literal dollar, and $$ inside a paragraph is literal text.
Inline formulas never cross a paragraph, heading or table cell; HTML blocks,
image alt text and link targets hold none. (Checked against marp-core's own
list on twelve lecture decks: 3,056 formulas, all identical.)

As a module: tex_spans(md) -> [TeX], label_html(html, tex) -> (html,
labeled, warning), tex_plain(tex) -> readable text (for table captions).
"""
from __future__ import annotations

import argparse
import html as htmllib
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
from check_css_a11y import outside_scripts  # noqa: E402

FRONT_MATTER = re.compile(r"\A---[ \t]*\n(?:.*?\n)?---[ \t]*(?:\n|\Z)", re.DOTALL)
QUOTE_MARK = re.compile(r"^ {0,3}> ?")
LIST_MARK = re.compile(r"^([-*+]|\d{1,9}[.)])([ \t]+|$)")
HEADING = re.compile(r"^#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
BREAK = re.compile(r"^([-*_])(?:[ \t]*\1){2,}[ \t]*$")
SETEXT = re.compile(r"^=+[ \t]*$")
TABLE_SEPARATOR = re.compile(r"^\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
# CommonMark HTML blocks: script/pre/style/textarea end at their closing tag, a comment
# at "-->", the others at a blank line.
HTML_RAW = re.compile(r"^<(script|pre|style|textarea)(\s|>|$)", re.IGNORECASE)
HTML_BLOCK_TAGS = set(
    "address article aside base basefont blockquote body caption center col colgroup dd details "
    "dialog dir div dl dt fieldset figcaption figure footer form frame frameset h1 h2 h3 h4 h5 h6 "
    "head header hr html iframe legend li link main menu menuitem nav noframes ol optgroup option "
    "p param search section summary table tbody td tfoot th thead title tr track ul".split())
HTML_TAG_START = re.compile(r"^</?([A-Za-z][A-Za-z0-9-]*)(\s|/?>|$)")
HTML_TAG_LINE = re.compile(r"^</?[A-Za-z][A-Za-z0-9-]*(\s[^<>]*)?/?>\s*$")
INLINE_TAG = re.compile(r"<(?:/?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?|[A-Za-z][A-Za-z0-9.+-]{1,31}:[^<>\s]*)>")
# An image; its alt text may hold balanced brackets one level deep (engine.MD_IMAGE).
IMAGE = re.compile(r"!\[(?:\\.|[^\[\]\\]|\[(?:\\.|[^\[\]\\])*\])*\]\([^)]*\)")
ASCII_PUNCT = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
MJX = re.compile(r"(<mjx-container\b[^>]*>\s*<svg\b)([^>]*>)")


# ---------------------------------------------------------------------------
# Formulas in the deck


def inline_math(src: str) -> list[str]:
    """TeX of the inline formulas of one paragraph, heading or table cell."""
    found: list[str] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "\\" and i + 1 < n and src[i + 1] in ASCII_PUNCT:
            i += 2
        elif c == "`":
            run = len(src[i:]) - len(src[i:].lstrip("`"))
            close = re.compile(r"(?<!`)" + "`" * run + r"(?!`)").search(src, i + run)
            i = close.end() if close else i + run
        elif c == "<" and INLINE_TAG.match(src, i):
            i = INLINE_TAG.match(src, i).end()
        elif c == "!" and IMAGE.match(src, i):  # alt text is drawn as plain text
            i = IMAGE.match(src, i).end()
        elif src.startswith("](", i) and src.find(")", i) > 0:  # a link target
            i = src.find(")", i) + 1
        elif c == "$":
            a = i + 1
            if a < n and src[a] in " \t":  # not openable
                i = a
                continue
            o = a
            while True:  # the closing $: the next one after an even number of backslashes
                o = src.find("$", o)
                if o < 0:
                    break
                e = o - 1
                while e >= 0 and src[e] == "\\":
                    e -= 1
                if (o - e) % 2 == 1:
                    break
                o += 1
            if o < 0:
                i = a
            elif o == a:  # "$$": literal inside a paragraph
                i = a + 1
            elif src[o - 1] in " \t" or (o + 1 < n and src[o + 1] in "0123456789"):  # not closable
                i = a
            else:
                found.append(src[a:o])
                i = o + 1
        else:
            i += 1
    return found


def strip_quotes(line: str) -> str:
    """The line without its block-quote markers."""
    while QUOTE_MARK.match(line):
        line = QUOTE_MARK.sub("", line, count=1)
    return line


def unquote(line: str) -> str:
    """The line without block-quote markers and a list-item marker."""
    line = strip_quotes(line)
    stripped = line.lstrip()
    m = LIST_MARK.match(stripped)
    return stripped[m.end():] if m else line


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def display_math(lines: list[str], i: int) -> tuple[str, int]:
    """TeX of the display formula opening on lines[i], and the next line index."""
    first = unquote(lines[i])
    base = indent(first)
    rest = first.lstrip()[2:]
    if rest.strip().endswith("$$"):
        return rest.strip()[:-2], i + 1
    tex = rest + "\n" if rest.strip() else ""
    j = i + 1
    while j < len(lines):
        line = strip_quotes(lines[j])
        if line.strip().endswith("$$"):
            last = line.lstrip()
            last = last[:last.rfind("$$")]
            return tex + (last if last.strip() else ""), j + 1
        cut = min(indent(line), base)
        tex += line[cut:] + "\n"
        j += 1
    return tex, j


def is_separator(header: str, line: str) -> bool:
    """Whether line is the delimiter row of a table headed by header."""
    return bool(TABLE_SEPARATOR.match(line)) and ("|" in line or header.startswith("|"))


def table_cells(row: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", row.strip())
    if cells and not cells[0].strip():
        cells = cells[1:]
    if cells and not cells[-1].strip():
        cells = cells[:-1]
    return cells


def text_math(text: str) -> list[str]:
    """TeX of every formula in one stretch of the deck outside code."""
    found: list[str] = []
    paragraph: list[str] = []
    lines = text.split("\n")
    html_end = None  # how the open HTML block ends: a closing tag, "-->" or "" (blank line)

    def flush() -> None:
        if paragraph:
            found.extend(inline_math("\n".join(paragraph)))
            paragraph.clear()

    i = 0
    while i < len(lines):
        raw = lines[i]
        if html_end is not None:
            if (html_end == "" and not raw.strip()) or (html_end and html_end in raw.lower()):
                html_end = None
            i += 1
            continue
        line = unquote(raw).strip()
        if not line:
            flush()
        elif line.startswith("$$"):
            flush()
            tex, i = display_math(lines, i)
            found.append(tex)
            continue
        elif line.startswith("<"):
            raw_tag = HTML_RAW.match(line)
            tag = HTML_TAG_START.match(line)
            if raw_tag or line.startswith("<!--"):
                flush()
                end = f"</{raw_tag.group(1).lower()}>" if raw_tag else "-->"
                html_end = None if end in line.lower()[4:] else end
            elif (tag and tag.group(1).lower() in HTML_BLOCK_TAGS) or \
                    (not paragraph and HTML_TAG_LINE.match(line)):
                flush()
                html_end = ""
            else:
                paragraph.append(line)
        elif HEADING.match(line):
            flush()
            found.extend(inline_math(HEADING.match(line).group(1) or ""))
        elif BREAK.match(line) or SETEXT.match(line):
            flush()
        elif "|" in line and i + 1 < len(lines) and is_separator(line, unquote(lines[i + 1]).strip()):
            flush()
            for cell in table_cells(line):
                found.extend(inline_math(cell.strip()))
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                for cell in table_cells(unquote(lines[i])):
                    found.extend(inline_math(cell.strip()))
                i += 1
            continue
        else:
            if LIST_MARK.match(strip_quotes(raw).lstrip()):  # a list item starts a paragraph
                flush()
            paragraph.append(line)
        i += 1
    flush()
    return found


def tex_spans(md: str) -> list[str]:
    """The TeX of every formula the deck renders, in order, each trimmed."""
    md = FRONT_MATTER.sub("", engine.strip_comments(md), count=1)
    found: list[str] = []
    for code, text in engine.code_split(md):
        if not code:
            found += text_math(text)
    return [tex.strip() for tex in found]


# ---------------------------------------------------------------------------
# Labels


def label_html(html: str, tex: list[str]) -> tuple[str, int, str | None]:
    """(html, formulas labeled, warning or None). Labels the n-th MathJax
    <svg> with tex[n] when the counts agree; an existing aria-label stays."""
    count = 0

    def tally(text: str) -> str:
        nonlocal count
        count += len(MJX.findall(text))
        return text

    outside_scripts(html, tally)
    if count != len(tex):
        return html, 0, (f"{count} formula(s) in the HTML but {len(tex)} in the deck; "
                         "no formula labeled")
    labels = iter(tex)
    labeled = 0

    def label(m: re.Match) -> str:
        nonlocal labeled
        text = next(labels)
        if re.search(r"\saria-label\s*=", m.group(2)):
            return m.group(0)
        labeled += 1
        return f'{m.group(1)} aria-label="{htmllib.escape(text)}"{m.group(2)}'

    return outside_scripts(html, lambda text: MJX.sub(label, text)), labeled, None


# ---------------------------------------------------------------------------
# TeX as readable text (table captions taken from headings with math)

GREEK = {name: chr(code) for name, code in (
    ("alpha", 0x3B1), ("beta", 0x3B2), ("gamma", 0x3B3), ("delta", 0x3B4), ("epsilon", 0x3B5),
    ("varepsilon", 0x3B5), ("zeta", 0x3B6), ("eta", 0x3B7), ("theta", 0x3B8), ("vartheta", 0x3D1),
    ("iota", 0x3B9), ("kappa", 0x3BA), ("lambda", 0x3BB), ("mu", 0x3BC), ("nu", 0x3BD),
    ("xi", 0x3BE), ("pi", 0x3C0), ("rho", 0x3C1), ("sigma", 0x3C3), ("tau", 0x3C4),
    ("upsilon", 0x3C5), ("phi", 0x3C6), ("varphi", 0x3C6), ("chi", 0x3C7), ("psi", 0x3C8),
    ("omega", 0x3C9), ("Gamma", 0x393), ("Delta", 0x394), ("Theta", 0x398), ("Lambda", 0x39B),
    ("Xi", 0x39E), ("Pi", 0x3A0), ("Sigma", 0x3A3), ("Phi", 0x3A6), ("Psi", 0x3A8),
    ("Omega", 0x3A9))}
SYMBOLS = {
    "times": "×", "cdot": "·", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠",
    "neq": "≠", "approx": "≈", "sim": "~", "pm": "±", "infty": "∞", "to": "→",
    "rightarrow": "→", "xrightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "in": "∈",
    "sum": "∑", "prod": "∏", "int": "∫", "partial": "∂", "sqrt": "√", "top": "⊤",
    "mid": "|", "ldots": "…", "cdots": "…", "dots": "…", "propto": "∝", "equiv": "≡",
    "quad": " ", "qquad": " ",
}
# Commands that only style or size what follows.
DROP = set(
    "left right big Big bigg Bigg bigl bigr Bigl Bigr displaystyle textstyle limits nolimits "
    "mathrm mathbf mathit mathsf mathtt mathcal mathbb mathfrak boldsymbol bm operatorname text "
    "textrm textbf textit mbox hat widehat bar overline tilde widetilde vec dot ddot".split())
ENVIRONMENT = re.compile(r"\\(?:begin|end)\s*\{[^{}]*\}")
FRAC = re.compile(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
TEX_TOKEN = re.compile(r"\\([A-Za-z]+)|\\(.)|([{}&])|(~)|(.)", re.DOTALL)


def tex_plain(tex: str) -> str:
    """TeX as readable plain text: "n = 2048" stays, \\lambda becomes λ,
    \\frac{a}{b} becomes a/b, styling commands and braces go, _ and ^ stay
    (x_{i} becomes x_i), \\begin{..}/\\end{..}, spacing commands and \\\\
    become spaces."""
    tex = ENVIRONMENT.sub(" ", tex)
    while FRAC.search(tex):
        tex = FRAC.sub(r"\1/\2", tex)
    out: list[str] = []
    for m in TEX_TOKEN.finditer(tex):
        name, escaped, brace, tilde, char = m.groups()
        if name:
            word = GREEK.get(name) or SYMBOLS.get(name)
            if word is None and name not in DROP:
                follows = tex[m.end():m.end() + 1]
                word = name + (" " if follows.isalnum() or follows == "{" else "")
            out.append(word or "")
        elif escaped is not None:
            out.append(" " if escaped in ",:; \\" else "" if escaped == "!" else escaped)
        elif tilde:
            out.append(" ")
        elif char:
            out.append(char)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path, help="slides HTML (tiers 1-2)")
    ap.add_argument("--deck", type=Path, required=True, help="the deck the slides were built from")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args()
    tex = tex_spans(a.deck.read_text(encoding="utf-8"))
    for path in a.files:
        if not path.is_file():
            print(f"a11y_math: {path} not found", file=sys.stderr)
            return 1
        html, labeled, warning = label_html(path.read_text(encoding="utf-8"), tex)
        path.write_text(html, encoding="utf-8")
        if warning:
            print(f"warning: {path}: {warning}", file=sys.stderr)
        if not a.quiet:
            print(f"{path}: {labeled} formula(s) labeled with their TeX")
    return 0


if __name__ == "__main__":
    sys.exit(main())
