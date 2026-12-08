#!/usr/bin/env python3
"""Package a built deck as two downloads: <deck>.zip (everything) and <deck>.html.

Usage:
  python3 package_deck.py DECK.md --out OUTDIR [--notes HANDOVER.md]
                          [--html-dir DIR] [--theme NAME_OR_CSS]

Writes, in OUTDIR:
  <deck>.zip    a folder <deck>/ holding the deck .md, the slides HTML, the
                student and instructor notes, the review page (if built), the
                images the deck uses, snippets/ and fill_outputs.py (when
                snippets/ exists), the deck's verification and figure
                sources (below), slides_profile.yaml (if present), the
                theme's CSS file, .vscode/settings.json registering that theme
                for the VS Code Marp preview, and a README (what each file is,
                how to view, edit and rebuild, which slides have unverified
                output and how to fill it, plus the hand-over notes)
  <deck>.html   the slides, to open with one click

The built HTML files are taken from --html-dir (default: the deck's folder);
the slides HTML must exist, a missing notes file is a warning. The theme is
--theme (a CSS file, or a name looked up in the skill's themes/ and then
next to the deck, as build_deck.py does), else the deck's `theme:`; when the
two differ, the README's rebuild command says --theme. The README says
whether the notes load MathJax from the web or carry it (--offline). The
pilot page <deck>_pilot.html (left by the pilot stop) is removed from
OUTDIR, and so is a <deck>_review.html there when OUTDIR is not where the
HTML files were built: the zip holds the current review page. Warns when an HTML file is over
15 MB or the zip over 50 MB. Entries are sorted and time-stamped 1980-01-01,
so unchanged inputs give a byte-identical zip. No skill script goes in the zip
except fill_outputs.py. A copy of the skill without fill_outputs.py still
packages snippets/, with a warning, and the README says where to download
fill_outputs.py and how to run it. The deck itself is only read.

The hand-over: it writes the chat's hand-over reply to handover.txt in the
deck's folder (not OUTDIR, whose files a chat may offer as downloads) and
prints it: the two downloads with their sizes (as sandbox links when OUTDIR
is under /mnt/data, ChatGPT's folder), engine tier and reason, slide count,
theme and slide size, overflow and wraps as measured or estimated, the exact
"Unverified output" line, the slides with retyped equations and their source
pages, the apparent source errors kept as written (instructor notes that say
"kept as in the source"), package warnings and the review steps. Tier,
reason and overflow come from the build record build_deck.py leaves next to
the HTML files (.<deck>.marp-um.json, matched by build stamp); without it
the tier comes from the slides' stamp and overflow is "not known". The same
facts open the README's "## Notes from the build".

The hand-over notes (--notes, optional: the defaults the agent chose and
what no script knows) go under the README's "## Notes from the
build", after the facts: their headings are demoted to nest there (the shallowest becomes
###), and a "Files" (or "Downloads") section or a "Download these two
files:" list in them is dropped, since the README lists the files already.
The command prints the deck's unverified output in one line
(check_deck.unverified_outputs), the same line build_deck.py prints.

Verification and figure sources: the script files next to the deck (.R .r
.py .sh .cpp .cc .c .h .hpp .jl .m, and .js unless it is a build output:
*.min.js, *.bundle.js, or a .js beside a .ts of the same name), and the
folders code/, runs/, snippets/ and figures-src/ whichever exist, with all
their files except build outputs and caches (hidden files and folders,
__pycache__, node_modules, build/, dist/, *.dSYM, compiled objects and
executables such as .o .obj .so .dylib .dll .exe .class .pyc, and programs
without an extension that are compiled binaries). A file named like one of
the skill's own scripts is never taken (fill_outputs.py excepted).

As a module: package(deck, out, notes="", html_dir=None, theme=None) -> dict
({"zip", "html", "files", "warnings", "unverified", "handover",
"handover_text"}).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_deck  # noqa: E402
import engine  # noqa: E402

CHATGPT_FOLDER = "/mnt/data"
STAMP_TIER = re.compile(r"marp-um-build [0-9T:.Z+-]+ tier (\d)")

THEMES = HERE.parent / "themes"
SOURCE_FOLDERS = ("code", "runs", "snippets", "figures-src")
SOURCE_SUFFIXES = {".r", ".py", ".sh", ".cpp", ".cc", ".c", ".h", ".hpp", ".jl", ".m", ".js"}
BUILD_DIRS = {"__pycache__", "node_modules", "build", "dist", ".Rproj.user"}
BUILD_SUFFIXES = {".o", ".obj", ".a", ".so", ".dylib", ".dll", ".exe", ".class", ".pyc", ".pyo",
                  ".lib", ".pdb", ".ilk"}
# Compiled programs: ELF, Mach-O (both byte orders, 32/64-bit, universal), PE.
BINARY_MAGIC = (b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe",
                b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"MZ")
HTML_BUDGET = 15 * 2 ** 20
ZIP_BUDGET = 50 * 2 ** 20
STAMP = re.compile(r"marp-um-build [0-9T:.Z+-]+")
# The notes load MathJax from this CDN unless they were built with --offline.
CDN_MATHJAX = re.compile(r'<script\b[^>]*\ssrc="https://cdn\.jsdelivr\.net/npm/mathjax')
# Where to get fill_outputs.py when a copy of the skill has none.
FILL_OUTPUTS_URL = "https://github.com/hyunminkang/skills/tree/main/skills/marp-um/scripts"


def front_matter(md: str) -> str:
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(\n|$)", md, re.DOTALL)
    return m.group(1) if m else ""


def deck_theme(md: str) -> str:
    """The theme the deck's front matter names ("" when it names none)."""
    m = re.search(r"^theme:\s*[\"']?([\w.-]+)", front_matter(md), re.MULTILINE)
    return m.group(1) if m else ""


