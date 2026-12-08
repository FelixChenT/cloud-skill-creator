#!/usr/bin/env python3
"""Build a Marp deck into slides, student notes, instructor notes and a review page, checked.

Usage:
  python3 build_deck.py DECK.md [--out DIR] [--theme NAME|THEME.css]
                        [--no-notes] [--no-instructor] [--no-review]
                        [--pilot] [--offline] [--engine 1|2|3]
                        [--measure | --no-measure] [--handover] [--json]

Writes, in DIR (default: the deck's folder):
  <deck>.html                    the slides; no comment of any kind reaches them
  <deck>_notes.html              student notes (--no-notes: neither notes file)
  <deck>_notes_instructor.html   instructor notes, with the instructor callouts
                                 (--no-instructor: left out)
  <deck>_review.html             the review page: every slide beside a comment
                                 box, Copy feedback (--no-review: left out)
--pilot writes only the pilot page, <deck>_pilot.html: a review page of
about five representative slides (the chat's pilot stop), named apart from
the full build's <deck>_review.html so that a saved pilot is never taken for
the final review page; the slides and notes are still built, in a temporary
folder, and checked as in a full build.
A full build that passes also writes .<deck>.marp-um.json in DIR (hidden):
the facts package_deck.py puts into the chat's hand-over. --handover writes
the coding agent's hand-over reply to DIR/handover.txt and prints it after
the summary: the files with their absolute paths, tier and reason, slide
count, theme and slide size, overflow and wraps (measured or estimated),
the exact "Unverified output" line, the slides with retyped equations and
their source pages (<!-- retyped: page N -->), the apparent source errors
kept as written (instructor notes that say "kept as in the source") and the
review steps; the agent adds the defaults it chose and what no script knows.

The theme is --theme (a name or a CSS file), else the deck's `theme:`, else
umich. A name is a built-in theme (themes/<name>.css) or <name>.css beside
the deck.

Steps:
  1. check_deck.py: theme, images, code fence labels, $ balance, overflow
     estimate, unverified outputs. An error stops the build here.
  2. The slides with engine.py, in tier 1, 2 or 3 (detected; --engine forces
     one). In tiers 1-2 the HTML then gets, in this order: a11y_slides
     (controller chrome), a11y_css (marp-cli chrome CSS), a11y_math (each
     formula's TeX as its aria-label), a11y_tables (hidden captions, scope),
     inline_images, links_new_tab. A tier-3 page does the same in the browser.
  3. make_notes.py, student and instructor editions (MathJax from a CDN when
     opened; --offline embeds it), then links_new_tab and a11y_tables.
  4. make_review.py, with the same build stamp as the other pages.
  5. The stamp <!-- marp-um-build <UTC time> tier N --> goes into every page.
  6. Measuring (on by default when Chrome, Chromium or Edge is found;
     --no-measure skips it, --measure insists): measure_slides.py opens a
     page in a headless browser and reads what viewer/measure.js (the review
     page's own measuring code) found. Tiers 1-2: a light copy of the
     rendered slides page (no engine, only the measuring code added), in
     seconds. Tier 3: the review page (with --no-review, one in a temporary
     folder), which draws every slide with the engine first. Found: slides
     whose content runs past the slide's padding, list items whose own
     text wraps onto a second line (taller than about 1.6 line heights,
     reported as "bullet wraps"), and slide titles (h1, h2) that wrap the
     same way ("title wraps"). These replace check_deck's overflow
     estimate. Without a browser the estimate stays, marked "estimate only;
     open the review page to measure"; when the browser fails, the summary
     says "measuring failed in <browser>: <reason>; estimate only" (in a
     chat, never retry it: the review page measures when opened). A copy
     of the skill without measure_slides.py keeps the estimate, marked
     "estimate only (measuring not available in this copy of the skill)".
  7. Unverified output: the summary's last line before "Build OK" lists
     the slides with an unverified marker or an output placeholder, and the
     snippets the placeholders name ("Unverified output: slides 7, 12
     (snippets/slide-07.R, snippets/slide-12.R): run fill_outputs.py, then
     rebuild."), to copy into the hand-over as is. A file in snippets/ that
     no placeholder names, or a named snippet that does not exist, is a
     warning.

The tier is the best one found, and the build says why it skipped a better
one (e.g. "tier 1 skipped: marp-cli 4.3.1 (marp-core 4.3.0) found; tier 1
needs marp-cli 4.5.x with marp-core 4.4.x; tier 2: Node v25.2.1").

Checks. Fatal (exit code 1; the pages stay for a look):
  * text of a deck comment in the slides, the review page or the student
    notes (any presenter note in the slides counts);
  * instructor callouts in the student notes;
  * math errors in the slides (tiers 1-2: MathJax's data-mjx-error, and
    unknown commands, which MathJax draws as red text);
  * the notes' TeX differs from the deck's, span for span;
  * a theme or deck-style text color below 4.5:1 on its background;
  * a table without a caption or a header cell without scope;
  * a missing local image, or one a page still names by its local path (an
    <img src>, a CSS url(...), or an image of the deck Markdown that a
    tier-3 page or the review page carries): it breaks once the page moves;
  * the output folder cannot be written (a read-only upload folder): the
    build stops before it starts, asking for --out.
A text color with no background beside it counts as a contrast failure
when it fails on white (a checker that reads one rule at a time assumes
white), for the theme, the deck's styles and the notes.
Warnings: viewer-chrome contrast, a page over 15 MB, a table whose header
row has an empty cell (named by slide; read from the slides in tiers 1-2,
from the notes in tier 3), slides that overflow
(measured, or estimated without a browser), bullets and titles that wrap
(measured), unverified outputs, snippets no placeholder names, and check_deck's other warnings. Checks that
need the rendered slides say "not run (tier 3)" for a tier-3 build; the
review page checks math and overflow in the browser.

The deck is only read, never modified. --json prints the summary as JSON
(its "tier_reason" says why that tier, its "overflow" how the slides were
checked: {"method": "measured" or "estimate", "browser", "slides": [{"slide",
"title", "problem"}], "wraps": [{"slide", "title", "item"}], "titles":
[{"slide", "title", "text"}]}, plus "page" ("slides" or "review") when
measured; an estimate made because measuring failed in a browser also names
that browser and gives the reason as "error"; one made without
measure_slides.py says so in its "note", one made with --no-measure has
"skipped": true; its "kept" lists the instructor notes that say "kept as in
the source" ({"slide", "note"}), its "size" is "16:9" or "4:3"; its "unverified_output"
is check_deck.unverified_outputs: {"slides", "snippets", "orphans",
"missing", "line"}).

As a module: build(deck, out_dir, ..., measure=False) -> summary dict;
measure=None measures when a browser is found, as the command line does.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import html as htmllib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import a11y_css  # noqa: E402
import a11y_math  # noqa: E402
import a11y_slides  # noqa: E402
import a11y_tables  # noqa: E402
import check_css_a11y  # noqa: E402
import check_deck  # noqa: E402
import check_tables  # noqa: E402
import engine  # noqa: E402
import inline_images  # noqa: E402
import links_new_tab  # noqa: E402
import make_notes  # noqa: E402
import make_review  # noqa: E402

try:  # optional: a copy of the skill without it keeps the overflow estimate
    import measure_slides  # noqa: E402
except ImportError:
    measure_slides = None

PAGE_BUDGET = 15 * 2 ** 20  # bytes per HTML file (as in package_deck.py)
# A comment shorter than this (after normalizing) is not searched for in the
# pages: a short author note such as "fix" could match ordinary slide text.
MIN_LEAK_CHARS = 12
NOT_RUN = "not run (tier 3)"
EMPTY_HEADERS = "empty table headers"
ESTIMATE_ONLY = "estimate only; open the review page to measure"
NO_MEASURER = "estimate only (measuring not available in this copy of the skill)"
PRESENTER_NOTE = re.compile(r'<div class="bespoke-marp-note"[^>]*>(.*?)</div>', re.DOTALL)
MJX_ERROR = re.compile(r'data-mjx-error="([^"]*)"')
# MathJax draws a command it does not know as red text; \color{red} colors an
# mstyle node instead, so this marks only unknown commands.
MJX_UNKNOWN = re.compile(r'<g data-mml-node="mtext" fill="red"')
SECTION_ID = re.compile(r'<section\b[^>]*\sid="(\d+)"')
TAG = re.compile(r"<[^>]+>")
MARKDOWN_SCRIPT = re.compile(r'<script type="text/plain" id="mu-markdown"[^>]*>([^<]*)</script>')
# Any "![...](target)" on one line: a safety net for images whose alt text
# engine.MD_IMAGE does not read (brackets nested twice), which Marp still shows.
LOOSE_IMAGE = re.compile(r"!\[[^\n]*?\]\(\s*<?([^)\s>]+)")


class Build:
    """What the build did and found: files, checks, fatal problems and warnings."""

    def __init__(self) -> None:
        self.files: list[str] = []
        self.checks: dict[str, str] = {}
        self.fatal: list[str] = []
        self.warnings: list[str] = []

    def check(self, name: str, problems: list[str], fatal: bool = True) -> None:
        """Record a check: "ok", or its problems as fatal errors or warnings."""
        self.checks[name] = "ok" if not problems else f"{len(problems)} problem(s)"
        (self.fatal if fatal else self.warnings).extend(f"{name}: {p}" for p in problems)


# ---------------------------------------------------------------------------
# Small helpers


def build_stamp() -> str:
    return make_review.build_stamp()  # "marp-um-build <UTC ISO time>"


def add_stamp(page: str, stamp: str, tier: int) -> str:
    """page with <!-- stamp tier N --> right after <head> (never before the
    doctype, which would put the browser in quirks mode)."""
    comment = f"<!-- {stamp} tier {tier} -->"
    m = re.search(r"<head\b[^>]*>", page, re.IGNORECASE) or re.search(r"<!DOCTYPE[^>]*>", page, re.I)
    at = m.end() if m else 0
    return page[:at] + "\n" + comment + page[at:]


def normalized(text: str) -> str:
    """text without Markdown emphasis marks and backslashes, whitespace collapsed:
    a comment and its rendered form compare equal."""
    return " ".join(re.sub(r"[*_`\\]", "", text).split())


def visible_text(page: str) -> str:
    """The page's text outside scripts and styles, tags removed, entities decoded."""
    parts: list[str] = []
    check_css_a11y.outside_scripts(page, lambda t: parts.append(t) or t, also=("style",))
    return normalized(htmllib.unescape(TAG.sub(" ", " ".join(parts))))


