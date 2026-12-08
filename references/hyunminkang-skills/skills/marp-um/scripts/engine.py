#!/usr/bin/env python3
"""Render a Marp deck to slides HTML with the best engine tier available.

Usage:
  python3 engine.py DECK.md --theme themes/umich.css -o OUT.html [--engine 1|2|3]

Tiers (the same rendering options in each: MathJax, unicode emoji, inline SVG,
marp-core's default HTML allowlist, the theme passed here in place of the
deck's own `theme:`):
  1  marp-cli 4.5.x with marp-core 4.4.x on PATH (`marp --version` decides);
     any other marp version is skipped
  2  node >= 18: scripts/render_node.js with the vendored marp-core 4.4.0
     bundle, in marp-cli's bespoke template (same viewer as tier 1)
  3  no node: a self-rendering page holding the deck (base64), its images
     (data URIs), the theme and the same engine bundle; it renders when
     opened, offline, with scripts/viewer/ as its viewer

Every tier renders a temporary copy of the deck with all comments removed
except Marp directives (strip_comments), written next to the deck so that
relative image paths resolve (in a read-only folder: to a temporary folder,
with the deck's local images), and deleted afterwards. The deck itself is never
modified. Prints the tier used. A bundled .js file is also found as <name>.txt
in case a host renames it.

As a module: strip_comments(md), detect_tier(), render(md, theme, out, tier),
image_refs(md) (Markdown images and CSS url(...) targets), inline_images(md, base).
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "_vendor"
VIEWER = HERE / "viewer"

# Keys a Marp directive comment may set (optionally with a "_" prefix, which
# scopes it to one slide). A comment reaches Marp when it is exactly "fit" or
# when it reads as YAML "key: value" lines (each key may continue on more
# indented lines, as in "style: |" blocks) with at least one of these keys; of
# such a comment only the lines of these keys are kept.
# "transition" is left out on purpose: transitions are off in every tier, and
# marp-cli would then show a kept transition comment as a presenter note.
DIRECTIVES = {
    "theme", "paginate", "header", "footer", "class", "backgroundColor",
    "backgroundImage", "backgroundPosition", "backgroundRepeat", "backgroundSize",
    "color", "size", "math", "style", "headingDivider", "lang",
    "marp", "title", "description", "author", "image", "url", "keywords",
}
DIRECTIVE_LINE = re.compile(r"^_?([A-Za-z]+)\s*:(\s.*)?$")
# Any YAML "key: value" line (Marp reads a comment that is all such lines as YAML).
KEY_LINE = re.compile(r"^[^\s#:\-][^:]*:(\s|$)")
FENCE = re.compile(r"^[ \t]*(?:>[ \t]?)*[ \t]*(`{3,}|~{3,})(.*)$")
COMMENT_END = "-->"
SHORT_COMMENTS = ("<!-->", "<!--->")  # complete comments in CommonMark
BLANK_LINE = re.compile(r"\n[ \t]*\n")
# Lines a removed comment may sit between without a blank line taking its place:
# table rows, list items, block quotes, HTML, headings and indented lines.
NOT_PARAGRAPH = re.compile(r"^(\||[-*+][ \t]|\d{1,9}[.)][ \t]|>|<|#|[ \t])")
LIST_ITEM = re.compile(r"^ {0,3}([-*+]|\d{1,9}[.)])([ \t]|$)")

# Options shared by every tier; render_node.js and the tier-3 page get the
# same ones from the engine bundle (tools/marp_bundles/entry.js).
MARP_OPTIONS = {"math": "mathjax", "emoji": {"shortcode": True, "unicode": False}}
# Appended to the rendered copy: the last global directive wins, so a deck's own
# "math: katex" cannot switch a tier to KaTeX (CDN fonts; not in the bundle).
FORCE_MATHJAX = "\n\n<!-- math: mathjax -->\n"
LANG = "en"
TIER1_CLI = re.compile(r"marp-cli v4\.5\.\d+\b.*marp-core v4\.4\.\d+\b")
MIN_NODE = 18

# With JavaScript off, the tier-3 page says so and its saved copy shows every
# slide, one below the other, without the toolbar.
NOSCRIPT_CSS = ("body { overflow: auto; } #mu-deck { position: static; } "
                "#mu-deck svg[data-marpit-svg] { display: block; position: static; width: 100%; "
                "height: auto; margin-bottom: 16px; } "
                ".mu-toolbar, #mu-status > p:first-child, .mu-bar { display: none; }")
NOSCRIPT_TEXT = ("These slides are drawn by JavaScript, which is turned off. Turn it on, or open "
                 "the file that the &quot;Save rendered copy&quot; button saves.")

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".gif": "image/gif", ".svg": "image/svg+xml", ".webp": "image/webp"}
# ![alt](path "title") and ![bg right:40% fit](path); <path> may be in angle
# brackets. As in CommonMark, the alt text may hold balanced brackets (one level:
# "x on [0, 1]") and escaped ones.
MD_IMAGE = re.compile(r"(!\[(?:\\.|[^\[\]\n\\]|\[(?:\\.|[^\[\]\n\\])*\])*\]\(\s*)"
                      r"(<[^>\n]+>|[^)\s]+)((?:\s+\"[^\"\n]*\")?\s*\))")
# url(x), url("x") or url('x') (also with &quot; / &#39;) in a directive such as
# _backgroundImage, a <style> block or a style attribute.
CSS_URL = re.compile(r"""(url\(\s*)(&quot;|&#39;|["']|)([^"'()\s&]+)(\2\s*\))""", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Comments


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip())


def directive_body(body: str) -> str | None:
    """The part of a comment body that must reach Marp, or None for none of it.

    "fit" stays. A body of YAML "key: value" lines (a key may continue on more
    indented lines, as in "style: |" blocks) keeps the lines of its directive
    keys, unchanged when it has no other keys; any other body is dropped.
    """
    lines = body.split("\n")
    # A key on the opening "<!--" line ("<!-- _class: lead\n_paginate: true -->")
    # sits at the same YAML level as the lines below it.
    lines[0] = lines[0].lstrip()
    content = [ln for ln in lines if ln.strip()]
    if [ln.strip() for ln in content] == ["fit"]:
        return body
    if not content:
        return None
    base = indent_of(content[0])
    kept: list[str] = []
    owner = None  # whether the key of the current lines is a directive
    for line in lines:
        if not line.strip():
            if owner:  # may sit inside a "|" block
                kept.append(line)
            continue
        if indent_of(line) < base or (indent_of(line) > base and owner is None):
            return None
        if indent_of(line) == base:
            if line.strip().startswith("#"):  # a YAML comment
                continue
            if not KEY_LINE.match(line.strip()):
                return None
            m = DIRECTIVE_LINE.match(line.strip())
            owner = bool(m and m.group(1) in DIRECTIVES)
        if owner:
            kept.append(line)
    if not any(ln.strip() for ln in kept):
        return None
    if [ln for ln in kept if ln.strip()] == content:
        return body
    return "\n" + "\n".join(kept).strip("\n") + "\n"


def split_fences(md: str) -> list[tuple[bool, str]]:
    """The deck as (is_code, text) segments; fenced code blocks (also inside
    blockquotes and lists) are code segments, everything else is text."""
    segments: list[tuple[bool, str]] = []
    buf: list[str] = []
    fence = ""  # the opening fence while inside a code block
    for line in md.split("\n"):
        m = FENCE.match(line)
        if not fence and m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            if buf:
                segments.append((False, "\n".join(buf)))
            buf, fence = [line], m.group(1)
        elif fence and m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                and not m.group(2).strip():
            buf.append(line)
            segments.append((True, "\n".join(buf)))
            buf, fence = [], ""
        else:
            buf.append(line)
    if buf or not segments:
        segments.append((bool(fence), "\n".join(buf)))
    return segments


def split_indented(text: str, state: dict) -> list[tuple[bool, str]]:
    """One text segment as (is_code, text) pieces; indented code blocks (4+
    spaces after a blank line, outside lists and comments) are code pieces.
    state carries "in_list" and "in_comment" from one segment to the next."""
    pieces: list[tuple[bool, str]] = []
    buf: list[str] = []
    code = False
    in_list, in_comment = state["in_list"], state["in_comment"]
    blank_before = True
    for line in text.split("\n"):
        blank = not line.strip()
        wide = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip()) >= 4
        if code and not blank and not wide:
            code = False
            pieces.append((True, "\n".join(buf)))
            buf = []
        elif not code and not in_comment and not blank and wide and blank_before and not in_list:
            if buf:
                pieces.append((False, "\n".join(buf)))
            buf, code = [], True
        if not code and not blank:
            if LIST_ITEM.match(line):
                in_list = True
            elif blank_before and not line[:1].isspace():
                in_list = False
            elif re.match(r"(#|---|\*\*\*|___)", line):
                in_list = False
            # an open comment's indented lines are not code (CommonMark HTML block 2)
            for m in re.finditer(r"<!--(?:-?>)?|-->", line):
                in_comment = m.group(0) == "<!--" or (in_comment and m.group(0) != "-->")
        blank_before = blank
        buf.append(line)
    pieces.append((code, "\n".join(buf)))
    state.update(in_list=in_list, in_comment=in_comment)
    return pieces