def find_theme(md: str, deck_dir: Path, choice: str | None) -> Path:
    """The theme CSS file: --theme as a path or a name, else the deck's theme:."""
    if choice and choice.endswith(".css"):
        path = Path(choice)
        if not path.is_file():
            sys.exit(f"No theme file {path}.")
        return path
    name = choice or deck_theme(md) or "umich"
    # the order build_deck.py (check_deck.resolve_theme) uses: built-in first
    for path in (THEMES / f"{name}.css", deck_dir / f"{name}.css"):
        if path.is_file():
            return path
    sys.exit(f"No theme '{name}': not {deck_dir / (name + '.css')} nor {THEMES / (name + '.css')}.")


def referenced_images(md: str, deck_dir: Path) -> tuple[list[str], list[str]]:
    """Local files the deck shows as images, relative to its folder (Markdown
    images, and url(...) in directives and styles; not those in plain
    comments), plus warnings for those that are missing or outside the folder."""
    found, warnings = set(), []
    for target in engine.image_refs(engine.strip_comments(md)):
        path = engine.local_image(target.strip(), deck_dir)
        if path is None:
            continue
        rel = Path(os.path.relpath(path.resolve(), deck_dir.resolve()))
        if rel.parts[:1] == ("..",) or rel.is_absolute():
            warnings.append(f"image outside the deck folder, not packaged: {target}")
        elif not path.is_file():
            warnings.append(f"image missing, not packaged: {target}")
        else:
            found.add(rel.as_posix())
    return sorted(found), sorted(set(warnings))


def folder_files(folder: Path, base: Path) -> list[str]:
    """Files under folder, relative to base, without build outputs and caches
    (see build_output)."""
    out = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(base)
        if p.is_file() and not build_output(p, rel.relative_to(folder.relative_to(base))):
            out.append(rel.as_posix())
    return out


def build_output(path: Path, rel: Path) -> bool:
    """Whether a file (rel: its path inside the folder searched) is a build
    output or a cache rather than a source: hidden, inside __pycache__,
    node_modules, build/, dist/ or a .dSYM bundle, a compiled object or
    executable by its suffix, or a compiled binary by its first bytes."""
    if any(part.startswith(".") or part in BUILD_DIRS or part.endswith(".dSYM")
           for part in rel.parts):
        return True
    if path.suffix.lower() in BUILD_SUFFIXES:
        return True
    try:
        with path.open("rb") as f:
            head = f.read(512)
    except OSError:
        return True
    return head.startswith(BINARY_MAGIC) and b"\0" in head


def skill_script_names() -> set[str]:
    """Names of the skill's own scripts, which never go into a zip."""
    return {p.name for p in HERE.iterdir() if p.is_file()} - {"fill_outputs.py"}