def embedded_markdown(page: str) -> str:
    """The deck Markdown a tier-3 slides page or a review page carries (base64)."""
    m = MARKDOWN_SCRIPT.search(page)
    return base64.b64decode(m.group(1).strip()).decode("utf-8") if m else ""


def deck_comments(md: str, heading_divider: int | None) -> list[tuple[int, str]]:
    """(slide, comment body) for every comment of the deck that is not a Marp
    directive: the text that must reach no slide."""
    _, body = check_deck.front_matter(md)
    found = []
    for number, slide in enumerate(check_deck.split_slides(body, heading_divider), 1):
        for comment in check_deck.comments(slide):
            if check_deck.comment_kind(comment) != "directive":
                found.append((number, comment))
    return found


def leaks(page: str, comments: list[tuple[int, str]]) -> list[str]:
    """Comment text that shows up in page: presenter notes (tiers 1-2), comments
    left in the embedded Markdown (tier 3, review page), or a comment's text."""
    problems = []
    notes = [n for n in PRESENTER_NOTE.findall(page) if TAG.sub("", n).strip()]
    if notes:
        problems.append(f"{len(notes)} presenter note(s) in the page")
    md = embedded_markdown(page)
    if md and engine.strip_comments(md) != md.replace("\r\n", "\n"):
        problems.append("the embedded deck still holds comments")
    text = visible_text(page) + " " + normalized(md)
    for slide, comment in comments:
        body = normalized(comment)
        if len(body) >= MIN_LEAK_CHARS and body in text:
            problems.append(f"slide {slide}: comment text in the page: \"{body[:60]}\"")
    return problems