def code_split(md: str) -> list[tuple[bool, str]]:
    """The deck as (is_code, text) pieces: fenced and indented code blocks are code."""
    pieces: list[tuple[bool, str]] = []
    state = {"in_list": False, "in_comment": False}
    for code, seg in split_fences(md):
        if code:
            pieces.append((True, seg))
            if not seg[:1].isspace():  # a fence at the margin ends a list
                state["in_list"] = False
        else:
            pieces += split_indented(seg, state)
    return pieces


def inline_parts(text: str) -> list[tuple[str, int, int]]:
    """text cut into ("text" | "code" | "comment", start, end) pieces: inline
    code spans (closed within their paragraph, or the backticks are literal)
    and HTML comments, with the plain text between them."""
    parts: list[tuple[str, int, int]] = []
    plain = i = 0
    while i < len(text):
        if text[i] == "`":
            run = len(text[i:]) - len(text[i:].lstrip("`"))
            blank = BLANK_LINE.search(text, i)
            close = re.compile(r"(?<!`)" + "`" * run + r"(?!`)").search(
                text, i + run, blank.start() if blank else len(text))
            if not close:
                i += run
                continue
            kind, end = "code", close.end()
        elif text.startswith("<!--", i):
            short = next((c for c in SHORT_COMMENTS if text.startswith(c, i)), None)
            end = i + len(short) - len(COMMENT_END) if short else text.find(COMMENT_END, i + 4)
            kind, end = "comment", len(text) if end < 0 else end + len(COMMENT_END)
        else:
            i += 1
            continue
        parts += [("text", plain, i), (kind, i, end)]
        plain = i = end
    parts.append(("text", plain, len(text)))
    return [p for p in parts if p[2] > p[1]]


