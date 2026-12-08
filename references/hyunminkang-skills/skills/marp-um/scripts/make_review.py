#!/usr/bin/env python3
"""Write a deck's review page: every slide beside a comment box, plus Copy feedback.

Usage:
  python3 make_review.py DECK.md --theme themes/umich.css -o DECK_review.html
                         [--slides 3-7 | --pilot] [--stamp "marp-um-build ..."]
  (default -o: DECK_review.html, or DECK_pilot.html with --pilot)

The page renders itself when opened, offline, with the same engine bundle and
options as the tier-3 slides (engine.py): the deck Markdown (comments removed,
images as data URIs) and the theme travel inside it as base64. In the browser
it shows each slide at a readable size with its number, title (each formula
as readable text) and a labelled comment box; it applies the tier-3
viewer's accessibility fixes (viewer.js: formula labels, table captions and
scopes, links in a new tab); it measures every slide with viewer/measure.js
(content bottom and right edge against the slide's padding; the same code
measure_slides.py runs on a tiers 1-2 slides page) and marks the ones that overflow,
lists them at the top, and lists slides whose math failed to render and
list items whose own text wraps onto a second line. It also writes those
results as JSON into a <script id="mu-measured"> element, which
measure_slides.py reads from a headless browser.

Comments are kept in the browser's local storage under the deck name and the
build stamp (the page still works when storage is blocked). "Copy feedback"
copies one line per commented slide, "Slide 12 (Title): comment", after a line
naming the deck; "Download feedback" saves the same text as a .txt file when
the clipboard is blocked.

Read from the deck before its comments are removed, and listed at the top:
  <!-- retyped: page 4 -->            an equation retyped from a source page
  <!-- unverified: reason -->         code output not produced by running it

--slides N-M (or "2,5,9-11") shows only those slides; --pilot picks about five
representative ones: the first slide and the first with display math, code
(with output if possible), a figure and a table, filled up to five in deck
order. The other slides render as empty pages (their directives kept, so page
numbers and inherited classes stay right) and are left off the page. A pilot
page is headed "Pilot review" and is named <deck>_pilot.html (build_deck.py
--pilot), never like the full review page.

As a module: build_review(deck, theme, out, slides=None, pilot=False, stamp=None),
split_slides(md), slide_info(md), pilot_slides(md), parse_slides(spec, total).
"""
from __future__ import annotations

import argparse
import datetime
import html
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
from a11y_math import tex_plain  # noqa: E402
from a11y_tables import TEX  # noqa: E402

PILOT_SIZE = 5
# A thematic break: Marp starts a new slide at each one outside code and lists.
HR = re.compile(r"^( {0,3})([-*_])(?:[ \t]*\2){2,}[ \t]*$")
# Lines a "---" below does not turn into a setext heading (not paragraph text).
NOT_PARAGRAPH = re.compile(r"^ {0,3}(#|>|<|\||[-*+][ \t]|\d{1,9}[.)][ \t])")
LIST_ITEM = re.compile(r"^ {0,3}([-*+]|\d{1,9}[.)])([ \t]|$)")
HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
MARKER = re.compile(r"^<!--\s*(retyped|unverified)\s*:\s*(.*?)\s*-->$", re.DOTALL | re.IGNORECASE)
OUTPUT_LINE = re.compile(r"^\s*(>>?>? |\$ |\[1\])")


# ---------------------------------------------------------------------------
# Slides of the Markdown


def line_kinds(md: str) -> tuple[list[str], list[bool], list[bool]]:
    """The deck's lines, whether each is code, and whether each starts inside
    a comment opened on an earlier line."""
    code: list[bool] = []
    in_comment: list[bool] = []
    for is_code, piece in engine.code_split(md):
        n = piece.count("\n") + 1
        if is_code:
            code += [True] * n
            in_comment += [False] * n
            continue
        spans = [(a, b) for kind, a, b in engine.inline_parts(piece) if kind == "comment"]
        offset = 0
        for line in piece.split("\n"):
            code.append(False)
            in_comment.append(any(a < offset < b for a, b in spans))
            offset += len(line) + 1
    return md.split("\n"), code, in_comment


def front_matter_end(lines: list[str]) -> int:
    """Index of the first line after the front matter (0 without one)."""
    if lines and lines[0].rstrip() == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip() == "---":
                return i + 1
    return 0