def math_errors(page: str) -> list[str]:
    """MathJax errors and unknown commands in a tiers 1-2 slides page, with
    their slide numbers."""
    found = []

    def scan(text: str) -> str:
        hits = [(m.start(), htmllib.unescape(m.group(1))) for m in MJX_ERROR.finditer(text)]
        hits += [(m.start(), "a command MathJax does not know (drawn as red text)")
                 for m in MJX_UNKNOWN.finditer(text)]
        for at, what in sorted(hits):
            slides = SECTION_ID.findall(text, 0, at)
            found.append(f"{'slide ' + slides[-1] if slides else 'a slide'}: {what}")
        return text

    check_css_a11y.outside_scripts(page, scan)
    return found


def contrast(page: str, paper: str, extra_rules=(), theme_only: bool = False) -> tuple[list[str], list[str]]:
    """(errors, warnings) of check_css_a11y for the page's styles plus extra rules
    (theme and deck rules are errors, also a color stated with no background that
    fails on white; viewer chrome gives warnings, unless theme_only)."""
    rules = [r for css in check_css_a11y.style_blocks(page) for r in check_css_a11y.css_rules(css)]
    r = check_css_a11y.check_rules(rules + list(extra_rules), paper, theme_only=theme_only,
                                   require_background=True)
    return r["errors"], r["warnings"]


def relative_images(page: str) -> list[str]:
    """Local image paths a built page still names, which break once the page
    leaves its folder: src/poster attributes and CSS url(...) outside scripts
    and code, and every image of the deck Markdown a tier-3 slides page or a
    review page carries (Markdown images, also those LOOSE_IMAGE finds, and
    CSS url(...))."""
    found: list[str] = []

    def scan(text: str) -> str:
        for m in inline_images.ATTRIBUTE.finditer(text):
            found.append(m.group(2) if m.group(2) is not None else m.group(3))
        found.extend(m.group(3) for m in inline_images.CSS_URL.finditer(text))
        return text

    check_css_a11y.outside_scripts(page, scan, ("pre", "code"))
    md = embedded_markdown(page)
    if md:
        found += engine.image_refs(md)
        for code, seg in engine.code_split(md):
            if not code:
                found += [m.group(1) for kind, a, b in engine.inline_parts(seg) if kind == "text"
                          for m in LOOSE_IMAGE.finditer(seg[a:b])]
    refs = {htmllib.unescape(t).strip().strip("<>") for t in found}
    return sorted(r for r in refs if r and not inline_images.NOT_LOCAL.match(r))


def check_images(b: Build, label: str, page: str, missing=()) -> None:
    """The fatal image check of one page: images not found, and local paths left."""
    missing = list(dict.fromkeys(missing))  # once per image, however often the page uses it
    left = [r for r in relative_images(page) if r not in missing]
    b.check(f"images ({label})", [f"image not found: {m}" for m in missing] +
            [f"image left as a local path (breaks once the page moves): {r}" for r in left])


def writable(folder: Path) -> bool:
    """Whether files can be created in folder (made if missing)."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def table_problems(page: str) -> list[str]:
    r = check_tables.table_problems(page)
    problems = []
    if r["no_caption"]:
        problems.append(f"{r['no_caption']} of {r['tables']} table(s) without a caption")
    if r["no_scope"]:
        problems.append(f"{r['no_scope']} header cell(s) without scope")
    return problems


def empty_header_problems(page: str) -> list[str]:
    """A warning per table whose header row has an empty cell, naming its slide."""
    return [check_tables.empty_header_warning(n) for n in check_tables.empty_headers(page)]


def write(path: Path, page: str, b: Build) -> None:
    path.write_text(page, encoding="utf-8")
    b.files.append(str(path))
    if len(page.encode("utf-8")) > PAGE_BUDGET:
        b.warnings.append(f"size: {path.name} is {len(page.encode('utf-8')) / 2 ** 20:.1f} MB, over "
                          f"{PAGE_BUDGET // 2 ** 20} MB: shrink or crop large images")


def run_step(b: Build, name: str, fn, *args, **kwargs):
    """fn(*args, **kwargs), with a script's sys.exit(message) recorded as fatal."""
    try:
        return fn(*args, **kwargs)
    except SystemExit as e:
        if e.code not in (None, 0):
            b.fatal.append(f"{name}: {e.code}")
            b.checks[name] = "failed"
        return None