def strip_text(text: str) -> str:
    """Remove the non-directive comments of one text segment.

    A comment alone on its line(s) takes its lines with it. A blank line takes
    its place only when the line below is paragraph text and the line above is
    text that would otherwise run on into it (a paragraph, a table row, a list
    item or a block quote, but not an HTML block or a heading); between two
    table rows, list items or HTML lines the lines just close up. A comment
    inside a line is cut out. Of a directive comment that also holds other
    keys, only the directive lines stay.
    """
    comments = [(start, end) for kind, start, end in inline_parts(text) if kind == "comment"]
    for start, end in reversed(comments):
        closed = end - start >= 7 and text.startswith(COMMENT_END, end - len(COMMENT_END))
        kept = directive_body(text[start + 4:end - len(COMMENT_END)]) if closed else None
        if kept is not None:
            text = text[:start + 4] + kept + text[end - len(COMMENT_END):]
            continue
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        line_end = len(text) if line_end < 0 else line_end
        if text[line_start:start].strip() or text[end:line_end].strip():
            text = text[:start] + text[end:]
            continue
        before = text[:line_start - 1].rsplit("\n", 1)[-1] if line_start else ""
        after = text[line_end + 1:].split("\n", 1)[0] if line_end < len(text) else ""
        runs_on = before.strip() and not before.lstrip().startswith(("<", "#"))
        keep = "\n" if runs_on and after.strip() and not NOT_PARAGRAPH.match(after) else ""
        text = text[:line_start] + keep + text[line_end + 1:]
    return text