def split_slides(md: str) -> list[tuple[int, int]]:
    """Each slide as a [start, end) range of line indexes of md (LF line
    endings), separators and front matter excluded. Follows Marp: any thematic
    break outside code, comments and lists, except a "---" under a paragraph
    line (a setext heading). headingDivider is not followed."""
    lines, code, in_comment = line_kinds(md)
    start = front_matter_end(lines)
    ranges = []
    prev = ""  # the last non-blank line, for indented breaks
    for i in range(start, len(lines)):
        line = lines[i]
        m = HR.match(line)
        if m and not code[i] and not in_comment[i]:
            above = lines[i - 1] if i > start else ""
            paragraph = (above.strip() and not code[i - 1] and not in_comment[i - 1]
                         and not NOT_PARAGRAPH.match(above) and not HR.match(above))
            nested = m.group(1) and (prev[:1].isspace() or LIST_ITEM.match(prev))
            if not (m.group(2) == "-" and paragraph) and not nested:
                ranges.append((start, i))
                start = i + 1
        if line.strip():
            prev = line
    ranges.append((start, len(lines)))
    return ranges


def clean_title(text: str) -> str:
    """A heading as plain text: comments and emphasis marks gone, each formula
    as readable text (a11y_math.tex_plain), as the slides' captions have it."""
    text = re.sub(r"<!--.*?-->", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = TEX.sub(lambda m: tex_plain(next(g for g in m.groups() if g is not None)), text)
    return " ".join(text.split())


def slide_info(md: str) -> list[dict]:
    """Per slide (1-based "n"): its title (the first heading), the retyped and
    unverified markers in its comments, and what it holds (math, code, output,
    figure, table) for --pilot."""
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    lines, code, in_comment = line_kinds(md)
    ranges = split_slides(md)
    slide_of = {}
    for k, (a, b) in enumerate(ranges):
        for i in range(a, b):
            slide_of[i] = k
    info = [{"n": k + 1, "title": "", "retyped": [], "unverified": [], "math": False,
             "code": False, "output": False, "figure": False, "table": False}
            for k in range(len(ranges))]
    for k, (a, b) in enumerate(ranges):
        s = info[k]
        for i in range(a, b):
            line = lines[i]
            if code[i]:
                s["code"] = True
                fence = engine.FENCE.match(line)
                if OUTPUT_LINE.match(line) or (fence and fence.group(2).strip() == "text"):
                    s["output"] = True
                continue
            if in_comment[i]:
                continue
            h = HEADING.match(line)
            if h and not s["title"]:
                s["title"] = clean_title(h.group(1) or "")
            s["math"] = s["math"] or "$$" in line
            s["figure"] = s["figure"] or bool(engine.MD_IMAGE.search(line))
            s["table"] = s["table"] or bool(TABLE_RULE.match(line))
    # markers: comments outside code, by the line they start on
    offset = 0
    for is_code, piece in engine.code_split(md):
        if not is_code:
            for kind, a, b in engine.inline_parts(piece):
                m = MARKER.match(piece[a:b]) if kind == "comment" else None
                k = slide_of.get(md.count("\n", 0, offset + a)) if m else None
                if k is not None:
                    info[k][m.group(1).lower()].append(" ".join(m.group(2).split()))
        offset += len(piece) + 1
    return info


def pilot_slides(md: str) -> list[int]:
    """About five representative slide numbers: the first slide, then the first
    with display math, code (with output if any slide has it), a figure and a
    table; filled up to five in deck order."""
    info = slide_info(md)
    chosen = [1] if info else []
    for wanted in (("math",), ("output", "code"), ("figure",), ("table",)):
        for key in wanted:
            hit = next((s["n"] for s in info if s[key] and s["n"] not in chosen), None)
            if hit:
                chosen.append(hit)
                break
    for s in info:
        if len(chosen) >= PILOT_SIZE:
            break
        if s["n"] not in chosen:
            chosen.append(s["n"])
    return sorted(chosen)


def parse_slides(spec: str, total: int) -> list[int]:
    """Slide numbers from "3-7" or "2,5,9-11"; each must be within 1..total."""
    chosen = set()
    for part in spec.replace(" ", "").split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise ValueError(f"--slides: cannot read '{part}' (use e.g. 3-7 or 2,5,9-11)")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if not 1 <= a <= b <= total:
            raise ValueError(f"--slides: {part} is outside slides 1-{total}")
        chosen.update(range(a, b + 1))
    return sorted(chosen)


def keep_skeleton(text: str) -> str:
    """What stays of a slide left off the page: its comments (after
    strip_comments only directives remain) and global <style> blocks."""
    kept = []
    for kind, a, b in engine.inline_parts(text):
        if kind == "comment":
            kept.append(text[a:b])
        elif kind == "text":
            kept += re.findall(r"<style(?![^>]*\bscoped\b)[^>]*>.*?</style>", text[a:b],
                               re.DOTALL | re.IGNORECASE)
    return "\n\n".join(kept)


def reduce_deck(md: str, shown: list[int]) -> str:
    """md (comments stripped) with every slide not in shown emptied."""
    lines = md.split("\n")
    for k, (a, b) in reversed(list(enumerate(split_slides(md)))):
        if k + 1 not in shown:
            body = keep_skeleton("\n".join(lines[a:b]))
            lines[a:b] = ["", body, ""] if body else [""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# The page


def json_script(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def marker_list(info: list[dict], key: str, shown: list[int], label: str) -> str:
    items = [(s, text) for s in info if s["n"] in shown for text in s[key]]
    hidden = sum(len(s[key]) for s in info if s["n"] not in shown)
    if not items and not hidden:
        return f"<p>{label}: none.</p>"
    out = [f"<p>{label}:</p>", "<ul>"]
    for s, text in items:
        title = f" ({html.escape(s['title'])})" if s["title"] else ""
        out.append(f'<li><a href="#slide-{s["n"]}">Slide {s["n"]}</a>{title}: {html.escape(text)}</li>')
    if hidden:
        out.append(f"<li>{hidden} more on slides not shown on this page</li>")
    out.append("</ul>")
    return "\n".join(out)


def page_html(name: str, title: str, md: str, theme_css: str, data: dict, info: list[dict],
              shown: list[int], pilot: bool = False) -> str:
    engine_js = engine.script_safe(engine.skill_text(engine.VENDOR, "marp-core.bundle.js"),
                                   "engine bundle")
    review_js = engine.script_safe(engine.skill_text(engine.VIEWER, "review.js"), "review.js")
    viewer_js = engine.script_safe(engine.skill_text(engine.VIEWER, "viewer.js"), "viewer.js")
    measure_js = engine.script_safe(engine.skill_text(engine.VIEWER, "measure.js"), "measure.js")
    review_css = engine.skill_text(engine.VIEWER, "review.css")
    total = len(info)
    showing = "all" if len(shown) == total else f"{len(shown)} of"
    kind = "Pilot review" if pilot else "Review"
    esc = engine.escape_html
    return f"""<!DOCTYPE html>
<html lang="{engine.LANG}" data-mu-name="{esc(name)}" data-mu-build="{esc(data['stamp'])}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{kind}: {esc(title)}</title>
<style>{review_css}</style>
</head>
<body>
<a class="mu-skip" href="#mu-slides">Skip to the slides</a>
<header class="mu-head">
<h1>{kind}: {esc(title)}</h1>
<p class="mu-meta">{esc(name)}.md, {esc(data['stamp'])}; showing {showing} {total} slides.</p>
<p>Type a comment beside any slide, then press <strong>Copy feedback</strong> and paste the
text into the chat. Only slides with a comment are copied.</p>
<p id="mu-storage" class="mu-meta"></p>
<div class="mu-actions">
<button type="button" id="mu-copy">Copy feedback</button>
<button type="button" id="mu-download">Download feedback (.txt)</button>
<p id="mu-review-status" role="status" aria-live="polite"></p>
</div>
<div id="mu-fallback" hidden>
<label for="mu-fallback-text">Your feedback (select it all and copy it):</label>
<textarea id="mu-fallback-text" readonly rows="8"></textarea>
</div>
<section class="mu-checks" aria-labelledby="mu-checks-title">
<h2 id="mu-checks-title">Checks</h2>
<div id="mu-check-overflow"><p>Overflow: measuring after the slides render...</p></div>
<div id="mu-check-math"></div>
<div id="mu-check-wrap"></div>
<div id="mu-check-title"></div>
{marker_list(info, "retyped", shown, "Equations retyped from the source (check against the page)")}
{marker_list(info, "unverified", shown, "Code output not verified by running it")}
<div id="mu-check-count"></div>
</section>
<div class="mu-general">
<label for="mu-comment-general">Comments on the whole deck</label>
<textarea id="mu-comment-general" rows="3"></textarea>
</div>
</header>
<div id="mu-rendering" role="status"><p>Rendering the slides...</p>
<noscript><p>This review page draws the slides with JavaScript, which is turned off. Turn it on to review.</p></noscript></div>
<main id="mu-slides" aria-label="Slides" tabindex="-1"></main>
<script type="text/plain" id="mu-markdown" data-mu-engine>{engine.b64(md)}</script>
<script type="text/plain" id="mu-theme" data-mu-engine>{engine.b64(theme_css)}</script>
<script type="application/json" id="mu-review-data">{json_script(data)}</script>
<script data-mu-engine>{engine_js}</script>
<script>{viewer_js}</script>
<script>{measure_js}</script>
<script>{review_js}</script>
</body>
</html>
"""


def build_stamp() -> str:
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    return "marp-um-build " + now.isoformat().replace("+00:00", "Z")


def build_review(deck, theme, out, slides: str | None = None, pilot: bool = False,
                 stamp: str | None = None) -> dict:
    """Write the review page for deck to out; returns {"shown", "total",
    "retyped", "unverified"} (the last two as (slide, text) lists of shown
    slides). Raises ValueError for a bad --slides spec."""
    deck, theme, out = Path(deck), Path(theme), Path(out)
    raw = deck.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    info = slide_info(raw)
    total = len(info)
    if slides:
        shown = parse_slides(slides, total)
    elif pilot:
        shown = pilot_slides(raw)
    else:
        shown = list(range(1, total + 1))
    md = engine.strip_comments(raw)
    if len(split_slides(md)) != total:  # strip_comments keeps slide breaks; a guard
        print("warning: slide count changed when comments were removed; "
              "showing every slide", file=sys.stderr)
        shown = list(range(1, total + 1))
    elif len(shown) < total:
        md = reduce_deck(md, shown)
    if engine.split_fences(md)[-1][0]:
        print("warning: the deck ends inside a code block", file=sys.stderr)
    else:
        md += engine.FORCE_MATHJAX
    md = engine.inline_images(md, deck.parent)
    warnings = []
    if re.search(r"headingDivider\s*:", raw):
        warnings.append("This deck uses headingDivider; slide numbers here count only "
                        "--- breaks and may be off.")
    stamp = stamp or build_stamp()
    title = engine.front_matter_title(raw) or deck.stem
    data = {"deck": deck.stem, "title": title, "stamp": stamp, "total": total, "shown": shown,
            "slides": [{"n": s["n"], "title": s["title"], "retyped": s["retyped"],
                        "unverified": s["unverified"]} for s in info if s["n"] in shown],
            "warnings": warnings}
    out.write_text(page_html(deck.stem, title, md, theme.read_text(encoding="utf-8"), data,
                             info, shown, pilot and not slides), encoding="utf-8")
    pick = [s for s in info if s["n"] in shown]
    return {"shown": shown, "total": total,
            "retyped": [(s["n"], t) for s in pick for t in s["retyped"]],
            "unverified": [(s["n"], t) for s in pick for t in s["unverified"]]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--theme", type=Path, required=True, help="a flat theme CSS file")
    ap.add_argument("-o", "--out", type=Path, help="default: <deck>_review.html next to the deck "
                                                   "(<deck>_pilot.html with --pilot)")
    pick = ap.add_mutually_exclusive_group()
    pick.add_argument("--slides", help="only these slides, e.g. 3-7 or 2,5,9-11")
    pick.add_argument("--pilot", action="store_true", help="about five representative slides")
    ap.add_argument("--stamp", help="build stamp (default: marp-um-build <UTC time>)")
    a = ap.parse_args()
    out = a.out or a.deck.with_name(a.deck.stem + ("_pilot.html" if a.pilot else "_review.html"))
    try:
        r = build_review(a.deck, a.theme, out, a.slides, a.pilot, a.stamp)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(f"review page: {out} ({len(r['shown'])} of {r['total']} slides; "
          f"{len(r['retyped'])} retyped, {len(r['unverified'])} unverified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