# ---------------------------------------------------------------------------
# The steps


def post_process_slides(page: str, md: str, theme_css: str, deck_dir: Path,
                        b: Build) -> tuple[str, list[str]]:
    """The tiers 1-2 accessibility fixes, images and links, in the documented
    order; returns the page and the local images that were not found."""
    page, _, warnings = a11y_slides.fix_html(page, theme_css)
    b.warnings += [f"a11y_slides: {w}" for w in warnings]
    page, warnings = a11y_css.fix_html(page, theme_css)
    b.warnings += [f"a11y_css: {w}" for w in warnings]
    page, _, warning = a11y_math.label_html(page, a11y_math.tex_spans(md))
    if warning:
        b.warnings.append(f"math labels: {warning}")
    page, _ = a11y_tables.fix_html(page, "hidden")
    page, _, missing = inline_images.inline_html(page, [deck_dir])
    page, _ = links_new_tab.fix_html(page)
    return page, missing


def build_slides(deck: Path, md: str, theme: Path, out: Path, tier: int | None, stamp: str,
                 comments: list, b: Build) -> int | None:
    theme_css = theme.read_text(encoding="utf-8")
    tier = run_step(b, "render", engine.render, deck, theme, out, tier)
    if tier is None:
        return None
    page = out.read_text(encoding="utf-8")
    missing: list[str] = []
    if tier in (1, 2):
        page, missing = post_process_slides(page, md, theme_css, deck.parent, b)
    page = add_stamp(page, stamp, tier)
    write(out, page, b)

    check_images(b, "slides", page, missing)
    b.check("comments in slides", leaks(page, comments))
    paper = (check_css_a11y.theme_colors(theme_css) or ("#ffffff", ""))[0]
    if tier == 3:
        b.checks["math errors (slides)"] = NOT_RUN
        b.checks["tables (slides)"] = NOT_RUN
        b.checks[EMPTY_HEADERS] = NOT_RUN  # the notes check it, when built
        # the theme and the deck's own <style> rules travel inside the page as data
        deck_rules = [r for css in [theme_css] + check_css_a11y.style_blocks(engine.strip_comments(md))
                      for r in check_css_a11y.css_rules(css)]
        errors, warnings = contrast(page, paper, deck_rules)
    else:
        b.check("math errors (slides)", math_errors(page))
        b.check("tables (slides)", table_problems(page))
        b.check(EMPTY_HEADERS, empty_header_problems(page), fatal=False)
        errors, warnings = contrast(page, paper)
    b.check("contrast (slides)", errors)
    b.check("chrome contrast (slides)", warnings, fatal=False)
    return tier


def build_notes(deck: Path, theme: Path, out: Path, edition: str, offline: bool, stamp: str,
                tier: int, comments: list, b: Build) -> None:
    name = f"notes ({edition})"
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        stats = run_step(b, name, make_notes.build_notes, deck, theme, out, edition, offline)
    # make_notes warns once per edition; check_deck already reports missing alt text
    for line in err.getvalue().splitlines():
        warning = f"notes: {line.strip().removeprefix('warning: ')}"
        if line.strip() and "no alt text" not in line and warning not in b.warnings:
            b.warnings.append(warning)
    if stats is None:
        if out.is_file():
            b.files.append(str(out))
        return
    page = out.read_text(encoding="utf-8")
    page, _ = a11y_tables.fix_html(page, "visible")
    page, _ = links_new_tab.fix_html(page)
    page = add_stamp(page, stamp, tier)
    write(out, page, b)
    # again on the final page: the fixes above must not touch the math
    _, problems = make_notes.check_math(deck, page, edition)
    b.check(f"math ({edition} notes)", problems)
    b.check(f"tables ({edition} notes)", table_problems(page))
    if b.checks.get(EMPTY_HEADERS) == NOT_RUN:  # a tier-3 build: the notes have the tables
        b.check(EMPTY_HEADERS, empty_header_problems(page), fatal=False)
    check_images(b, f"{edition} notes", page)
    if edition == "student":
        callouts = make_notes.count_callouts(page)
        b.check("callouts in student notes",
                [f"{callouts} instructor callout(s)"] if callouts else [])
        b.check("comments in student notes", leaks(page, comments))
    # every rule of the notes is the notes' own (their "chrome" is their content)
    paper = (check_css_a11y.theme_colors(theme.read_text(encoding="utf-8")) or ("#ffffff", ""))[0]
    errors, _ = contrast(page, paper, theme_only=True)
    b.check(f"contrast ({edition} notes)", errors)