def source_files(deck_dir: Path) -> list[str]:
    """The deck's verification and figure sources, relative to its folder:
    script files beside the deck and the files of code/, runs/, snippets/
    and figures-src/ (see the module docstring)."""
    skill = skill_script_names()
    found = []
    for p in sorted(deck_dir.iterdir()):
        suffix = p.suffix.lower()
        if not p.is_file() or suffix not in SOURCE_SUFFIXES or p.name in skill:
            continue
        if p.name.startswith(".") or build_output(p, Path(p.name)):
            continue
        if suffix == ".js" and (p.name.endswith((".min.js", ".bundle.js"))
                                or p.with_suffix(".ts").is_file()):
            continue
        found.append(p.name)
    for name in SOURCE_FOLDERS:
        if (deck_dir / name).is_dir():
            found += [rel for rel in folder_files(deck_dir / name, deck_dir)
                      if Path(rel).name not in skill]
    return found


def readme(title: str, stem: str, theme: str, names: set[str], images: list[str], stamp: str,
           tier3: bool, notes: str, deck_theme: str | None = None, math: str | None = None,
           unverified: list[int] | None = None) -> str:
    """The zip's README.md. deck_theme: when the build used another theme than
    the deck's, the theme the deck names ("" for none); math: "web" or "inside"
    for where the notes get their math renderer (None without notes);
    unverified: the slides with unverified output."""
    def has(name: str) -> bool:
        return name in names or any(n.startswith(name + "/") for n in names)

    describe = [
        (f"{stem}.html", "the slides; open it in a browser"),
        (f"{stem}_notes.html", "student notes: the slides as a readable page, with math "
                               "and code; fine to post for students"),
        (f"{stem}_notes_instructor.html", "instructor notes: the student notes plus the "
                                          "instructor callouts (notes, timing, questions and "
                                          "answers, pitfalls, background, unverified "
                                          "outputs); do not post it for students"),
        (f"{stem}_review.html", "review page: a comment box beside each slide, overflow and "
                                "math checks, and Copy feedback"),
        (f"{stem}.md", "the deck source (plain Marp Markdown); edit this, then rebuild"),
        (f"{theme}.css", f"the `{theme}` theme"),
        ("snippets", "code whose output on the slides is not verified yet"),
        ("fill_outputs.py", "runs `snippets/` and pastes the real output into the deck"),
        ("code", "the programs the slides show; `run_all.sh` (if present) compiles and "
                 "runs them"),
        ("runs", "the runs that verified the slides' code: the session scripts, in slide "
                 "order, with their full output"),
        ("figures-src", "the sources the figures are drawn from"),
        ("slides_profile.yaml", "the course profile (audience, languages, style choices)"),
        (".vscode/settings.json", "registers the theme for the VS Code Marp preview"),
    ]
    lines = [f"# {title}", "", f"Built by the marp-um skill ({stamp})." if stamp
             else "Built by the marp-um skill.", "", "## Files", ""]
    folders = ("snippets", "code", "runs", "figures-src")
    for name, what in describe:
        if has(name):
            lines.append(f"- `{name}{'/' if name in folders else ''}`: {what}")
    scripts = sorted(n for n in names if "/" not in n and Path(n).suffix.lower() in SOURCE_SUFFIXES
                     and n != "fill_outputs.py")
    if scripts:
        lines.append(f"- {', '.join(f'`{n}`' for n in scripts)}: the scripts beside the deck that "
                     "draw its figures or check its code; run them from this folder")
    if images:
        where = sorted({p.split("/")[0] + "/" if "/" in p else p for p in images})
        lines.append(f"- {', '.join(f'`{w}`' for w in where)}: the figures the deck uses")
    lines += [
        "- `README.md`: this file",
        "",
        "## View",
        "",
        f"- Open `{stem}.html` in a browser: arrow keys, Space or a click move between "
        "slides; `f` is full screen, `o` the overview.",
        "- The notes and the review page open the same way.",
    ]
    if math == "web":
        lines.append("- The notes load their math renderer from the web when opened (the slides "
                     "need no network).")
    elif math == "inside":
        lines.append("- The notes carry their own math renderer (built with `--offline`): no "
                     "file here needs a network.")
    if tier3:
        lines += [
            f"- This `{stem}.html` draws its slides when it is opened (it was built "
            "without Node). For Canvas, which reads files without running them, post "
            "either a rebuild made where Node is installed, or the file the "
            "**Save rendered copy** button saves.",
        ]
    flags = (f" --theme {theme}" if deck_theme is not None else "") + \
        (" --offline" if math == "inside" else "")
    lines += [
        "",
        "## Edit in VS Code",
        "",
        "1. Install the **Marp for VS Code** extension.",
        "2. **File → Open Folder** and choose this folder (not just the `.md` file).",
        "3. Trust the folder when asked: VS Code reads the theme setting in "
        "`.vscode/settings.json` only from a trusted folder.",
        f"4. Open `{stem}.md` and its preview (**Open Preview to the Side**).",
        "",
        "- The preview is close to the built slides, not identical: rebuild to see the "
        "real output.",
        "- Comments such as `<!-- note: ... -->` never reach the slides; the callouts "
        "(`note:`, `timing:`, `ask:`, `answer:`, `pitfall:`, `background:`) go to the "
        "instructor notes, and plain comments stay in the `.md` only.",
        "",
        "## Rebuild",
        "",
        "- In a chat: upload this zip together with the marp-um skill and ask for a "
        "rebuild or for changes (paste the review page's feedback to apply it).",
        f"- With the skill on your computer: `python3 <skill folder>/scripts/build_deck.py "
        f"{stem}.md{flags}`.",
    ]
    if deck_theme is not None:
        deck_has = f"not the deck's own `theme: {deck_theme}`" if deck_theme else \
            "while the deck names none (the default is `umich`)"
        lines.append(f"- These files use the `{theme}` theme, {deck_has}: keep `--theme {theme}` "
                     f"when rebuilding. The VS Code preview follows the deck's `theme:` line; "
                     f"set it to `theme: {theme}` to preview with this theme.")
    if has("snippets") or unverified:
        lines += ["", "## Fill in unverified output", ""]
        if unverified:
            lines.append(f"- Slide{'s' if len(unverified) > 1 else ''} with output the build "
                         f"could not produce: {', '.join(str(n) for n in unverified)}.")
        if not has("fill_outputs.py"):
            lines += [
                "- `fill_outputs.py` is not in this zip (the copy of the skill that built it "
                "has none). Download `fill_outputs.py` from the skill's repository, "
                f"{FILL_OUTPUTS_URL}, into this folder.",
            ]
        lines += [
            f"- Run `python3 fill_outputs.py {stem}.md` in this folder (it needs R, Python "
            "or a C++ compiler, whichever the snippets use). It pastes the real output into "
            f"`{stem}.md`, keeps the previous deck as `{stem}.md.bak` and changes nothing but "
            "the output placeholders.",
            "- The HTML files still show the placeholders until you rebuild. To rebuild, "
            "zip this folder again and bring the zip back to a chat with the marp-um skill, "
            f"asking for a rebuild (the filled `{stem}.md` alone is enough only in the chat that "
            "still has this deck's images); or, if the skill is installed on your computer, "
            f"run `python3 <skill folder>/scripts/build_deck.py {stem}.md{flags}` in this "
            "folder.",
        ]
    notes = build_notes(notes) if notes.strip() else ""
    if notes:
        lines += ["", "## Notes from the build", "", notes]
    return "\n".join(lines) + "\n"