def strip_comments(md: str) -> str:
    """The deck with every HTML comment removed except Marp directives and
    <!-- fit -->; comments inside fenced, indented or inline code are left alone.
    Line endings become LF."""
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(seg if code else strip_text(seg) for code, seg in code_split(md))


# ---------------------------------------------------------------------------
# Tiers


def tool_output(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def detect_tier() -> int:
    """1 for marp-cli 4.5.x / marp-core 4.4.x on PATH, 2 for node >= 18, else 3."""
    return explain_tier()[0]


def explain_tier() -> tuple[int, str]:
    """(the tier detect_tier() picks, why), e.g. (2, "tier 1 skipped: marp-cli
    4.3.1 (marp-core 4.3.0) found; tier 1 needs marp-cli 4.5.x with marp-core
    4.4.x; tier 2: Node v25.2.1")."""
    version = tool_output(["marp", "--version"]) if shutil.which("marp") else ""
    if TIER1_CLI.search(version):
        return 1, f"tier 1: {' '.join(version.split())}"
    if not shutil.which("marp"):
        cli = "no marp-cli on PATH"
    else:
        found = re.findall(r"marp-(cli|core) v(\d+\.\d+\.\d+)", version)
        names = dict(found)
        what = (f"marp-cli {names['cli']}" if "cli" in names else "a 'marp' program") + \
            (f" (marp-core {names['core']})" if "core" in names else "")
        cli = f"{what} found; tier 1 needs marp-cli 4.5.x with marp-core 4.4.x"
    node = tool_output(["node", "--version"]).strip() if shutil.which("node") else ""
    m = re.match(r"v(\d+)\.", node)
    if m and int(m.group(1)) >= MIN_NODE:
        return 2, f"tier 1 skipped: {cli}; tier 2: Node {node}"
    why = f"Node {node} found; tier 2 needs Node {MIN_NODE} or newer" if node else "no Node on PATH"
    return 3, f"tier 1 skipped: {cli}; tier 2 skipped: {why}; tier 3: the page renders itself when opened"


def theme_name(css: str) -> str:
    m = re.search(r"@theme\s+([^\s*]+)", css)
    if not m:
        sys.exit("The theme CSS has no '/* @theme name */' comment.")
    return m.group(1)


def run_tool(tier: int, cmd: list[str]) -> None:
    """Run a tier's program; one that cannot be started ends with a one-line message."""
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except OSError as e:
        works = detect_tier()
        works = 3 if works == tier else works
        sys.exit(f"Tier {tier} needs the program '{cmd[0]}', which could not be run "
                 f"({e.strerror or e}); tier {works} works here (--engine {works}, or no --engine).")


def render_tier1(deck: Path, theme: Path, out: Path) -> None:
    """marp-cli with the shared options in a config file."""
    config = {"options": MARP_OPTIONS, "lang": LANG, "bespoke": {"transition": False}}
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "marp-um.config.json"
        cfg.write_text(json.dumps(config), encoding="utf-8")
        name = theme_name(theme.read_text(encoding="utf-8"))
        run_tool(1, ["marp", "--no-stdin", "--config-file", str(cfg), "--theme-set", str(theme),
                     "--theme", name, "-o", str(out), str(deck)])


def render_tier2(deck: Path, theme: Path, out: Path) -> None:
    # node runs the script by its path whatever its extension (render_node.js.txt too)
    run_tool(2, ["node", str(skill_file(HERE, "render_node.js")), str(deck), str(theme), str(out)])


def skill_file(folder: Path, name: str) -> Path:
    """folder/name, or folder/name.txt (in case a host renames a .js file)."""
    for candidate in (folder / name, folder / (name + ".txt")):
        if candidate.is_file():
            return candidate
    sys.exit(f"Missing {folder / name} (or {name}.txt).")


def skill_text(folder: Path, name: str) -> str:
    return skill_file(folder, name).read_text(encoding="utf-8")


def script_safe(code: str, label: str) -> str:
    """code ready to sit inside <script>...</script>: '<!--' and '<script' become
    '\\x3C!--' and '\\x3Cscript' (the same characters in the JavaScript strings
    and regular expressions where they occur), so the HTML parser cannot enter
    its script-escaped states and end the element somewhere else."""
    if re.search(r"</script", code, re.IGNORECASE):
        sys.exit(f"The {label} contains '</script' and cannot be inlined.")

    def escape(m: re.Match) -> str:
        slashes = m.group(1)  # after an odd count, the last one escapes "<": drop it
        return slashes[:len(slashes) // 2 * 2] + "\\x3C" + m.group(2)

    return re.sub(r"(\\*)<(!--|script)", escape, code, flags=re.IGNORECASE)


def local_image(target: str, base: Path) -> Path | None:
    """The file a Markdown image target names, or None for a URL."""
    if re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", target, re.IGNORECASE):
        return None
    return base / target.split("#")[0].split("?")[0]


def map_images(md: str, fn) -> str:
    """md with fn(match of MD_IMAGE) in place of each image outside code."""
    def outside_code(text: str) -> str:
        return "".join(MD_IMAGE.sub(fn, text[a:b]) if kind == "text" else text[a:b]
                       for kind, a, b in inline_parts(text))

    return "\n".join(seg if code else outside_code(seg) for code, seg in code_split(md))


def map_css_urls(md: str, fn) -> str:
    """md with fn(match of CSS_URL) in place of each url(...) outside code: in
    text, <style> blocks and (directive) comments alike."""
    def outside_code(text: str) -> str:
        return "".join(text[a:b] if kind == "code" else CSS_URL.sub(fn, text[a:b])
                       for kind, a, b in inline_parts(text))

    return "\n".join(seg if code else outside_code(seg) for code, seg in code_split(md))


def image_refs(md: str) -> list[str]:
    """The target of every image outside code: Markdown images, then CSS url(...).
    Strip the comments first (strip_comments) to get only what reaches the slides."""
    found: list[str] = []

    def collect(m: re.Match, group: int) -> str:
        found.append(m.group(group).strip("<>"))
        return m.group(0)

    map_images(md, lambda m: collect(m, 2))
    map_css_urls(md, lambda m: collect(m, 3))
    return found


def inline_images(md: str, base: Path) -> str:
    """Images with local paths become data URIs: Markdown images and CSS url(...)
    targets (background-image directives, <style> blocks); code is left alone."""
    def data_uri(target: str) -> str | None:
        path = local_image(target, base)
        if path is None:
            return None
        kind = IMAGE_TYPES.get(path.suffix.lower())
        if not kind or not path.is_file():
            print(f"warning: image not inlined: {target}", file=sys.stderr)
            return None
        return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"

    def md_image(m: re.Match) -> str:
        uri = data_uri(m.group(2).strip("<>"))
        return f"{m.group(1)}{uri}{m.group(3)}" if uri else m.group(0)

    def css_url(m: re.Match) -> str:
        uri = data_uri(m.group(3))
        return f"{m.group(1)}{m.group(2)}{uri}{m.group(4)}" if uri else m.group(0)

    return map_images(map_css_urls(md, css_url), md_image)


def copy_images(md: str, base: Path, folder: Path) -> None:
    """Copy the deck's local images (those inside its folder) to folder, same layout."""
    for target in image_refs(md):
        path = local_image(target, base)
        if path is not None and path.is_file():
            rel = Path(os.path.relpath(path.resolve(), base.resolve()))
            if not rel.is_absolute() and rel.parts[0] != "..":
                (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, folder / rel)


@contextlib.contextmanager
def rendered_copy(deck: Path, md: str):
    """The path of a temporary copy of md next to the deck, so that relative image
    paths resolve; in a read-only folder (e.g. Claude.ai's uploads), a copy in a
    temporary folder that also holds the deck's local images. Deleted afterwards."""
    try:
        fd, tmp = tempfile.mkstemp(prefix=f"{deck.stem}.marp-um-", suffix=".md", dir=deck.parent)
    except OSError:
        with tempfile.TemporaryDirectory(prefix="marp-um-") as folder:
            copy_images(md, deck.parent, Path(folder))
            (Path(folder) / deck.name).write_text(md, encoding="utf-8")
            yield Path(folder) / deck.name
        return
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(md)
        yield Path(tmp)
    finally:
        os.unlink(tmp)


def front_matter_title(md: str) -> str | None:
    m = re.match(r"---\n(.*?)\n---\n", md, re.DOTALL)
    t = m and re.search(r"^title:\s*(.+?)\s*$", m.group(1), re.MULTILINE)
    return t.group(1).strip("\"'") if t else None


def b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def render_tier3(md: str, base: Path, theme: Path, out: Path, name: str) -> None:
    """A page that renders the deck in the browser when opened."""
    engine = script_safe(skill_text(VENDOR, "marp-core.bundle.js"), "engine bundle")
    viewer_js = script_safe(skill_text(VIEWER, "viewer.js"), "viewer.js")
    title = front_matter_title(md) or name
    page = f"""<!DOCTYPE html>
<html lang="{LANG}" data-mu-name="{escape_html(name)}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,height=device-height,initial-scale=1.0">
<title>{escape_html(title)}</title>
<style>{skill_text(VIEWER, "viewer.css")}</style>
<noscript><style>{NOSCRIPT_CSS}</style></noscript>
</head>
<body>
<div id="mu-status" role="status" aria-live="polite" data-mu-engine><p>Rendering the slides...</p><div class="mu-bar"><span></span></div><noscript><p>{NOSCRIPT_TEXT}</p></noscript></div>
<main id="mu-deck" aria-label="Slides"></main>
<script type="text/plain" id="mu-markdown" data-mu-engine>{b64(inline_images(md, base))}</script>
<script type="text/plain" id="mu-theme" data-mu-engine>{b64(theme.read_text(encoding="utf-8"))}</script>
<script data-mu-engine>{engine}</script>
<script>{viewer_js}</script>
</body>
</html>
"""
    out.write_text(page, encoding="utf-8")


def escape_html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def render(md_path, theme_css_path, out_html, tier: int | None = None) -> int:
    """Render md_path to out_html with the theme; returns the tier used."""
    deck, theme, out = Path(md_path).resolve(), Path(theme_css_path).resolve(), Path(out_html).resolve()
    tier = tier or detect_tier()
    md = strip_comments(deck.read_text(encoding="utf-8"))
    if split_fences(md)[-1][0]:
        print("warning: the deck ends inside a code block; its math: directive stays as is",
              file=sys.stderr)
    else:
        md += FORCE_MATHJAX
    if tier == 3:
        render_tier3(md, deck.parent, theme, out, deck.stem)
        return tier
    with rendered_copy(deck, md) as tmp:
        try:
            (render_tier1 if tier == 1 else render_tier2)(tmp, theme, out)
        except subprocess.CalledProcessError as e:
            sys.exit(f"Tier {tier} rendering failed:\n{e.stderr or e.stdout}")
    return tier


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--theme", type=Path, required=True, help="a flat theme CSS file, e.g. themes/umich.css")
    ap.add_argument("-o", "--out", type=Path, required=True, help="the slides HTML to write")
    ap.add_argument("--engine", type=int, choices=(1, 2, 3), help="force a tier (default: detect)")
    a = ap.parse_args()
    tier = render(a.deck, a.theme, a.out, a.engine)
    print(f"tier {tier}: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