def build_review(deck: Path, theme: Path, out: Path, pilot: bool, stamp: str, tier: int | None,
                 comments: list, b: Build) -> None:
    result = run_step(b, "review", make_review.build_review, deck, theme, out, pilot=pilot, stamp=stamp)
    if result is None:
        return
    page = add_stamp(out.read_text(encoding="utf-8"), stamp, tier or 3)
    write(out, page, b)
    check_images(b, "review page", page)
    b.check("comments in review page", leaks(page, comments))


def build_pages(deck: Path, md: str, theme: Path, out_dir: Path, tier: int | None, stamp: str,
                comments: list, b: Build, notes: bool, instructor: bool, offline: bool) -> int | None:
    """The slides and the notes editions asked for; returns the tier used (None
    when the slides could not be rendered)."""
    used = build_slides(deck, md, theme, out_dir / f"{deck.stem}.html", tier, stamp, comments, b)
    if used is not None and notes:
        build_notes(deck, theme, out_dir / f"{deck.stem}_notes.html", "student", offline, stamp,
                    used, comments, b)
        if instructor:
            build_notes(deck, theme, out_dir / f"{deck.stem}_notes_instructor.html", "instructor",
                        offline, stamp, used, comments, b)
    return used


def build(deck: Path, out_dir: Path, theme_choice: str | None = None, notes: bool = True,
          instructor: bool = True, review: bool = True, pilot: bool = False, offline: bool = False,
          tier: int | None = None, measure: bool | None = False) -> dict:
    """Run the whole build; returns the summary (see summary()). measure: True
    measures the slides in a headless browser (the estimate stays, with a
    warning, when none is found), None measures when a browser is found,
    False keeps check_deck's estimate."""
    b = Build()
    md = deck.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    report = check_deck.check_deck(md, deck.parent, theme_choice)
    fields, _ = check_deck.front_matter(md)
    divider = (fields or {}).get("headingDivider", "")
    heading_divider = int(divider) if divider.isdigit() else None
    result = {"deck": str(deck), "slides": report["slides"], "tier": None, "tier_reason": None,
              "theme": report["theme"]["name"], "stamp": None, "unverified": report["unverified"],
              "retyped": report["retyped"], "kept": report["kept"], "size": report["size"],
              "overflow": None}
    b.warnings += [f"check_deck: {w}" for w in report["warnings"]]
    b.warnings += [f"unverified output, slide {u['slide']}: {u['reason']}" for u in report["unverified"]]
    outputs = check_deck.unverified_outputs(md, deck.parent)
    result["unverified_output"] = outputs
    b.warnings += [f"snippets: {p} fills no placeholder, so it is not unverified output and "
                   "fill_outputs.py never runs it: delete it, or add its placeholder"
                   for p in outputs["orphans"]]
    b.warnings += [f"snippets: a placeholder names {p}, which does not exist" for p in outputs["missing"]]
    if report["errors"]:
        b.check("check_deck", report["errors"])
        return summary(result, b)
    b.checks["check_deck"] = "ok"
    theme = Path(report["theme"]["file"])
    if tier == 1 and not engine.TIER1_CLI.search(engine.tool_output(["marp", "--version"])):
        b.fatal.append("render: --engine 1 needs marp-cli 4.5.x with marp-core 4.4.x on PATH "
                       f"(found: {engine.tool_output(['marp', '--version']).strip() or 'none'})")
        return summary(result, b)
    if tier is None:
        tier, result["tier_reason"] = engine.explain_tier()
    else:
        result["tier_reason"] = f"tier {tier} chosen with --engine {tier}"

    stem = deck.stem
    wanted = {"": not pilot, "_notes": notes and not pilot, "_review": review and not pilot,
              "_pilot": pilot, "_notes_instructor": notes and instructor and not pilot}
    names = [f"{stem}{suffix}.html" for suffix, on in wanted.items() if on]
    locked = [n for n in names if (out_dir / n).exists() and not os.access(out_dir / n, os.W_OK)]
    if not writable(out_dir) or locked:
        b.fatal.append(f"output: cannot write to {out_dir / locked[0] if locked else out_dir} "
                       "(read-only?): pass --out <writable folder>")
        return summary(result, b)
    stamp = build_stamp()
    result["stamp"] = stamp
    comments = deck_comments(md, heading_divider)
    if pilot:
        # only the review page is handed over, but the slides and notes are built
        # and checked as in a full build, in a folder that is then deleted
        with tempfile.TemporaryDirectory(prefix="marp-um-pilot-") as tmp:
            result["tier"] = build_pages(deck, md, theme, Path(tmp), tier, stamp, comments, b,
                                         notes, instructor, offline)
            b.files = []
            build_review(deck, theme, out_dir / pilot_name(stem), True, stamp, result["tier"],
                         comments, b)
            result["pilot"] = True
            slides_page = Path(tmp) / f"{stem}.html" if result["tier"] in (1, 2) else None
            check_overflow(deck, theme, out_dir / pilot_name(stem), report, measure, result, b,
                           slides_page, set(make_review.pilot_slides(md)))
        return summary(result, b)

    used = build_pages(deck, md, theme, out_dir, tier, stamp, comments, b, notes, instructor, offline)
    result["tier"] = used
    if used is None:
        return summary(result, b)
    if review:
        build_review(deck, theme, out_dir / f"{stem}_review.html", False, stamp, used, comments, b)
    check_overflow(deck, theme, out_dir / f"{stem}_review.html" if review else None, report,
                   measure, result, b, out_dir / f"{stem}.html" if used in (1, 2) else None)
    s = summary(result, b)
    if s["ok"]:
        write_facts(out_dir, s)
    return s