NOTE_HEADING = re.compile(r"^(#{1,6})([ \t]+.*)$")
FENCE_LINE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
# Sections of the hand-over notes that repeat the README's own file list.
FILES_HEADING = re.compile(r"^\W*(files|downloads|the files|what'?s in the zip)\b", re.IGNORECASE)


def build_notes(notes: str) -> str:
    """The hand-over notes as they go under the README's "## Notes from the
    build": headings outside code demoted so the shallowest is ###, without
    a Files/Downloads section or a "Download these two files:" list."""
    lines = notes.strip().replace("\r\n", "\n").split("\n")
    fence = None
    kinds = []  # per line: heading level, or 0 (text), or -1 (inside code)
    for line in lines:
        m = FENCE_LINE.match(line)
        if fence:
            kinds.append(-1)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and not line.strip(" `~"):
                fence = None
            continue
        if m:
            fence = m.group(1)
            kinds.append(-1)
            continue
        h = NOTE_HEADING.match(line)
        kinds.append(len(h.group(1)) if h else 0)
    kept, skip_level, skip_list = [], 0, False
    for line, kind in zip(lines, kinds):
        if kind > 0:
            skip_list = False
            if skip_level and kind > skip_level:
                continue
            skip_level = 0
            if FILES_HEADING.match(NOTE_HEADING.match(line).group(2).strip()):
                skip_level = kind
                continue
        elif skip_level:
            continue
        if kind == 0 and line.strip().lower().startswith("download these two files"):
            skip_list = True
            continue
        if skip_list:
            if not line.strip() or re.match(r"^\s*(\d+[.)]|[-*+])\s|^\s{2,}\S", line):
                continue
            skip_list = False
        kept.append((line, kind))
    levels = [k for _, k in kept if k > 0]
    shift = 3 - min(levels) if levels else 0
    text = []
    for line, kind in kept:
        if kind > 0 and shift:
            h = NOTE_HEADING.match(line)
            line = "#" * max(1, min(6, len(h.group(1)) + shift)) + h.group(2)
        text.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(text)).strip()