def check_overflow(deck: Path, theme: Path, review_page: Path | None, report: dict,
                   measure: bool | None, result: dict, b: Build, slides_page: Path | None = None,
                   only: set | None = None) -> None:
    """Measure the slides in a headless browser, or keep check_deck's estimate;
    sets result["overflow"], the checks and the warnings. Tiers 1-2 measure the
    rendered slides page (slides_page) through its light copy, in seconds; tier
    3 measures the review page (made in a temporary folder when there is none),
    which draws every slide first. only: the slide numbers to report (a
    pilot's)."""
    titles = {o["slide"]: o["heading"] for o in report["overflow"]}
    browser = measure_slides.find_browser() if measure is not False and measure_slides else None
    measured = None
    failed = None
    if browser:
        try:
            if slides_page is not None and slides_page.is_file():
                measured = measure_slides.measure(slides_page, browser)
            elif review_page is not None and review_page.is_file():
                measured = measure_slides.measure(review_page, browser)
            else:
                with tempfile.TemporaryDirectory(prefix="marp-um-measure-") as tmp:
                    page = Path(tmp) / f"{deck.stem}_review.html"
                    with contextlib.redirect_stderr(io.StringIO()):
                        make_review.build_review(deck, theme, page)
                    measured = measure_slides.measure(page, browser)
        except (measure_slides.MeasureError, OSError, ValueError, SystemExit) as e:
            failed = str(e) or e.__class__.__name__
            b.warnings.append(f"measuring failed in {Path(browser).name}: {failed}; estimate only")
    if measured is not None and only is not None:
        measured = {**measured, **{k: [x for x in measured.get(k, []) if x[0] in only]
                                   for k in ("overflow", "wraps", "titles", "math")}}
    if measured is None:
        over = [o for o in report["overflow"] if o["over"]]
        state = f"{len(over)} slide(s) may overflow" if over else "ok"
        if measure_slides is None:
            b.checks["overflow estimate"] = f"{state}; {NO_MEASURER}"
            if measure:
                b.warnings.append(f"measure: {NO_MEASURER}")
        else:
            b.checks["overflow estimate"] = f"{state} ({ESTIMATE_ONLY})"
            if measure and not browser:
                b.warnings.append(f"measure: no Chrome, Chromium or Edge found ({ESTIMATE_ONLY})")
        result["overflow"] = {"method": "estimate",
                              "browser": Path(browser).name if failed else None,
                              "error": failed,
                              "note": NO_MEASURER if measure_slides is None else None,
                              "skipped": measure is False,
                              "slides": [{"slide": o["slide"], "title": o["heading"],
                                          "problem": f"~{o['estimate']}px of {o['budget']}px"}
                                         for o in over],
                              "wraps": [], "titles": []}
        return
    # the measurement replaces the estimate's warnings
    b.warnings = [w for w in b.warnings if not re.match(r"check_deck: slide \d+: may overflow", w)]
    slides = [{"slide": n, "title": titles.get(n, ""), "problem": text} for n, text in measured["overflow"]]
    wraps = [{"slide": n, "title": titles.get(n, ""), "item": text} for n, text in measured["wraps"]]
    heads = [{"slide": n, "title": titles.get(n, ""), "text": text}
             for n, text in measured.get("titles", [])]
    b.warnings += [f"overflow, slide {o['slide']} ({o['title'][:60]}): {o['problem']}" for o in slides]
    b.warnings += [f"bullet wraps, slide {w['slide']} ({w['title'][:60]}): {w['item']}" for w in wraps]
    b.warnings += [f"title wraps, slide {h['slide']}: {h['text']}" for h in heads]
    name = Path(measured["browser"]).name
    b.checks["overflow (measured)"] = f"{len(slides)} slide(s) overflow" if slides else "ok"
    b.checks["bullet wraps (measured)"] = f"{len(wraps)} bullet(s) wrap" if wraps else "ok"
    b.checks["title wraps (measured)"] = f"{len(heads)} title(s) wrap" if heads else "ok"
    result["overflow"] = {"method": "measured", "browser": name, "slides": slides, "wraps": wraps,
                          "titles": heads, "page": measured.get("page", "review")}


# ---------------------------------------------------------------------------
# The hand-over


TIER_MEANS = {1: "marp-cli rendered the slides at build time",
              2: "Node rendered the slides at build time with the bundled Marp engine",
              3: "the slides draw themselves when opened"}
TIER3_CANVAS = ("Tier 3: Canvas shows these slides only after a rebuild where Node is installed, "
                "or as the file the slides' Save rendered copy button saves.")


def pilot_name(stem: str) -> str:
    """The pilot page's file name: a review page of a few slides, never named
    like the full build's <deck>_review.html."""
    return f"{stem}_pilot.html"


def facts_file(folder: Path, stem: str) -> Path:
    """The build record package_deck.py reads: hidden, next to the HTML files."""
    return Path(folder) / f".{stem}.marp-um.json"


FACT_KEYS = ("deck", "slides", "tier", "tier_reason", "theme", "size", "stamp", "files", "overflow",
             "unverified_output", "retyped", "kept", "warnings", "pilot")