def build_facts(md: str, deck: Path, html_dir: Path, theme_name: str, stamp: str,
                slides_html: str, outputs: dict) -> dict:
    """The hand-over facts: the build record's tier, reason, overflow and size
    warnings when its stamp matches the slides', and the deck's own markers
    (retyped equations, source errors kept, unverified output, size) read now."""
    import build_deck  # only here: packaging needs no build otherwise
    report = check_deck.check_deck(md, deck.parent)
    facts = {"deck": str(deck), "slides": report["slides"], "tier": None, "tier_reason": None,
             "overflow": None, "warnings": []}
    try:
        record = json.loads(build_deck.facts_file(html_dir, deck.stem).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = None
    if isinstance(record, dict) and stamp and record.get("stamp") == stamp:
        facts.update({k: record.get(k) for k in ("tier", "tier_reason", "overflow", "warnings")})
    else:
        m = STAMP_TIER.search(slides_html)
        facts["tier"] = int(m.group(1)) if m else None
    facts.update({"theme": theme_name, "size": report["size"], "retyped": report["retyped"],
                  "kept": report["kept"], "unverified_output": outputs})
    facts["warnings"] = facts["warnings"] or []
    return facts


def readme_facts(facts: dict) -> str:
    """The hand-over facts as a Markdown list, for the README."""
    import build_deck
    lines = []
    for line in build_deck.fact_lines(facts):
        lines.append("  " + line if line.startswith("- ") else "- " + line)
    return "\n".join(lines)


def write_zip(path: Path, prefix: str, entries: list[tuple[str, bytes]]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(entries):
            info = zipfile.ZipInfo(prefix + name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if name.endswith((".py", ".sh")) else 0o644) << 16
            zf.writestr(info, data)


def package(deck, out, notes: str = "", html_dir=None, theme: str | None = None) -> dict:
    """Write out/<deck>.zip and out/<deck>.html; returns {"zip", "html", "files",
    "warnings", "unverified"} (files: the paths inside the <deck>/ folder;
    unverified: check_deck.unverified_outputs)."""
    deck, out = Path(deck), Path(out)
    deck_dir = deck.parent
    html_dir = Path(html_dir) if html_dir else deck_dir
    stem = deck.stem
    md = deck.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    warnings: list[str] = []

    slides = html_dir / f"{stem}.html"
    if not slides.is_file():
        sys.exit(f"No slides HTML {slides}: build the deck first.")
    files: dict[str, Path] = {f"{stem}.md": deck, f"{stem}.html": slides}
    for suffix, required in (("_notes", True), ("_notes_instructor", True), ("_review", False)):
        path = html_dir / f"{stem}{suffix}.html"
        if path.is_file():
            files[path.name] = path
        elif required:
            warnings.append(f"{path.name} not found in {html_dir}; packaged without it")

    images, image_warnings = referenced_images(md, deck_dir)
    warnings += image_warnings
    files.update({rel: deck_dir / rel for rel in images})
    files.update({rel: deck_dir / rel for rel in source_files(deck_dir)})
    if (deck_dir / "snippets").is_dir():
        for source in (deck_dir / "fill_outputs.py", HERE / "fill_outputs.py"):
            if source.is_file():
                files["fill_outputs.py"] = source
                break
        else:
            warnings.append("fill_outputs.py is not in this copy of the skill; snippets/ is "
                            "packaged and the README says where to get fill_outputs.py")
    elif (deck_dir / "fill_outputs.py").is_file():
        files["fill_outputs.py"] = deck_dir / "fill_outputs.py"
    if (deck_dir / "slides_profile.yaml").is_file():
        files["slides_profile.yaml"] = deck_dir / "slides_profile.yaml"

    theme_path = find_theme(md, deck_dir, theme)
    name = engine.theme_name(theme_path.read_text(encoding="utf-8"))
    files[f"{name}.css"] = theme_path

    for inner, path in files.items():
        if inner.endswith(".html") and path.stat().st_size > HTML_BUDGET:
            warnings.append(f"{inner} is {path.stat().st_size / 2 ** 20:.1f} MB (budget 15 MB): "
                            "crop or compress figures, or use JPEG for photographs")

    outputs = check_deck.unverified_outputs(md, deck_dir)
    slides_html = slides.read_text(encoding="utf-8", errors="replace")
    stamp = STAMP.search(slides_html)
    facts = build_facts(md, deck, html_dir, name, stamp.group(0) if stamp else "", slides_html,
                        outputs)
    notes = readme_facts(facts) + ("\n\n" + notes.strip() if notes.strip() else "")
    notes_html = html_dir / f"{stem}_notes.html"
    math = None
    if notes_html.is_file():
        math = "web" if CDN_MATHJAX.search(notes_html.read_text(encoding="utf-8", errors="replace")) \
            else "inside"
    settings = {"markdown.marp.enableHtml": False, "markdown.marp.themes": [f"./{name}.css"]}
    entries = [(inner, path.read_bytes()) for inner, path in files.items()]
    entries.append((".vscode/settings.json", (json.dumps(settings, indent=2) + "\n").encode()))
    names = set(files) | {".vscode/settings.json"}
    title = engine.front_matter_title(md) or stem
    entries.append(("README.md", readme(title, stem, name, names, images,
                                        stamp.group(0) if stamp else "",
                                        'id="mu-markdown"' in slides_html, notes,
                                        deck_theme(md) if (deck_theme(md) or "umich") != name
                                        else None,
                                        math, outputs["slides"]).encode()))

    out.mkdir(parents=True, exist_ok=True)
    zip_path = out / f"{stem}.zip"
    write_zip(zip_path, f"{stem}/", entries)
    html_path = out / f"{stem}.html"
    if html_path.resolve() != slides.resolve():
        shutil.copyfile(slides, html_path)
    # a pilot page (or an old review page) left in the download folder would be
    # a stale third download; the zip holds the current review page
    stale = [out / f"{stem}_pilot.html"]
    if out.resolve() != html_dir.resolve():
        stale.append(out / f"{stem}_review.html")
    for page in stale:
        if page.is_file():
            page.unlink()
            warnings.append(f"removed the stale {page.name} from {out}: the zip holds the current "
                            f"review page, {stem}_review.html")
    if zip_path.stat().st_size > ZIP_BUDGET:
        warnings.append(f"{zip_path.name} is {zip_path.stat().st_size / 2 ** 20:.1f} MB "
                        "(budget 50 MB)")
    import build_deck
    chatgpt = out.resolve().as_posix().startswith(CHATGPT_FOLDER + "/") or \
        out.resolve().as_posix() == CHATGPT_FOLDER
    link = (lambda n: f"[{n}](sandbox:{(out.resolve() / n).as_posix()})") if chatgpt else None
    sized = [w for w in warnings if "budget" in w or "MB" in w]
    text = build_deck.handover_chat(facts, html_path.name, zip_path.name,
                                    html_path.stat().st_size / 2 ** 20,
                                    zip_path.stat().st_size / 2 ** 20, link,
                                    sized + [w[6:] for w in build_deck.size_warnings(facts)])
    handover = deck_dir / "handover.txt"
    try:
        handover.write_text(text, encoding="utf-8")
    except OSError:
        handover = None
        warnings.append(f"could not write handover.txt in {deck_dir}; the hand-over is printed only")
    return {"zip": zip_path, "html": html_path, "files": sorted(n for n, _ in entries),
            "warnings": warnings, "unverified": outputs, "handover": handover,
            "handover_text": text}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--out", type=Path, required=True,
                    help="folder for the two downloads (e.g. the chat's download folder)")
    ap.add_argument("--notes", type=Path, help="Markdown notes to add to the README (optional: "
                                               "the defaults chosen, what no script knows)")
    ap.add_argument("--html-dir", type=Path, help="where the built HTML files are "
                                                  "(default: the deck's folder)")
    ap.add_argument("--theme", help="theme name or CSS file (default: the deck's theme:)")
    a = ap.parse_args()
    notes = a.notes.read_text(encoding="utf-8") if a.notes else ""
    r = package(a.deck, a.out, notes, a.html_dir, a.theme)
    for w in r["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    print(f"{r['zip']}  <- everything, in a folder {a.deck.stem}/ ({len(r['files'])} files, "
          f"{r['zip'].stat().st_size / 2 ** 20:.1f} MB)")
    print(f"{r['html']}  <- the slides, to open with one click")
    print(r["unverified"]["line"])
    where = f" (also in {r['handover']})" if r["handover"] else ""
    print(f"\nHand-over{where}; paste it as your reply, then add the defaults you chose and "
          "anything the scripts cannot know:\n")
    print(r["handover_text"], end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