def write_facts(folder: Path, s: dict) -> None:
    """Keep the summary's hand-over facts next to the HTML files, for
    package_deck.py (never fatal: a folder that takes the pages takes it too)."""
    try:
        facts_file(folder, Path(s["deck"]).stem).write_text(
            json.dumps({k: s.get(k) for k in FACT_KEYS}, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    except OSError:
        pass


def overflow_lines(o: dict | None) -> list[str]:
    """The hand-over's overflow and wraps lines for a summary's "overflow"."""
    if not o:
        return ["Overflow and wraps: not known (no build record; rebuild with build_deck.py "
                "to measure)."]
    found = [f"- overflow, slide {x['slide']} ({x['title'][:60]}): {x['problem']}" for x in o["slides"]]
    if o["method"] == "measured":
        found += [f"- bullet wraps, slide {x['slide']} ({x['title'][:60]}): {x['item']}" for x in o["wraps"]]
        found += [f"- title wraps, slide {x['slide']}: {x['text']}" for x in o.get("titles", [])]
        if not found:
            return [f"Overflow and wraps: measured in {o['browser']}, none left."]
        return [f"Overflow and wraps: measured in {o['browser']}; left on the slides:", *found]
    why = (f"measuring failed in {o['browser']}: {o['error']}" if o.get("error")
           else o["note"] if o.get("note") else "not measured: built with --no-measure"
           if o.get("skipped") else "no browser here")
    head = (f"Overflow and wraps: estimate only ({why}); the review page measures them when "
            "opened.")
    return [head] + ([f"Slides that may overflow: {', '.join(str(x['slide']) for x in o['slides'])}."]
                     if o["slides"] else [])


def fact_lines(s: dict) -> list[str]:
    """The facts every hand-over carries after its first lines: overflow and
    wraps, unverified output, retyped equations, source errors kept."""
    lines = overflow_lines(s.get("overflow"))
    unverified = s.get("unverified_output") or {}
    lines.append(unverified.get("line") or "Unverified output: none.")
    pages: dict[int, list[str]] = {}
    for r in s.get("retyped") or []:
        pages.setdefault(r["slide"], []).append(r["source"] or "page not given")
    if pages:
        lines.append("Retyped equations (check them against the source): " + ", ".join(
            f"slide {n} ({'; '.join(dict.fromkeys(p))})" for n, p in sorted(pages.items())) + ".")
    kept = s.get("kept") or []
    if kept:
        lines.append("Apparent source errors kept as written:")
        lines += [f"- slide {k['slide']}: {k['note']}" for k in kept]
    return lines


def size_warnings(s: dict) -> list[str]:
    return [w for w in s.get("warnings") or [] if w.startswith("size: ")]


def handover_agent(s: dict, out_dir: Path) -> str:
    """The coding agent's hand-over reply, from a build summary: the files with
    their absolute paths and the facts the build knows."""
    deck = Path(s["deck"])
    stem = deck.stem
    out_dir = Path(out_dir).resolve()
    if s.get("pilot"):
        return "\n".join([
            f"Pilot of {deck.name}: theme {s['theme']}, {s.get('size') or '16:9'}.",
            f"- {out_dir / pilot_name(stem)}: the pilot page (about five slides; the full "
            f"build's review page will be {stem}_review.html); comment beside any slide, press "
            "Copy feedback, paste the text here",
            *fact_lines(s)]) + "\n"
    built = {Path(f).name for f in s.get("files") or []}
    what = [(f"{stem}.html", "the slides"),
            (f"{stem}_notes.html", "student notes (fine to post)"),
            (f"{stem}_notes_instructor.html", "instructor notes (not for students)"),
            (f"{stem}_review.html", "review page; comment beside any slide, press Copy feedback, "
                                    "paste the text here")]
    lines = [f"Built {deck.name}: {s['slides']} slides, theme {s['theme']}, {s.get('size') or '16:9'}.",
             f"- {deck}: the source; edit it, then rebuild"]
    lines += [f"- {out_dir / name}: {text}" for name, text in what if name in built]
    tier = s.get("tier")
    lines.append(f"Engine tier {tier} ({TIER_MEANS.get(tier, 'not built')}); {s.get('tier_reason')}.")
    if tier == 3:
        lines.append(TIER3_CANVAS)
    lines += fact_lines(s)
    lines += [f"Warning: {w[6:]}" for w in size_warnings(s)]
    if f"{stem}_review.html" in built:
        lines.append(f"To review: open {out_dir / (stem + '_review.html')}, comment beside any "
                     "slide, press Copy feedback, paste the text here.")
    return "\n".join(lines) + "\n"


def handover_chat(s: dict, html_name: str, zip_name: str, html_mb: float, zip_mb: float,
                  link=None, warnings=()) -> str:
    """The chat's hand-over reply: the two downloads and the facts the build
    knows. link(name) -> how to name a download (a sandbox link in ChatGPT)."""
    link = link or (lambda name: name)
    stem = Path(html_name).stem
    tier = s.get("tier")
    lines = [
        "Download these two files:",
        f"1. {link(html_name)} ({html_mb:.1f} MB): the slides; open in a browser (arrow keys, "
        "f = full screen).",
        f"2. {link(zip_name)} ({zip_mb:.1f} MB): the slides, student notes, instructor notes, "
        "review page,",
        "   the .md source, images and theme. Unzip and open the folder in VS Code",
        "   to edit; bring the zip back to a chat for changes.",
        "",
        f"Built with engine tier {tier} ({TIER_MEANS.get(tier, 'tier not known')}), "
        f"{s['slides']} slides, theme {s['theme']}, {s.get('size') or '16:9'}.",
    ]
    if s.get("tier_reason"):
        lines.append(f"Engine: {s['tier_reason']}.")
    if tier == 3:
        lines.append(TIER3_CANVAS)
    lines += fact_lines(s)
    lines += [f"Warning: {w}" for w in warnings]
    lines.append(f"To review: open {stem}_review.html from the zip, type a comment beside any "
                 "slide, press Copy feedback, and paste the text here.")
    return "\n".join(lines) + "\n"


def summary(result: dict, b: Build) -> dict:
    """{"deck", "slides", "tier", "tier_reason", "theme", "size", "stamp",
    "files", "checks", "fatal", "warnings", "unverified", "unverified_output",
    "retyped", "kept", "overflow", "ok"}."""
    return {**result, "files": b.files, "checks": b.checks, "fatal": b.fatal,
            "warnings": b.warnings, "ok": not b.fatal}


def print_summary(s: dict) -> None:
    if s.get("pilot"):
        what = "pilot page" + (f" (slides and notes checked in tier {s['tier']})"
                                      if s["tier"] else "")
    elif s["tier"]:
        what = f"tier {s['tier']}" + (" (the slides draw themselves when opened)" if s["tier"] == 3 else "")
    else:
        what = "not built"
    print(f"{Path(s['deck']).name}: {s['slides']} slides, theme {s['theme']}, {what}")
    if s.get("tier_reason"):
        print(f"  engine: tier {s['tier'] or '-'}; {s['tier_reason']}")
    o = s.get("overflow")
    if o and o["method"] == "measured":
        page = "the slides page" if o.get("page") == "slides" else "the review page"
        print(f"  overflow: measured in {o['browser']} (headless, {page}): {len(o['slides'])} slide(s) overflow, "
              f"{len(o['wraps'])} bullet(s) wrap, {len(o.get('titles', []))} title(s) wrap")
    elif o and o.get("error"):
        print(f"  overflow: measuring failed in {o['browser']}: {o['error']}; estimate only: "
              f"{len(o['slides'])} slide(s) may overflow (do not retry: the review page measures "
              "every slide when opened)")
    elif o and o.get("note"):
        print(f"  overflow: {o['note']}: {len(o['slides'])} slide(s) may overflow")
    elif o:
        print(f"  overflow: {ESTIMATE_ONLY} (no browser used): {len(o['slides'])} slide(s) may overflow")
    for f in s["files"]:
        print(f"  wrote {f}")
    for name, state in s["checks"].items():
        print(f"  check {name}: {state}")
    for w in s["warnings"]:
        print(f"  warning: {w}")
    for e in s["fatal"]:
        print(f"  FATAL {e}")
    if s.get("unverified_output"):
        print(s["unverified_output"]["line"])
    print("Build OK." if s["ok"] else f"Build FAILED: {len(s['fatal'])} fatal problem(s).")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--out", type=Path, help="output folder (default: the deck's folder)")
    ap.add_argument("--theme", help="theme name or CSS file (default: the deck's theme:, else umich)")
    ap.add_argument("--no-notes", action="store_true", help="no student or instructor notes")
    ap.add_argument("--no-instructor", action="store_true", help="no instructor notes")
    ap.add_argument("--no-review", action="store_true", help="no review page")
    ap.add_argument("--pilot", action="store_true",
                    help="only the pilot page <deck>_pilot.html: a review page of about five "
                         "representative slides")
    ap.add_argument("--offline", action="store_true", help="embed MathJax in the notes (about 2.3 MB)")
    ap.add_argument("--engine", type=int, choices=(1, 2, 3), help="force a tier (default: detect)")
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--measure", dest="measure", action="store_true", default=None,
                     help="measure overflow and wrapped bullets in a headless browser "
                          "(default: when Chrome, Chromium or Edge is found)")
    how.add_argument("--no-measure", dest="measure", action="store_false",
                     help="keep check_deck's overflow estimate")
    ap.set_defaults(measure=None)
    ap.add_argument("--handover", action="store_true",
                    help="write the coding agent's hand-over reply to <out>/handover.txt and print it")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    a = ap.parse_args()
    if not a.deck.is_file():
        print(f"build_deck: {a.deck} not found", file=sys.stderr)
        return 1
    deck = a.deck.resolve()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"  # also for any Python a step starts
    out_dir = (a.out or deck.parent).resolve()
    s = build(deck, out_dir, a.theme, not a.no_notes, not a.no_instructor,
              not a.no_review, a.pilot, a.offline, a.engine, a.measure)
    text = handover_agent(s, out_dir) if a.handover and s["ok"] else ""
    if text:
        (out_dir / "handover.txt").write_text(text, encoding="utf-8")
        s["handover"] = str(out_dir / "handover.txt")
    if a.json:
        print(json.dumps(s, indent=2, ensure_ascii=False))
    else:
        print_summary(s)
        if text:
            print(f"\nHand-over (also in {out_dir / 'handover.txt'}; paste it as your reply, then "
                  "add the defaults you chose and anything the scripts cannot know):\n")
            print(text, end="")
        elif a.handover:
            print("No hand-over: the build failed.")
    return 0 if s["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
