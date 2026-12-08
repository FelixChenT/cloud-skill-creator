"""marp-um's engine.py: comment stripping and the safety of inlined code."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "marp-um" / "scripts"))

sys.dont_write_bytecode = True  # the suite imports the skill's scripts: no __pycache__ in the skill

import engine  # noqa: E402

strip = engine.strip_comments


class WholeLineCommentTest(unittest.TestCase):
    """A comment alone on its line: a blank line only where text would run on."""

    def test_paragraphs_stay_apart(self):
        self.assertEqual(strip("one\n<!-- c -->\ntwo"), "one\n\ntwo")

    def test_table_rows_close_up(self):
        md = "| a | b |\n|---|---|\n| 1 | 2 |\n<!-- c -->\n| 3 | 4 |"
        self.assertEqual(strip(md), "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |")

    def test_tight_list_stays_tight(self):
        self.assertEqual(strip("- a\n<!-- c -->\n- b"), "- a\n- b")
        self.assertEqual(strip("1. a\n<!-- c -->\n2. b"), "1. a\n2. b")

    def test_indented_list_item_line(self):
        self.assertEqual(strip("- a\n  <!-- c -->\n  more"), "- a\n  more")

    def test_html_block_stays_whole(self):
        self.assertEqual(strip("<div>\n<!-- c -->\n</div>"), "<div>\n</div>")
        self.assertEqual(strip("<div>\n<!-- c -->\ntext\n</div>"), "<div>\ntext\n</div>")

    def test_block_quote_lines_close_up(self):
        self.assertEqual(strip("> a\n<!-- c -->\n> b"), "> a\n> b")

    def test_text_after_a_block_does_not_join_it(self):
        # without the blank line, "text" would become a table row, a lazy list or quote line
        self.assertEqual(strip("| a |\n|---|\n<!-- c -->\ntext"), "| a |\n|---|\n\ntext")
        self.assertEqual(strip("- a\n<!-- c -->\ntext"), "- a\n\ntext")
        self.assertEqual(strip("> a\n<!-- c -->\ntext"), "> a\n\ntext")

    def test_no_setext_heading(self):
        self.assertEqual(strip("text\n<!-- c -->\n---\n"), "text\n\n---\n")

    def test_edges_and_blank_neighbours(self):
        self.assertEqual(strip("<!-- c -->\ntext"), "text")
        self.assertEqual(strip("text\n<!-- c -->"), "text\n")
        self.assertEqual(strip("one\n\n<!-- c -->\n\ntwo"), "one\n\n\ntwo")

    def test_multi_line_comment(self):
        self.assertEqual(strip("one\n<!--\nnote\n\n    indented\n-->\ntwo"), "one\n\ntwo")


class InlineCommentTest(unittest.TestCase):
    def test_cut_out_of_line(self):
        self.assertEqual(strip("a <!-- c --> b"), "a  b")

    def test_short_comments(self):
        self.assertEqual(strip("a <!--> b"), "a  b")
        self.assertEqual(strip("a <!---> b"), "a  b")
        # a whole-line short comment does not run on to a later "-->"
        self.assertEqual(strip("<!-->\nkeep\n\nalso kept -->"), "keep\n\nalso kept -->")


class DirectiveTest(unittest.TestCase):
    def test_one_line_directives_kept(self):
        for md in ("<!-- _class: lead -->", "<!-- paginate: true -->", "# Title <!-- fit -->"):
            self.assertEqual(strip(md), md)

    def test_notes_dropped(self):
        self.assertEqual(strip("<!-- note: x -->\ntext"), "text")
        self.assertEqual(strip("<!-- transition: fade -->\ntext"), "text")

    def test_multi_line_style_kept(self):
        md = "<!--\nstyle: |\n  h1 { color: red; }\n\n  h2 { color: blue; }\n-->\n# Hi"
        self.assertEqual(strip(md), md)

    def test_mixed_keeps_directive_lines(self):
        md = "<!--\npaginate: true\nnote: x\n-->\ntext"
        self.assertEqual(strip(md), "<!--\npaginate: true\n-->\ntext")
        md = "<!--\nnote: |\n  long note\nstyle: |\n  h1 { color: red; }\n_class: lead\n-->"
        self.assertEqual(strip(md), "<!--\nstyle: |\n  h1 { color: red; }\n_class: lead\n-->")

    def test_key_on_the_opening_line(self):
        md = "<!-- _class: lead\n_paginate: true -->\n# One"
        self.assertEqual(strip(md), md)
        self.assertEqual(strip("<!-- paginate: true\nnote: hello -->\ntext"),
                         "<!--\npaginate: true\n-->\ntext")

    def test_prose_dropped(self):
        self.assertEqual(strip("<!--\nRemember to\npaginate: true\n-->\ntext"), "text")


class CodeTest(unittest.TestCase):
    def test_fenced_and_inline_code_untouched(self):
        md = "```html\n<!-- c -->\n```\n\nUse `<!-- c -->` here."
        self.assertEqual(strip(md), md)

    def test_indented_code_untouched(self):
        md = "text\n\n    <!-- in code -->\n    x = 1\n\nmore <!-- c -->"
        self.assertEqual(strip(md), "text\n\n    <!-- in code -->\n    x = 1\n\nmore ")

    def test_indented_list_content_is_not_code(self):
        self.assertEqual(strip("- a\n\n    <!-- c -->\n    b"), "- a\n\n    b")
        md = "- a\n\n  ```\n  x\n  ```\n\n    <!-- c -->\n    b"  # also after a fenced block
        self.assertEqual(strip(md), "- a\n\n  ```\n  x\n  ```\n\n    b")


class InliningTest(unittest.TestCase):
    def test_script_safe(self):
        self.assertEqual(engine.script_safe('a="<!--";b=/<script/i', "x"), 'a="\\x3C!--";b=/\\x3Cscript/i')
        self.assertEqual(engine.script_safe('"\\<!--"', "x"), '"\\x3C!--"')  # "\<" is "<"
        self.assertEqual(engine.script_safe('"\\\\<!--"', "x"), '"\\\\\\x3C!--"')
        with self.assertRaises(SystemExit):
            engine.script_safe("x='</script>'", "x")

    def test_vendored_code_is_safe(self):
        for folder, name in ((engine.VENDOR, "marp-core.bundle.js"), (engine.VIEWER, "viewer.js")):
            code = engine.script_safe(engine.skill_text(folder, name), name)
            for bad in ("<!--", "<script", "</script"):
                self.assertNotIn(bad, code.lower(), name)

    def test_txt_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "viewer.js.txt").write_text("x", encoding="utf-8")
            self.assertEqual(engine.skill_file(Path(tmp), "viewer.js").name, "viewer.js.txt")


import base64  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import zipfile  # noqa: E402

import fill_outputs  # noqa: E402
import make_review  # noqa: E402
import package_deck  # noqa: E402

SMOKE = ROOT / "skills" / "marp-um" / "examples" / "smoke-test" / "smoke.md"
UMICH = ROOT / "skills" / "marp-um" / "themes" / "umich.css"
CHROME = next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or "")
               if p and Path(p).is_file()), None)
REVIEW_DECK = """<!-- _class: lead -->
# Review deck

---

## Too long

{bullets}

---

## Retyped

<!-- retyped: page 4 -->
$$a = b$$

```md
<!-- retyped: page 99 -->
```

---

## Output

<!-- unverified: no R here -->
```text
[output: run snippets/slide-04.R]
```

<!-- note: secret instructor text -->
"""


class ReviewAndPackagingTest(unittest.TestCase):
    """make_review.py, fill_outputs.py and package_deck.py."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)

    def review_deck(self) -> Path:
        deck = self.tmp / "rev.md"
        bullets = "\n".join(f"- bullet {i} with enough words to fill a line" for i in range(20))
        deck.write_bytes(REVIEW_DECK.format(bullets=bullets).replace("\n", "\r\n").encode())
        return deck

    def test_slide_breaks_follow_marp(self):
        # counts checked against the marp-core 4.4.0 bundle
        cases = {"a\n\n***\n\nb": 2, "a\n\n___\n\nb": 2, "a\n---\nb": 1, "- a\n---\nb": 2,
                 "> a\n---\nb": 2, "a\n\n- - -\n\nb": 2, "<!-- x -->\n---\nb": 2,
                 "  ---\nb\n": 2, "- a\n\n  ---\n\nb": 1, "```\n---\n```\n": 1,
                 "<!--\n---\n-->\nb": 1, "---\ntheme: x\n---\na\n\n---\n\nb": 2}
        for md, n in cases.items():
            self.assertEqual(len(make_review.split_slides(md)), n, md)

    def test_titles_markers_and_pilot(self):
        md = SMOKE.read_text(encoding="utf-8")
        info = make_review.slide_info(md)
        self.assertEqual(len(info), 12)
        self.assertEqual(info[3]["title"], "3. R code with console output")
        self.assertEqual(make_review.pilot_slides(md), [1, 2, 4, 6, 7])
        info = make_review.slide_info(self.review_deck().read_text(encoding="utf-8"))
        self.assertEqual([s["retyped"] for s in info], [[], [], ["page 4"], []])  # not in code
        self.assertEqual(info[3]["unverified"], ["no R here"])

    def test_parse_slides(self):
        self.assertEqual(make_review.parse_slides("2, 5-6", 8), [2, 5, 6])
        for bad in ("0-2", "3-9", "x"):
            with self.assertRaises(ValueError):
                make_review.parse_slides(bad, 8)

    def test_review_page(self):
        deck = self.review_deck()
        before = deck.read_bytes()
        out = self.tmp / "rev_review.html"
        r = make_review.build_review(deck, UMICH, out, slides="2-3", stamp="marp-um-build X")
        self.assertEqual((r["shown"], r["retyped"], r["unverified"]), ([2, 3], [(3, "page 4")], []))
        self.assertEqual(deck.read_bytes(), before)
        page = out.read_text(encoding="utf-8")
        self.assertNotIn("<!--", page)
        self.assertNotIn("</script", re.sub(r"</script>", "", page))
        data = json.loads(re.search(r'id="mu-review-data">(.*?)</script>', page).group(1))
        self.assertEqual((data["deck"], data["stamp"], data["total"]), ("rev", "marp-um-build X", 4))
        md = base64.b64decode(re.search(r'id="mu-markdown"[^>]*>(.*?)</script>', page).group(1))
        md = md.decode("utf-8")
        self.assertNotIn("secret", md)
        self.assertNotIn("Review deck", md)  # slide 1 left off the page
        self.assertIn("_class: lead", md)  # but its directive kept
        self.assertEqual(len(make_review.split_slides(md)), 4)

    @unittest.skipUnless(CHROME, "needs Chrome or Chromium")
    def test_review_page_measures_in_a_browser(self):
        out = self.tmp / "rev_review.html"
        make_review.build_review(self.review_deck(), UMICH, out)
        dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run",
                              f"--user-data-dir={self.tmp / 'chrome'}", "--virtual-time-budget=30000",
                              "--window-size=1400,1000", "--dump-dom", out.as_uri()],
                             capture_output=True, text=True, timeout=120).stdout
        self.assertIn('data-mu-review-ready="1"', dom)
        flags = re.findall(r'<li class="mu-flag mu-flag-(\w+)">(.*?)</li>', dom)
        self.assertEqual([k for k, _ in flags], ["overflow", "retyped", "unverified"])
        self.assertIn('id="slide-2"', dom)

    def test_fill_outputs(self):
        deck = self.tmp / "fill.md"
        (self.tmp / "snippets").mkdir()
        (self.tmp / "snippets" / "slide-02.py").write_text("print('```')\nprint(6 * 7)\n")
        (self.tmp / "snippets" / "slide-03.zz").write_text("x")
        lines = ["## A", "", "<!-- unverified: no Python -->", "", "```text",
                 "[output: run snippets/slide-02.py]", "```", "tail", "", "```text",
                 "[output: run snippets/slide-03.zz]", "```", "", "````md", "```text",
                 "[output: run snippets/slide-02.py]", "```", "````", ""]
        original = "\r\n".join(lines).encode()
        deck.write_bytes(original)
        with contextlib.redirect_stdout(io.StringIO()):  # progress lines
            replaced, skipped, failed = fill_outputs.fill(deck)
        self.assertEqual((len(replaced), len(skipped), failed), (1, 1, False))
        self.assertEqual((self.tmp / "fill.md.bak").read_bytes(), original)
        want = lines[:2] + ["````text", "```", "42", "````"] + lines[7:]
        self.assertEqual(deck.read_bytes(), "\r\n".join(want).encode())

    def test_package(self):
        deck_dir = self.tmp / "deck"
        shutil.copytree(SMOKE.parent, deck_dir)
        deck = deck_dir / "smoke.md"
        before = deck.read_bytes()
        (deck_dir / "snippets").mkdir()
        (deck_dir / "snippets" / "slide-04.R").write_text("1\n")
        for suffix in ("", "_notes", "_notes_instructor"):
            (deck_dir / f"smoke{suffix}.html").write_text("<p>marp-um-build 2026-11-03T00:00:00Z</p>")
        r = package_deck.package(deck, self.tmp / "out", notes="Hand-over line.")
        first = r["zip"].read_bytes()
        package_deck.package(deck, self.tmp / "out", notes="Hand-over line.")
        self.assertEqual(r["zip"].read_bytes(), first)  # deterministic
        self.assertEqual(deck.read_bytes(), before)
        self.assertTrue(r["html"].is_file())
        with zipfile.ZipFile(r["zip"]) as zf:
            names = sorted(zf.namelist())
            settings = json.loads(zf.read("smoke/.vscode/settings.json"))
            readme = zf.read("smoke/README.md").decode()
        self.assertEqual(names, sorted(f"smoke/{n}" for n in (
            ".vscode/settings.json", "README.md", "fill_outputs.py", "images/bootstrap_means.png",
            "images/sample_scatter.png", "make_figures.R", "smoke.html", "smoke.md",
            "smoke_notes.html", "smoke_notes_instructor.html", "snippets/slide-04.R", "umich.css")))
        self.assertEqual(settings, {"markdown.marp.enableHtml": False,
                                    "markdown.marp.themes": ["./umich.css"]})
        self.assertIn("Hand-over line.", readme)
        self.assertIn("marp-um-build 2026-11-03T00:00:00Z", readme)
        self.assertIn("File → Open Folder", readme)


import unittest.mock  # noqa: E402

import make_notes  # noqa: E402

NOTES_SKILL = ROOT / "skills" / "marp-um"
NOTES_DECK = r"""---
title: "Notes test"
lang: en
---
<!-- _class: lead -->
# Notes test

## A subtitle

---

## Math

Braces $\{ x : x > 0 \}$, a star $x^*$, pairs $a_{i} b_{i}$ and $a<b$.

$$
\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}
$$

`$not math$` and

```r
y <- x$col   # $ in code
```

<!-- note: Say $\hat\theta$ aloud. -->
<!-- unverified: no R in the sandbox -->
<!-- plain author comment, secret -->

---

<!-- _class: lead -->
## Part two

---

![bg right:40% fit](images/fig.png)

## Figure

- one
  - nested
- two

> **Box.** quoted
> ```py
> print(1)
> ```

---

<!-- notes-skip -->
## Skipped step
"""
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg==")


class NotesTest(unittest.TestCase):
    """make_notes.py: editions, math kept whole, images, structure, highlighting."""

    def build(self, deck: str = NOTES_DECK, edition: str = "student", **kw) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "images").mkdir()
            (Path(tmp) / "images" / "fig.png").write_bytes(PNG)
            md = Path(tmp) / "deck.md"
            md.write_bytes(deck.encode("utf-8"))
            out = Path(tmp) / "out.html"
            with contextlib.redirect_stderr(io.StringIO()):
                self.stats = make_notes.build_notes(md, NOTES_SKILL / "themes" / "umich.css", out,
                                                    edition, **kw)
            self.assertEqual(md.read_bytes(), deck.encode("utf-8"))  # the deck is never modified
            return out.read_text(encoding="utf-8")

    def test_math_survives_markdown(self):
        for edition in make_notes.EDITIONS:
            page = self.build(edition=edition)
            self.assertIn(r"$a_{i} b_{i}$", page)
            self.assertIn(r"$\{ x : x &gt; 0 \}$", page)
            self.assertIn(r"$a&lt;b$", page)
            self.assertIn("1 &amp; 2 \\\\ 3 &amp; 4", page)
            self.assertGreaterEqual(self.stats["math"], 5)  # build_notes exits on a mismatch

    def test_check_finds_damage(self):
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "d.md"
            md.write_text("## T\n\n$a_{i} b_{i}$ and $c$\n", encoding="utf-8")
            page = "<html><body><p>$a<em>{i} b</em>{i}$ and $c$</p></body></html>"
            n, problems = make_notes.check_math(md, page, "student")
        self.assertEqual(n, 2)
        self.assertTrue(any(p.startswith("damaged") and "a_{i}" in p for p in problems))
        self.assertTrue(any(p.startswith("not in the deck") for p in problems))

    def test_editions(self):
        student, instructor = self.build(), self.build(edition="instructor")
        self.assertEqual(make_notes.count_callouts(student), 0)
        self.assertEqual(make_notes.count_callouts(instructor), 2)
        self.assertIn("Instructor note", instructor)
        self.assertIn("Unverified output", instructor)
        self.assertIn(r"$\hat\theta$", instructor)
        for page in (student, instructor):
            self.assertNotIn("secret", page)
            self.assertNotIn("<!--", page.split("<body>")[1])
            self.assertNotIn("Skipped step", page)

    def test_structure(self):
        page = self.build()
        self.assertIn('<html lang="en">', page)
        self.assertIn("<title>Notes test (notes)</title>", page)
        self.assertIn('<a class="mu-skip" href="#main">', page)
        self.assertIn("<h1>Notes test</h1>", page)
        self.assertIn('<p class="mu-subtitle">A subtitle</p>', page)
        self.assertRegex(page, r'<section class="mu-slide mu-part" id="slide-3"[^>]*>\s*<h2 ')
        self.assertRegex(page, r'id="slide-4-title" class="mu-title">Figure</h3>')
        self.assertRegex(page, r"<li>one<ul>\s*<li>nested</li>")  # 2-space nesting
        self.assertRegex(page, r"<blockquote>\s*<p><strong>Box.</strong> quoted</p>\s*<pre")
        self.assertIn('<figure class="mu-figure mu-bg"><img src="data:image/png;base64,', page)
        self.assertNotIn("googleapis", page)
        self.assertIn("@font-face", page)
        self.assertIn("background-color: #fdfdfc", page)  # umich paper

    def test_crlf_and_no_front_matter(self):
        page = self.build("## One\r\n\r\n$x_{1}$ text\r\n\r\n---\r\n\r\n## Two\r\n")
        self.assertIn("<title>One (notes)</title>", page)
        self.assertIn("$x_{1}$", page)
        self.assertIn('id="slide-2"', page)

    def test_missing_image_fails(self):
        with self.assertRaises(SystemExit):
            self.build("## A\n\n![alt](images/none.png)\n")

    def test_alt_keywords(self):
        self.assertEqual(make_notes.marp_alt("bg right:40% fit"), ("", True, None))
        self.assertEqual(make_notes.marp_alt("A plot height:350px")[0], "A plot")
        self.assertEqual(make_notes.marp_alt("w:600 Data sepia:50%"), ("Data", False, 600.0))
        self.assertEqual(make_notes.marp_alt("fit left x vs y")[0], "fit left x vs y")  # no bg

    def test_slide_splitting(self):
        split = make_notes.split_slides
        self.assertEqual(split("a\n---\nb", None), ["a\n---\nb"])  # a heading, not a break
        self.assertEqual(split("a\n\n---\nb\n***\nc", None), ["a\n", "b", "c"])
        self.assertEqual(len(split("```\n---\n```", None)), 1)
        self.assertEqual(split("# A\nx\n## B\n### C", 2), ["# A\nx", "## B\n### C"])

    def test_list_and_table_after_text(self):
        out = make_notes.commonmark_blocks("Text:\n- a\n  - b\n    1. c\n- d")
        self.assertEqual(out, "Text:\n\n- a\n    - b\n        1. c\n- d")
        out = make_notes.commonmark_blocks("Head\n| a |\n|---|")
        self.assertEqual(out, "Head\n\n| a |\n|---|")

    def test_highlighting(self):
        with unittest.mock.patch.object(make_notes.shutil, "which", return_value=None):
            page = self.build()
        self.assertEqual(self.stats["highlight"], "view time")
        self.assertIn("hljs.highlight(el.textContent", page)
        if not shutil.which("node"):
            self.skipTest("node not on PATH")
        page = self.build()
        self.assertEqual(self.stats["highlight"], "build time")
        self.assertIn('<span class="hljs-', page)
        self.assertNotIn("hljs.highlight(el.textContent", page)

    def test_offline_mathjax(self):
        page = self.build(offline=True)
        self.assertNotIn(make_notes.CDN_MATHJAX, page)
        self.assertIn("MathJax = {", page)
        self.assertGreater(len(page), 2_000_000)


import json  # noqa: E402,F811
import re  # noqa: E402,F811
import struct  # noqa: E402
import subprocess  # noqa: E402,F811


class A11yTest(unittest.TestCase):
    """The accessibility post-processors, their checks, and check_deck.py."""

    @classmethod
    def setUpClass(cls):
        import a11y_css
        import a11y_math
        import a11y_slides
        import a11y_tables
        import check_css_a11y
        import check_deck
        import check_tables
        import inline_images
        import links_new_tab
        cls.css, cls.math, cls.slides, cls.tables = a11y_css, a11y_math, a11y_slides, a11y_tables
        cls.cssck, cls.deck, cls.tablesck = check_css_a11y, check_deck, check_tables
        cls.images, cls.links = inline_images, links_new_tab
        cls.scripts = ROOT / "skills" / "marp-um" / "scripts"
        cls.themes = ROOT / "skills" / "marp-um" / "themes"
        cls.smoke = ROOT / "skills" / "marp-um" / "examples" / "smoke-test" / "smoke.md"

    # -- formulas ----------------------------------------------------------

    TRICKY = (
        "---\nmarp: true\n---\n\n## Costs: $n = 2048$ and \\$5 or $5 and $10\n\n"
        "Price $ 3$ is not math, nor is $3 $, and $a$1 is not math; `$x$` is code.\n\n"
        "A link [to $y$](https://example.com/$z$) and an image ![alt $w$](img.png).\n\n"
        "<!-- note: $hidden$ -->\n\n| $p$ | cost $O(p^3)$ |\n|---|---|\n| a \\| b | $q_{i}$ |\n\n"
        "> **Box.** inline $\\alpha$ then\n> $$\\beta = 1$$\n\n- item $i_1$\n  $$\n  \\sum_i x_i\n  $$\n\n"
        "<div>\n$not$ math in a block\n</div>\n\n    $indented$ code\n\n```\n$fenced$\n```\n\n"
        "Escaped \\\\$x$ and two $$ in a paragraph $$ stay.\n\n$$ \\gamma\n\\delta $$\n\n"
        "Text $a\nb$ across lines.\n\n---\n\n# Heading $h$ ##\n\nSetext $s$\n---\n"
    )

    def test_formulas_in_marp_core_order(self):
        # the list marp-core 4.4.0 records for this deck (checked with the engine bundle)
        self.assertEqual(self.math.tex_spans(self.TRICKY), [
            "n = 2048", "1 is not math; `", "y", "p", "O(p^3)", "q_{i}", "\\alpha", "\\beta = 1",
            "i_1", "\\sum_i x_i", "x", "\\gamma\n\\delta", "a\nb", "h", "s"])
        self.assertEqual(len(self.math.tex_spans(self.smoke.read_text(encoding="utf-8"))), 20)
        self.assertEqual(self.math.tex_spans("$$\n\\begin{x}  \n$$"), ["\\begin{x}"])

    def test_tex_plain(self):
        plain = self.math.tex_plain
        self.assertEqual(plain("n = 2048"), "n = 2048")
        self.assertEqual(plain("x_{i} y_{i}"), "x_i y_i")
        self.assertEqual(plain("\\lambda + \\frac{1}{n}"), "λ + 1/n")
        self.assertEqual(plain("\\begin{aligned} a &= b \\\\ \\hat\\beta \\end{aligned}"), "a = b β")
        self.assertEqual(plain("\\{x\\}\\,\\log x"), "{x} log x")

    def test_math_labels(self):
        box = '<mjx-container class="MathJax" jax="SVG"><svg role="img" focusable="false"></svg></mjx-container>'
        html = f"<p>{box} and {box}</p><script>'{box}'</script>"
        out, n, warning = self.math.label_html(html, ["a<b", "x_1"])
        self.assertEqual((n, warning), (2, None))
        self.assertIn('<svg aria-label="a&lt;b" role="img"', out)
        self.assertIn('<svg aria-label="x_1" role="img"', out)
        self.assertTrue(out.endswith(f"<script>'{box}'</script>"))  # scripts are not formulas
        self.assertEqual(self.math.label_html(out, ["c", "d"])[:2], (out, 0))  # labels stay
        out, n, warning = self.math.label_html(html, ["only one"])
        self.assertEqual((out, n), (html, 0))
        self.assertIn("2 formula(s) in the HTML but 1", warning)

    # -- tables ------------------------------------------------------------

    def test_table_captions_and_scopes(self):
        math = '<mjx-container><svg aria-label="n = 2048" role="img"></svg></mjx-container>'
        table = "<table><thead><tr><th>a</th></tr></thead><tbody><tr><th>r</th><td>1</td></tr></tbody></table>"
        html = (f'<section id="1"><h2>Ridge, {math}</h2>{table}</section>'
                f'<section id="2"><p>x</p>{table}</section><script>"{table}"</script>')
        out, stats = self.tables.fix_html(html)
        self.assertEqual(stats, {"tables": 2, "captions": 2, "scopes": 4})
        captions = re.findall(r"<caption style=\"([^\"]*)\">([^<]*)</caption>", out)
        self.assertEqual([c[1] for c in captions], ["Ridge, n = 2048", "Table 2"])
        self.assertIn('<th scope="col">a</th>', out)
        self.assertIn('<th scope="row">r</th>', out)
        self.assertTrue(out.endswith(f'<script>"{table}"</script>'))
        self.assertEqual(self.tables.fix_html(out)[0], out)  # safe to re-run
        # the same hidden style as the tier-3 viewer, so both tiers give the same caption
        viewer = (self.scripts / "viewer" / "viewer.js").read_text(encoding="utf-8")
        sr_only = re.search(r"SR_ONLY = ((?:'[^']*'\s*\+?\s*)+)", viewer).group(1)
        self.assertEqual("".join(re.findall(r"'([^']*)'", sr_only)), captions[0][0])
        # notes keep TeX as text: subscripts survive
        notes = self.tables.fix_html("<h2>Sum of $x_{i}$</h2><table><tr><th>a</th></tr></table>")[0]
        self.assertIn(">Sum of x_i</caption>", notes)
        self.assertIn('<th scope="col">', notes)

    def test_check_tables(self):
        self.assertEqual(self.tablesck.table_problems("<table><tr><th>a</th></tr></table>"),
                         {"tables": 1, "no_caption": 1, "no_scope": 1, "empty_header": []})
        fixed = self.tables.fix_html("<table><tr><th>a</th></tr></table>")[0]
        self.assertEqual(self.tablesck.table_problems(fixed),
                         {"tables": 1, "no_caption": 0, "no_scope": 0, "empty_header": []})

    # -- chrome and CSS ----------------------------------------------------

    def bespoke_page(self) -> str:
        css = engine.skill_text(engine.VENDOR, "bespoke.css")
        return (f"<html><head><style>{css}</style></head><body>"
                '<div class="bespoke-marp-osc"><button>Next</button></div>'
                "<script>x='<style>background:#000000a6</style>'</script></body></html>")

    def test_a11y_css_matches_marp_cli(self):
        page = self.bespoke_page()
        out, warnings = self.css.fix_html(page, (self.themes / "umich.css").read_text(encoding="utf-8"))
        self.assertEqual(warnings, [])  # every pattern is in the vendored marp-cli 4.5.1 CSS
        self.assertIn("background-color:#1c1917", out)  # umich's @ink
        self.assertNotIn("#000000a6", out.split("<script>")[0])
        self.assertIn("x='<style>background:#000000a6</style>'", out)  # scripts untouched
        self.assertEqual(self.css.fix_html(out), (out, []))  # marked: re-running changes nothing
        _, warnings = self.css.fix_html("<style>p{color:#000}</style>")
        self.assertEqual(len(warnings), len(self.css.REPLACEMENTS))

    def test_a11y_slides(self):
        chalk = (self.themes / "chalk.css").read_text(encoding="utf-8")
        out, notes, warnings = self.slides.fix_html(self.bespoke_page(), chalk)
        self.assertEqual(warnings, [])
        self.assertIn('role="navigation" aria-label="Slide navigation"', out)
        self.assertIn("background-color: #1e2329 !important", out)  # chalk's dark paper
        self.assertTrue(any("unpaired" in n for n in notes))
        self.assertEqual(self.slides.fix_html(out, chalk)[0], out)
        self.assertEqual(self.slides.bar_color(None), self.slides.FALLBACK_BAR)
        _, _, warnings = self.slides.fix_html("<p>no head</p>")
        self.assertEqual(len(warnings), 2)

    def test_contrast_checker(self):
        ck = self.cssck
        self.assertAlmostEqual(ck.contrast("#000", "#ffffff"), 21.0)
        self.assertEqual(ck.parse_color("#000000a6")[3], 0xa6 / 255)  # 8-digit hex, not truncated
        self.assertEqual(ck.theme_colors((self.themes / "umich.css").read_text(encoding="utf-8")),
                         ("#fdfdfc", "#1c1917"))
        rules = [("section h2", "color:#777"), (".bespoke-marp-osc", "color:#777"),
                 ("p", "color:#ffffff;background-color:#000000"), ("small", "font-size:0.5em")]
        r = ck.check_rules(rules, "#ffffff")
        self.assertEqual(len(r["errors"]), 2)  # the theme's gray text and the 8pt size
        self.assertEqual(len(r["warnings"]), 1)  # the chrome's gray text
        self.assertEqual(ck.check_rules([("h2", "color:#eeeeee")], "#1e2329")["errors"], [])
        for theme in ("umich", "classic", "chalk"):
            self.assertEqual(ck.check_file(self.themes / f"{theme}.css")["errors"], [], theme)
        # chalk states a background beside every text color, for white-assuming checkers
        self.assertEqual(ck.check_file(self.themes / "chalk.css")["warnings"], [])

    # -- images and links --------------------------------------------------

    def test_inline_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "img").mkdir()
            (Path(tmp) / "img" / "a b.png").write_bytes(b"\x89PNG")
            html = ('<img src="img/a%20b.png"><div style="background-image:url(&quot;img/a b.png&quot;)">'
                    "<i style=\"background:url(&#39;img/a b.png&#39;)\"></i><style>p{background:url(img/a%20b.png)}"
                    "</style><img src=\"https://x.org/y.png\"><img src='data:image/png;base64,AA'>"
                    '<code>url(&quot;img/none.png&quot;)</code>')
            out, inlined, missing = self.images.inline_html(html, [Path(tmp)])
            self.assertEqual((inlined, missing), (4, []))
            self.assertEqual(out.count("data:image/png;base64,iVBORw=="), 4)
            self.assertIn("url(&quot;data:image/png;base64,iVBORw==&quot;)", out)
            self.assertIn('src="https://x.org/y.png"', out)
            self.assertIn("<code>url(&quot;img/none.png&quot;)</code>", out)
            page = Path(tmp) / "page.html"
            page.write_text('<img src="img/missing.png">', encoding="utf-8")
            run = subprocess.run([sys.executable, str(self.scripts / "inline_images.py"), str(page)],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 1)
            self.assertIn("img/missing.png", run.stderr)
            self.assertEqual(page.read_text(encoding="utf-8"), '<img src="img/missing.png">')

    def test_links_new_tab(self):
        html = ('<a href="https://a.org">a</a><a href="#s">b</a><a href="mailto:x@y.z">c</a>'
                '<a data-target="t" href="notes.html" target="_self">d</a><script>"<a href=\'x\'>"</script>')
        out, n = self.links.fix_html(html)
        self.assertEqual(n, 2)
        self.assertIn('<a href="https://a.org" target="_blank" rel="noopener noreferrer">', out)
        self.assertIn('<a data-target="t" href="notes.html" target="_blank" rel="noopener noreferrer">', out)
        self.assertIn('<a href="#s">b</a><a href="mailto:x@y.z">c</a>', out)
        self.assertIn("<script>\"<a href='x'>\"</script>", out)
        self.assertEqual(self.links.fix_html(out), (out, 0))

    # -- the deck check ----------------------------------------------------

    def test_check_deck_smoke(self):
        before = self.smoke.read_bytes()
        r = self.deck.check_deck(self.smoke.read_text(encoding="utf-8"), self.smoke.parent)
        self.assertEqual((r["slides"], r["errors"], r["front_matter"]), (12, [], True))
        self.assertEqual(r["theme"]["name"], "umich")
        self.assertEqual({k: v for k, v in r["comments"].items() if v},
                         {"note": 1, "timing": 1, "ask": 1, "answer": 1, "pitfall": 1, "directive": 5, "plain": 1})
        self.assertFalse(any(o["over"] for o in r["overflow"]))
        run = subprocess.run([sys.executable, str(self.scripts / "check_deck.py"), str(self.smoke), "--json"],
                             capture_output=True, text=True)
        self.assertEqual((run.returncode, json.loads(run.stdout)["slides"]), (0, 12))
        self.assertEqual(self.smoke.read_bytes(), before)

    def test_check_deck_problems(self):
        md = ("# One\r\n\r\n```\r\nx\r\n```\r\n\r\nCosts $5 today\r\n\r\n![](missing.png)\r\n\r\n"
              "<!-- unverified: needs R 4.5 -->\r\n<!-- instructor: say hi -->\r\n<!--\r\n---\r\n-->\r\n"
              "Setext heading\r\n---\r\n\r\n---\r\n\r\n## Two\r\n")
        with tempfile.TemporaryDirectory() as tmp:
            r = self.deck.check_deck(md, Path(tmp), theme="nosuch")
        self.assertEqual(r["slides"], 2)  # neither the --- in the comment nor the setext line breaks
        self.assertFalse(r["front_matter"])
        self.assertEqual(len(r["errors"]), 2)
        self.assertIn("unknown theme 'nosuch'", r["errors"][0])
        self.assertEqual(r["errors"][1], "slide 1: image not found: missing.png")
        text = "\n".join(r["warnings"])
        for expected in ("no front matter", "slide 1: 1 code fence(s) without a language label",
                         "slide 1: image without alt text: missing.png", "slide 1: odd number of $ (1)"):
            self.assertIn(expected, text)
        self.assertEqual(r["unverified"], [{"slide": 1, "reason": "needs R 4.5"}])
        self.assertEqual((r["comments"]["unverified"], r["comments"]["note"], r["comments"]["plain"]), (1, 1, 1))

    def test_heading_divider(self):
        md = "---\nheadingDivider: 2\n---\n<!-- _class: lead -->\n# A\n\ntext\n\n## B\n\n### C\n\n## D\n"
        self.assertEqual(self.deck.check_deck(md, Path("."))["slides"], 3)

    def test_overflow_estimate(self):
        est = lambda md: self.deck.estimate(md, Path("."))  # noqa: E731
        text = "## T\n\n" + "\n".join(f"- line {i} " + "word " * 15 for i in range(5))
        self.assertGreater(est("![bg right:40%](x.png)\n\n" + text), est(text))  # narrower column
        self.assertEqual(est("![bg](x.png)\n\n" + text), est(text))  # a background takes no height
        w = self.deck.WEIGHTS
        one = est("> **A.** one")
        self.assertEqual(est("> **A.** one\n> two\n> three") - one, 2 * w["text_lines"])  # a box counts once
        self.assertEqual(est("> **A.** one\n\n> **B.** two") - one, one - w["slide"])  # two boxes, twice
        math = est("$$\n\\begin{aligned}\na &= b \\\\\nc &= d\n\\end{aligned}\n$$")
        self.assertEqual(math, w["slide"] + w["math_blocks"] + 2 * w["math_rows"])
        self.assertEqual(est("| a |\n|---|\n| 1 |"), w["slide"] + w["tables"] + 2 * w["table_rows"])
        small = est("<style scoped>section { font-size: 18px; }</style>\n\n" + text)
        self.assertAlmostEqual(small, est(text) * 18 / 27)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "p.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(8) + struct.pack(">II", 1600, 900))
            self.assertEqual(self.deck.estimate("![w:800](p.png)", Path(tmp)), w["slide"] + 450)


import hashlib  # noqa: E402

import build_deck  # noqa: E402

SKILL = ROOT / "skills" / "marp-um"
HAVE_NODE = engine.detect_tier() <= 2
BUILD_DECK = (
    "---\r\nmarp: true\r\ntitle: Integration\r\n---\r\n\r\n## One $x_{i} y_{i}$\r\n\r\n"
    "| a | b |\r\n|---|---|\r\n| $a<b$ | 2 |\r\n\r\n"
    "<!-- note: this instructor note must stay out of the slides -->\r\n"
    "<!-- an author-only comment that reaches nothing -->\r\n\r\n---\r\n\r\n"
    "## Two\r\n\r\n![w:100 a one-pixel picture](images/p.png)\r\n\r\n"
    "<!-- unverified: no R here -->\r\n```text\r\n[output: run snippets/slide-02.R]\r\n```\r\n"
)


class BuildDeckTest(unittest.TestCase):
    """build_deck.py: the whole build, its checks and SKILL.md."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "images").mkdir()
        (self.dir / "images" / "p.png").write_bytes(PNG)
        self.deck = self.dir / "deck.md"
        self.deck.write_bytes(BUILD_DECK.encode("utf-8"))

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, deck=None, **kw):
        with contextlib.redirect_stderr(io.StringIO()):
            return build_deck.build(deck or self.deck, self.dir / "out", **kw)

    def assert_clean(self, s, tier):
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual(s["tier"], tier)
        out = self.dir / "out"
        names = sorted(Path(f).name for f in s["files"])
        self.assertEqual(names, ["deck.html", "deck_notes.html", "deck_notes_instructor.html",
                                 "deck_review.html"])
        for f in s["files"]:
            page = Path(f).read_text(encoding="utf-8")
            self.assertRegex(page, r"<head>\n<!-- marp-um-build \S+ tier %d -->" % tier)
            self.assertTrue(page.lstrip().upper().startswith("<!DOCTYPE"))
        slides = (out / "deck.html").read_text(encoding="utf-8")
        for page in (slides, (out / "deck_notes.html").read_text(encoding="utf-8")):
            self.assertNotIn("instructor note must stay", page)
            self.assertNotIn("author-only", page)
        self.assertIn("instructor note must stay",
                      (out / "deck_notes_instructor.html").read_text(encoding="utf-8"))
        self.assertTrue(any("unverified output, slide 2" in w for w in s["warnings"]))
        return slides

    def test_tier3_build(self):
        before = hashlib.sha256(self.deck.read_bytes()).hexdigest()
        s = self.build(tier=3)
        self.assert_clean(s, 3)
        self.assertEqual(s["checks"]["math errors (slides)"], build_deck.NOT_RUN)
        self.assertEqual(s["checks"]["tables (slides)"], build_deck.NOT_RUN)
        self.assertEqual(hashlib.sha256(self.deck.read_bytes()).hexdigest(), before)

    @unittest.skipUnless(HAVE_NODE, "needs node >= 18")
    def test_tier2_build(self):
        before = hashlib.sha256(self.deck.read_bytes()).hexdigest()
        slides = self.assert_clean(self.build(tier=2), 2)
        self.assertNotIn('class="bespoke-marp-note"', slides)
        self.assertIn('aria-label="x_{i} y_{i}"', slides)
        self.assertIn(">One x_i y_i</caption>", slides)
        self.assertIn('scope="col"', slides)
        self.assertRegex(slides, r'<img src="data:image/png;base64,')
        self.assertEqual(hashlib.sha256(self.deck.read_bytes()).hexdigest(), before)

    @unittest.skipUnless(HAVE_NODE, "needs node >= 18")
    def test_math_errors_are_fatal(self):
        self.deck.write_text("## Bad\n\n$\\frac{1}{2$ and $\\nosuchmacro{x}$\n", encoding="utf-8")
        s = self.build(tier=2, notes=False, review=False)
        self.assertFalse(s["ok"])
        self.assertEqual(len([f for f in s["fatal"] if f.startswith("math errors")]), 2, s["fatal"])

    def test_missing_image_and_unknown_theme_stop_the_build(self):
        (self.dir / "images" / "p.png").unlink()
        s = self.build(tier=3)
        self.assertFalse(s["ok"])
        self.assertTrue(any("image not found: images/p.png" in f for f in s["fatal"]))
        self.assertEqual(s["files"], [])
        (self.dir / "images" / "p.png").write_bytes(PNG)
        s = self.build(tier=3, theme_choice="nosuchtheme")
        self.assertTrue(any("unknown theme" in f for f in s["fatal"]))

    def test_pilot_and_options(self):
        s = self.build(tier=3, pilot=True)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual([Path(f).name for f in s["files"]], ["deck_pilot.html"])
        shutil.rmtree(self.dir / "out")
        s = self.build(tier=3, instructor=False, review=False, theme_choice="chalk")
        self.assertEqual(sorted(Path(f).name for f in s["files"]), ["deck.html", "deck_notes.html"])
        self.assertEqual(s["theme"], "chalk")

    def test_leak_detection(self):
        comments = build_deck.deck_comments(BUILD_DECK.replace("\r\n", "\n"), None)
        self.assertEqual([n for n, _ in comments], [1, 1, 2])  # directives are not listed
        clean = "<html><head></head><body><p>One</p></body></html>"
        self.assertEqual(build_deck.leaks(clean, comments), [])
        noted = clean.replace("<p>One</p>", '<div class="bespoke-marp-note" data-index="0">'
                              "<p>x</p></div>")
        self.assertIn("1 presenter note(s) in the page", build_deck.leaks(noted, comments))
        shown = clean.replace("One", "an <em>author-only</em> comment that reaches nothing")
        self.assertEqual(len(build_deck.leaks(shown, comments)), 1)
        embedded = ('<script type="text/plain" id="mu-markdown" data-mu-engine>%s</script>'
                    % base64.b64encode(b"## A\n\n<!-- secret -->\n").decode())
        self.assertIn("the embedded deck still holds comments", build_deck.leaks(embedded, comments))
        directive = base64.b64encode(b"<!-- _class: lead -->\n## A\n").decode()
        self.assertEqual(build_deck.leaks(embedded.replace(embedded.split(">")[1].split("<")[0],
                                                           directive), []), [])

    def test_math_error_slide_numbers(self):
        page = ('<section id="1"></section><section id="3"><g data-mjx-error="Missing close brace">'
                '</g><g data-mml-node="mtext" fill="red" stroke="red"></g></section>'
                '<script>data-mjx-error="not this"</script>')
        self.assertEqual(build_deck.math_errors(page), [
            "slide 3: Missing close brace",
            "slide 3: a command MathJax does not know (drawn as red text)"])

    def test_stamp_after_head(self):
        page = build_deck.add_stamp("<!DOCTYPE html>\n<html>\n<head>\n<title>x</title>", "S", 2)
        self.assertEqual(page, "<!DOCTYPE html>\n<html>\n<head>\n<!-- S tier 2 -->\n<title>x</title>")

    def test_cli(self):
        proc = subprocess.run([sys.executable, str(SKILL / "scripts" / "build_deck.py"), str(self.deck),
                               "--out", str(self.dir / "out"), "--engine", "3", "--json"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        s = json.loads(proc.stdout)
        self.assertEqual((s["tier"], s["slides"], s["ok"]), (3, 2, True))

    def test_skill_md(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL).group(1)
        fields = dict(re.findall(r"^(\w+): (.*)$", front, re.MULTILINE))
        self.assertEqual(fields["name"], "marp-um")
        self.assertEqual(fields["license"], "Apache-2.0")
        self.assertLessEqual(len(fields["description"]), 200)
        self.assertLess(len(text.splitlines()), 260)
        for ref in set(re.findall(r"`((?:references|examples)/[\w./-]+)`", text)):
            self.assertTrue((SKILL / ref).exists(), ref)
        for script in set(re.findall(r"scripts/(\w+\.py)", text)):
            self.assertTrue((SKILL / "scripts" / script).is_file(), script)
        for ref in ("authoring-guide", "syntax", "conversion", "profile", "platforms"):
            self.assertTrue((SKILL / "references" / f"{ref}.md").is_file(), ref)



import os  # noqa: E402

import check_css_a11y  # noqa: E402
import check_deck  # noqa: E402
import make_theme  # noqa: E402

FIX_DECK = (
    "---\nmarp: true\ntitle: Fixes\n---\n\n## Cost $O(n^3)$ on $[0, 1]$\n\n"
    "![A plot of x on [0, 1] against $y$](images/p.png)\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
    "---\n\n<!-- _backgroundImage: url('images/q.png') -->\n\n## Background\n\n"
    "![bg left:30% fit Means with [brackets]](images/p.png)\n\n"
    "<style scoped>\nsection { background-image: url(\"images/q.png\"); }\n</style>\n\n"
    "`url(images/not-an-image.png)` is code.\n"
)


class VerifierFixesTest(unittest.TestCase):
    """Fixes from the step-3 verification: bracketed alt text, CSS url() images,
    self-contained pages, dark-theme backgrounds, captions, read-only folders,
    pilot checks, packaging README and zips."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "images").mkdir()
        (self.dir / "images" / "p.png").write_bytes(PNG)
        (self.dir / "images" / "q.png").write_bytes(PNG)
        self.deck = self.dir / "fix.md"
        self.deck.write_text(FIX_DECK, encoding="utf-8")

    def tearDown(self):
        os.chmod(self.dir, 0o755)
        self.tmp.cleanup()

    def build(self, deck=None, out=None, **kw):
        with contextlib.redirect_stderr(io.StringIO()):
            return build_deck.build(deck or self.deck, out or self.dir / "out", **kw)

    # -- images ------------------------------------------------------------

    def test_bracketed_alt_text(self):
        for md in ("![x on [0, 1] y](a.png)", "![E[X_j | X-bar]](a.png)", "![a \\] b](a.png)",
                   "![bg left:30% fit Means with [brackets]](a.png)"):
            self.assertEqual(engine.image_refs(md), ["a.png"], md)
        self.assertEqual(engine.image_refs("![a](b.png) and [c](d.png)"), ["b.png"])
        self.assertEqual(check_deck.images("![x [0, 1]](a.png)"), [("x [0, 1]", "a.png")])
        self.assertEqual(a11y_math_spans("See ![x on [0, $1$]](a.png) and $z$."), ["z"])
        r = check_deck.check_deck("## A\n\n![x on [0, 1] y](images/nope.png)\n", self.dir)
        self.assertEqual(r["errors"], ["slide 1: image not found: images/nope.png"])

    def test_css_url_images(self):
        md = engine.strip_comments(FIX_DECK)
        self.assertEqual(engine.image_refs(md), ["images/p.png", "images/p.png", "images/q.png",
                                                 "images/q.png"])
        with contextlib.redirect_stderr(io.StringIO()):
            inlined = engine.inline_images(md, self.dir)
        self.assertEqual(engine.image_refs(inlined)[0][:22], "data:image/png;base64,")
        self.assertFalse([t for t in engine.image_refs(inlined) if not t.startswith("data:")])
        self.assertIn("`url(images/not-an-image.png)`", inlined)  # code stays
        (self.dir / "images" / "q.png").unlink()
        r = check_deck.check_deck(FIX_DECK, self.dir)
        self.assertEqual(r["errors"], ["slide 2: image not found: images/q.png"])  # once
        r = check_deck.check_deck("---\nbackgroundImage: url(images/q.png)\n---\n\n## A\n", self.dir)
        self.assertEqual(r["errors"], ["front matter: image not found: images/q.png"])

    def assert_self_contained(self, s):
        self.assertTrue(s["ok"], s["fatal"])
        for f in s["files"]:
            page = Path(f).read_text(encoding="utf-8")
            self.assertEqual(build_deck.relative_images(page), [], f)
            self.assertNotIn('src="images/', page)

    def test_tier3_pages_are_self_contained(self):
        s = self.build(tier=3)
        self.assert_self_contained(s)
        self.assertEqual(s["checks"]["images (slides)"], "ok")
        notes = (self.dir / "out" / "fix_notes.html").read_text(encoding="utf-8")
        self.assertIn('alt="A plot of x on [0, 1] against $y$"', notes)
        self.assertIn('alt="Means with [brackets]"', notes)  # Marp keywords stripped
        self.assertNotIn("bg left:30%", notes)
        slides = build_deck.embedded_markdown((self.dir / "out" / "fix.html").read_text(encoding="utf-8"))
        self.assertIn("url('data:image/png;base64,", slides)
        self.assertIn('url("data:image/png;base64,', slides)

    @unittest.skipUnless(HAVE_NODE, "needs node >= 18")
    def test_tier2_pages_are_self_contained(self):
        self.assert_self_contained(self.build(tier=2))

    def test_missing_css_image_stops_tier3(self):
        (self.dir / "images" / "q.png").unlink()
        s = self.build(tier=3)
        self.assertFalse(s["ok"])
        self.assertEqual(s["fatal"], ["check_deck: slide 2: image not found: images/q.png"])

    def test_local_paths_left_are_fatal(self):
        # alt text with brackets nested twice: Marp shows the image, MD_IMAGE misses it
        self.deck.write_text("## A\n\n![a [b [c]] d](images/p.png)\n", encoding="utf-8")
        s = self.build(tier=3, notes=False, review=False)
        self.assertFalse(s["ok"])
        self.assertIn("images (slides): image left as a local path (breaks once the page moves): "
                      "images/p.png", s["fatal"])
        page = ('<img src="images/a.png"><img src="data:image/png;base64,AA"><img src="https://x.org/b.png">'
                '<div style="background:url(&quot;images/c.png&quot;)"></div><code>src="images/d.png"</code>'
                '<script>x = \'<img src="images/e.png">\'</script>')
        self.assertEqual(build_deck.relative_images(page), ["images/a.png", "images/c.png"])
        b = build_deck.Build()
        build_deck.check_images(b, "slides", '<img src="images/x.png">', ["images/x.png"] * 3)
        self.assertEqual(b.fatal, ["images (slides): image not found: images/x.png"])  # once

    def test_package_bracketed_and_css_images(self):
        for suffix in ("", "_notes", "_notes_instructor"):
            (self.dir / f"fix{suffix}.html").write_text("<p>x</p>", encoding="utf-8")
        r = package_deck.package(self.deck, self.dir / "dl")
        self.assertIn("images/p.png", r["files"])
        self.assertIn("images/q.png", r["files"])
        self.assertEqual(r["warnings"], [])

    # -- contrast on a dark paper ------------------------------------------

    def test_dark_theme_states_backgrounds(self):
        for theme in ("umich", "classic", "chalk"):
            r = check_css_a11y.check_file(SKILL / "themes" / f"{theme}.css")
            self.assertEqual((r["errors"], r["warnings"]), ([], []), theme)
        chalk = (SKILL / "themes" / "chalk.css").read_text(encoding="utf-8")
        self.assertIn("strong { color: #f4f5f7; background-color: #1e2329; }", chalk)
        self.assertIn("blockquote code [class*='hljs-'] { background-color: #333c46 !important; }", chalk)
        umich = (SKILL / "themes" / "umich.css").read_text(encoding="utf-8")
        self.assertIn("strong { color: #00274c; }", umich)  # a light theme is unchanged
        rule = [("h2", "color:#eeeeee")]
        self.assertEqual(check_css_a11y.check_rules(rule, "#1e2329")["errors"], [])
        self.assertEqual(len(check_css_a11y.check_rules(rule, "#1e2329", require_background=True)["errors"]), 1)
        # a derived dark theme gets the same backgrounds
        palette = make_theme.derive("osu", "#bb0000", "#666666", True,
                                    json.loads(make_theme.PALETTES.read_text(encoding="utf-8"))["chalk"])
        rules = check_css_a11y.css_rules(make_theme.render("osu", palette))
        self.assertEqual(check_css_a11y.check_rules(rules, palette["paper"], True, True)["errors"], [])

    def test_dark_notes_state_backgrounds(self):
        for theme, dark in (("chalk", True), ("umich", False)):
            css = make_notes.notes_css((SKILL / "themes" / f"{theme}.css").read_text(encoding="utf-8"))
            r = check_css_a11y.check_rules(check_css_a11y.css_rules(css), "#1e2329" if dark else "#fdfdfc",
                                           theme_only=True, require_background=True)
            self.assertEqual(r["errors"], [], theme)
            self.assertEqual(".mu-callout strong" in css, dark)
            self.assertNotIn("blockquote code [class*='hljs-']", css)  # the slides' box-only rule

    def test_chalk_build_has_no_contrast_problems(self):
        s = self.build(tier=3, theme_choice="chalk")
        self.assertTrue(s["ok"], s["fatal"])
        self.assertFalse([w for w in s["warnings"] if "contrast" in w])

    # -- captions and titles -----------------------------------------------

    def test_notes_caption_is_plain_text(self):
        s = self.build(tier=3, instructor=False, review=False)
        self.assertTrue(s["ok"], s["fatal"])
        notes = (self.dir / "out" / "fix_notes.html").read_text(encoding="utf-8")
        self.assertIn('aria-label="Table 1. Cost O(n^3) on [0, 1]"', notes)
        self.assertIn(">Table 1. Cost O(n^3) on [0, 1]</caption>", notes)

    def test_review_titles_and_fixes(self):
        info = make_review.slide_info(FIX_DECK)
        self.assertEqual(info[0]["title"], "Cost O(n^3) on [0, 1]")
        out = self.dir / "fix_review.html"
        with contextlib.redirect_stderr(io.StringIO()):
            make_review.build_review(self.deck, UMICH, out)
        page = out.read_text(encoding="utf-8")
        self.assertIn("window.MarpUMViewer = { afterRender }", page)
        self.assertIn("window.MarpUMViewer.afterRender(host, result.math)", page)
        self.assertLess(page.index("window.MarpUMViewer = {"), page.index("MarpUMViewer.afterRender(host"))
        if CHROME:
            dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run",
                                  f"--user-data-dir={self.dir / 'chrome'}", "--virtual-time-budget=30000",
                                  "--window-size=1400,1000", "--dump-dom", out.as_uri()],
                                 capture_output=True, text=True, timeout=120).stdout
            self.assertIn('data-mu-review-ready="1"', dom)
            self.assertRegex(dom, r"<caption[^>]*>Cost O\(n\^3\) on \[0, 1\]</caption>")
            self.assertIn('aria-label="O(n^3)"', dom)
            self.assertIn("Slide 1: Cost O(n^3) on [0, 1]", dom)

    # -- build mechanics ---------------------------------------------------

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can write anywhere")
    def test_read_only_folder(self):
        os.chmod(self.dir, 0o555)
        s = self.build(out=self.dir, tier=3)
        self.assertFalse(s["ok"])
        self.assertEqual(s["fatal"], [f"output: cannot write to {self.dir} (read-only?): "
                                      "pass --out <writable folder>"])
        with tempfile.TemporaryDirectory() as out:
            s = self.build(out=Path(out), tier=3)  # elsewhere it builds
            self.assertTrue(s["ok"], s["fatal"])

    def test_pilot_checks_slides_and_notes(self):
        s = self.build(tier=3, pilot=True)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual([Path(f).name for f in s["files"]], ["fix_pilot.html"])
        self.assertEqual(sorted(p.name for p in (self.dir / "out").iterdir()), ["fix_pilot.html"])
        for name in ("comments in slides", "math (student notes)", "math (instructor notes)",
                     "images (slides)", "contrast (student notes)"):
            self.assertEqual(s["checks"][name], "ok", name)

    @unittest.skipUnless(HAVE_NODE, "needs node >= 18")
    def test_pilot_reports_math_errors(self):
        self.deck.write_text("## Bad\n\n$\\frac{1}{2$ and $\\nosuchmacro{x}$\n", encoding="utf-8")
        s = self.build(tier=2, pilot=True)
        self.assertFalse(s["ok"])
        self.assertEqual(len([f for f in s["fatal"] if f.startswith("math errors (slides)")]), 2)
        self.assertEqual([Path(f).name for f in s["files"]], ["fix_pilot.html"])

    # -- packaging ---------------------------------------------------------

    def readme(self, notes_html: str, **kw) -> str:
        for suffix in ("", "_notes_instructor"):
            (self.dir / f"fix{suffix}.html").write_text("<p>x</p>", encoding="utf-8")
        (self.dir / "fix_notes.html").write_text(notes_html, encoding="utf-8")
        r = package_deck.package(self.deck, self.dir / "dl", **kw)
        with zipfile.ZipFile(r["zip"]) as zf:
            return zf.read("fix/README.md").decode()

    def test_readme_theme_and_offline(self):
        self.deck.write_text(FIX_DECK.replace("marp: true", "marp: true\ntheme: coursetheme"), encoding="utf-8")
        (self.dir / "coursetheme.css").write_text("/* @theme coursetheme */", encoding="utf-8")
        text = self.readme("")
        self.assertIn("build_deck.py fix.md --offline`", text)  # no CDN script: built --offline
        text = self.readme("", theme="umich")
        self.assertIn("not the deck's own `theme: coursetheme`", text)
        self.assertIn("--theme umich --offline`", text)
        self.deck.write_text(FIX_DECK, encoding="utf-8")
        cdn = f'<script defer src="{make_notes.CDN_MATHJAX}"></script>'
        text = self.readme(cdn)
        self.assertIn("build_deck.py fix.md`", text)
        self.assertIn("load their math renderer from the web", text)
        text = self.readme("<script>MathJax = {}</script>", theme="chalk")
        self.assertIn("build_deck.py fix.md --theme chalk --offline`", text)
        self.assertIn("while the deck names none", text)
        self.assertIn("carry their own math renderer", text)
        self.assertNotIn("from the web", text)

    def test_package_removes_pilot_review_from_downloads(self):
        for suffix in ("", "_notes", "_notes_instructor"):
            (self.dir / f"fix{suffix}.html").write_text("<p>x</p>", encoding="utf-8")
        (self.dir / "dl").mkdir()
        (self.dir / "dl" / "fix_review.html").write_text("old", encoding="utf-8")
        (self.dir / "dl" / "fix_pilot.html").write_text("pilot", encoding="utf-8")
        r = package_deck.package(self.deck, self.dir / "dl")
        self.assertEqual(sorted(p.name for p in (self.dir / "dl").iterdir()), ["fix.html", "fix.zip"])
        for name in ("fix_review.html", "fix_pilot.html"):
            self.assertTrue(any(f"removed the stale {name}" in w for w in r["warnings"]), name)
        (self.dir / "fix_review.html").write_text("current", encoding="utf-8")
        package_deck.package(self.deck, self.dir)  # the build folder itself: kept
        self.assertTrue((self.dir / "fix_review.html").is_file())

    def test_build_zips(self):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import build_zips
        finally:
            sys.path.remove(str(ROOT / "tools"))
        self.assertEqual(build_zips.gemini_name("viewer.js", SKILL / "scripts" / "viewer" / "viewer.js"),
                         "viewer.js")
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "big"
            skill.mkdir()
            for i in range(build_zips.MAX_FILES + 1):
                (skill / f"f{i}.md").write_text("x", encoding="utf-8")
            self.assertEqual(len(build_zips.size_warnings(skill)), 1)
            (skill / "f0.md").write_bytes(b"x" * (build_zips.MAX_BYTES + 1))
            self.assertEqual(len(build_zips.size_warnings(skill)), 2)
        vendor = build_zips.yaml_vendor()  # for load_yaml when PyYAML is not installed
        self.assertTrue((vendor / "yaml" / "__init__.py").is_file())
        self.assertEqual(vendor.name, "_vendor")


def a11y_math_spans(md: str) -> list[str]:
    import a11y_math
    return a11y_math.tex_spans(md)


import time  # noqa: E402

import measure_slides  # noqa: E402

RUN_DECK = (
    "---\nmarp: true\ntheme: umich\n---\n\n"
    "## Fits\n\n- one short bullet\n\n<!-- retyped: page 4 -->\n<!-- notes-skip -->\n\n---\n\n"
    "![bg right:50% fit A one-pixel picture](images/p.png)\n\n## Narrow\n\n"
    "- This bullet has far too many words to stay on one line in the narrow text column beside "
    "the picture\n- short\n\n---\n\n"
    "## Too tall\n\n" + "\n".join(f"- bullet {i}" for i in range(16)) + "\n"
)


class RunFixesTest(unittest.TestCase):
    """Fixes from four example runs: markers, the overflow estimate, sources in
    the zip, tier reasons, measuring in a browser, and no __pycache__."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-runs-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "p.png").write_bytes(PNG)

    @staticmethod
    def est(md: str, folder: Path = Path(".")) -> float:
        return check_deck.estimate(md, folder)

    def png(self, name: str, w: int, h: int) -> Path:
        path = self.tmp / name
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(8) + struct.pack(">II", w, h))
        return path

    # -- check_deck: markers -------------------------------------------------

    def test_retyped_and_notes_skip_are_markers(self):
        md = ("## A\n\n<!-- retyped: page 4 -->\n<!-- notes-skip -->\n<!-- unverified: no R -->\n"
              "<!-- just for me -->\n<!-- note: hi -->\n")
        r = check_deck.check_deck(md, self.tmp)
        counts = {k: v for k, v in r["comments"].items() if v}
        self.assertEqual(counts, {"retyped": 1, "notes-skip": 1, "unverified": 1, "plain": 1, "note": 1})
        self.assertEqual(r["retyped"], [{"slide": 1, "source": "page 4"}])
        self.assertEqual(check_deck.comment_summary(r["comments"]),
                         "callouts (note 1); markers (unverified 1, retyped 1, notes-skip 1); "
                         "plain 1 (reach no output)")
        run = subprocess.run([sys.executable, str(SKILL / "scripts" / "check_deck.py"),
                              str(self.write("m.md", md))], capture_output=True, text=True)
        self.assertIn("retyped from the source, slide 1: page 4", run.stdout)
        self.assertIn("markers (", run.stdout)

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    # -- check_deck: the estimate ------------------------------------------

    def test_tall_display_rows_and_boxed_math(self):
        w = check_deck.WEIGHTS
        plain = "$$\n\\begin{aligned}\na &= b \\\\\nc &= d\n\\end{aligned}\n$$"
        tall = "$$\n\\begin{aligned}\na &= \\frac{1}{n}\\sum_{i=1}^n x_i \\\\\nc &= d\n\\end{aligned}\n$$"
        self.assertEqual(self.est(tall) - self.est(plain), w["math_tall_rows"])
        boxed = "> **Proof.**\n" + "\n".join("> " + line for line in tall.split("\n"))
        self.assertEqual(self.est(boxed) - self.est("> **Proof.**") - (self.est(tall) - w["slide"]),
                         w["boxed_math"])
        self.assertEqual(check_deck.math_rows("$$\\begin{cases} 1 & x \\\\ 0 \\end{cases}$$"), (2, 0))
        self.assertEqual(check_deck.math_rows("x \\\\[4pt] \\max_i y"), (2, 1))

    def test_inline_fraction_and_wrapped_heading(self):
        w = check_deck.WEIGHTS
        self.assertEqual(self.est("$\\frac{a}{b}$ text") - self.est("$a/b$ text"), w["tall_text_lines"])
        self.assertFalse(check_deck.tall_inline("costs \\$5 and $\\tfrac{1}{2}$"))
        long = "## " + "word " * 30
        self.assertEqual(self.est(long) - self.est("## word"), 2 * w["heading_lines"])

    def test_table_rows_wrap_by_visible_text(self):
        w = check_deck.WEIGHTS
        head = "| a | b |\n|---|---|\n"
        short = self.est(head + "| x | y |")
        self.assertEqual(self.est(head + f"| {'word ' * 10} | {'word ' * 10} |") - short,
                         w["table_row_lines"])
        # long TeX source, short visible text: no extra line
        tex = "$\\mathbf{x}_{\\mathrm{i}}^{\\mathrm{T}}\\boldsymbol{\\beta}$ " * 6
        self.assertEqual(self.est(head + f"| {tex} | y |"), short)

    def test_inline_images_capped_and_sized(self):
        w = check_deck.WEIGHTS
        self.png("wide.png", 1600, 900)
        base = w["slide"]
        # w: wider than the text column: the theme caps it at the column
        self.assertAlmostEqual(self.est("![w:2000 alt](wide.png)", self.tmp) - base,
                               check_deck.COLUMN_PX * 900 / 1600)
        # beside a right:40% background, the column is 60% wide
        self.assertAlmostEqual(
            self.est("![bg right:40% fit x](p.png)\n\n![w:1000 alt](wide.png)", self.tmp) - base,
            0.6 * check_deck.COLUMN_PX * 900 / 1600)
        self.assertEqual(self.est("![h:300 w:2000 alt](wide.png)", self.tmp) - base, 300)
        self.assertEqual(self.est("![w:400 alt](wide.png) ![w:800 alt](wide.png)", self.tmp) - base, 450)
        # a picture in a table cell makes its row as tall as the picture
        table = "| a | b |\n|---|---|\n| ![h:250 x](wide.png) | ![h:150 y](wide.png) |"
        self.assertEqual(self.est(table, self.tmp), base + w["tables"] + 2 * w["table_rows"] + 250)
        # unknown size: w: alone gives at most the default
        self.assertEqual(self.est("![w:120 alt](none.png)", self.tmp) - base, 120)

    def test_image_sizes_from_jpeg_webp_svg(self):
        jpeg = (b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", 16) + bytes(14) +
                b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 480, 640) + bytes(12))
        (self.tmp / "a.jpg").write_bytes(jpeg)
        self.assertEqual(check_deck.image_size(self.tmp / "a.jpg"), (640, 480))
        webp = b"RIFF" + bytes(4) + b"WEBPVP8X" + bytes(8) + (799).to_bytes(3, "little") + \
            (599).to_bytes(3, "little")
        (self.tmp / "a.webp").write_bytes(webp)
        self.assertEqual(check_deck.image_size(self.tmp / "a.webp"), (800, 600))
        (self.tmp / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 150">')
        self.assertEqual(check_deck.image_size(self.tmp / "a.svg"), (300.0, 150.0))
        (self.tmp / "b.svg").write_text('<svg width="200px" height="100" viewBox="0 0 1 1">')
        self.assertEqual(check_deck.image_size(self.tmp / "b.svg"), (200.0, 100.0))

    # -- package_deck: sources ---------------------------------------------

    def test_package_takes_the_sources(self):
        deck_dir = self.tmp / "deck"
        shutil.copytree(SMOKE.parent, deck_dir)
        deck = deck_dir / "smoke.md"
        for suffix in ("", "_notes", "_notes_instructor"):
            (deck_dir / f"smoke{suffix}.html").write_text("<p>page</p>")
        files = {"check.py": "print(1)\n", "plot.jl": "1\n", "app.js": "1\n", "app.min.js": "1\n",
                 "gen.js": "1\n", "gen.ts": "1\n", "build_deck.py": "copied skill script\n",
                 "notes.txt": "not a script\n", "runs/session.R": "x <- 1\n",
                 "runs/session.out": "> x <- 1\n", "code/fisher.cpp": "int main() {}\n",
                 "code/run_all.sh": "g++ fisher.cpp\n", "code/fisher.o": "obj",
                 "code/__pycache__/x.pyc": "c", "code/build/out.txt": "b",
                 "figures-src/fig1.R": "plot(1)\n", ".hidden.R": "1\n"}
        for name, text in files.items():
            (deck_dir / name).parent.mkdir(parents=True, exist_ok=True)
            (deck_dir / name).write_text(text)
        (deck_dir / "code" / "fisher").write_bytes(b"\xcf\xfa\xed\xfe" + bytes(60))  # Mach-O
        (deck_dir / "code" / "MZnotes.txt").write_text("MZ is just text here\n")
        r = package_deck.package(deck, self.tmp / "out")
        inner = set(r["files"])
        for name in ("make_figures.R", "check.py", "plot.jl", "app.js", "runs/session.R",
                     "runs/session.out", "code/fisher.cpp", "code/run_all.sh", "code/MZnotes.txt",
                     "figures-src/fig1.R"):
            self.assertIn(name, inner)
        for name in ("app.min.js", "gen.js", "build_deck.py", "notes.txt", "code/fisher.o",
                     "code/fisher", "code/__pycache__/x.pyc", "code/build/out.txt", ".hidden.R",
                     "fill_outputs.py"):
            self.assertNotIn(name, inner)
        with zipfile.ZipFile(r["zip"]) as zf:
            readme = zf.read("smoke/README.md").decode()
            mode = zf.getinfo("smoke/code/run_all.sh").external_attr >> 16
        self.assertEqual(mode, 0o755)
        for text in ("`code/`", "`runs/`", "`figures-src/`", "`make_figures.R`"):
            self.assertIn(text, readme)

    # -- engine: why a tier ------------------------------------------------

    def test_tier_reasons(self):
        def fake(which: dict, outputs: dict):
            return (unittest.mock.patch.object(engine.shutil, "which", lambda n: which.get(n)),
                    unittest.mock.patch.object(engine, "tool_output", lambda cmd: outputs.get(cmd[0], "")))

        old_cli = "@marp-team/marp-cli v4.3.1 (w/ @marp-team/marp-core v4.3.0)\n"
        cases = [
            ({"marp": "m", "node": "n"}, {"marp": old_cli, "node": "v25.2.1\n"}, 2,
             ("marp-cli 4.3.1 (marp-core 4.3.0) found; tier 1 needs marp-cli 4.5.x", "tier 2: Node v25.2.1")),
            ({"node": "n"}, {"node": "v16.0.0\n"}, 3,
             ("no marp-cli on PATH", "tier 2 needs Node 18 or newer")),
            ({}, {}, 3, ("no Node on PATH",)),
            ({"marp": "m"}, {"marp": "@marp-team/marp-cli v4.5.1 (w/ @marp-team/marp-core v4.4.0)"}, 1,
             ("tier 1: @marp-team/marp-cli v4.5.1",)),
        ]
        for which, outputs, tier, parts in cases:
            a, b = fake(which, outputs)
            with a, b:
                got, reason = engine.explain_tier()
                self.assertEqual(got, tier, reason)
                self.assertEqual(engine.detect_tier(), tier)
            for part in parts:
                self.assertIn(part, reason)

    # -- build_deck: tier reason and overflow ------------------------------

    def build(self, **kw):
        deck = self.write("run.md", RUN_DECK)
        with contextlib.redirect_stderr(io.StringIO()):
            return build_deck.build(deck, self.tmp / "out", **kw)

    def test_estimate_without_measuring(self):
        s = self.build(tier=3, notes=False, measure=False)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual(s["tier_reason"], "tier 3 chosen with --engine 3")
        self.assertEqual(s["overflow"]["method"], "estimate")
        self.assertEqual([o["slide"] for o in s["overflow"]["slides"]], [3])
        self.assertIn(build_deck.ESTIMATE_ONLY, s["checks"]["overflow estimate"])
        self.assertEqual(s["retyped"], [{"slide": 1, "source": "page 4"}])
        with unittest.mock.patch.object(measure_slides, "find_browser", lambda: None):
            s = self.build(tier=3, notes=False, measure=True)
        self.assertTrue(any("no Chrome, Chromium or Edge found" in w for w in s["warnings"]))
        self.assertEqual(s["overflow"]["method"], "estimate")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            build_deck.print_summary(s)
        self.assertIn("engine: tier 3; tier 3 chosen with --engine 3", out.getvalue())
        self.assertIn("estimate only; open the review page to measure", out.getvalue())

    @unittest.skipUnless(CHROME, "needs Chrome or Chromium")
    def test_measured_overflow_and_bullet_wraps(self):
        for review in (True, False):  # with --no-review, a temporary review page is measured
            s = self.build(tier=3, notes=False, review=review, measure=None)
            self.assertTrue(s["ok"], s["fatal"])
            o = s["overflow"]
            self.assertEqual(o["method"], "measured")
            self.assertEqual([x["slide"] for x in o["slides"]], [3])
            self.assertRegex(o["slides"][0]["problem"], r"^\d+ px too tall")
            self.assertEqual([(x["slide"], x["title"]) for x in o["wraps"]], [(2, "Narrow")])
            self.assertRegex(o["wraps"][0]["item"], r"\(\d lines\)$")
            self.assertFalse(any("may overflow" in w for w in s["warnings"]))
            self.assertTrue(any(w.startswith("overflow, slide 3 (Too tall): ") for w in s["warnings"]))
            self.assertTrue(any(w.startswith('bullet wraps, slide 2 (Narrow): "This bullet')
                                for w in s["warnings"]))
            self.assertEqual(s["checks"]["bullet wraps (measured)"], "1 bullet(s) wrap")
            names = sorted(Path(f).name for f in s["files"])
            self.assertEqual("run_review.html" in names, review)

    def test_measure_flags(self):
        ap_args = [sys.executable, str(SKILL / "scripts" / "build_deck.py"),
                   str(self.write("run.md", RUN_DECK)), "--engine", "3", "--no-notes",
                   "--no-review", "--measure", "--no-measure"]
        run = subprocess.run(ap_args, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)  # mutually exclusive
        self.assertIn("not allowed with argument", run.stderr)

    def test_read_measurements(self):
        dom = ('<html data-mu-review-ready="1"><body><script type="application/json" id="mu-measured">'
               '{"overflow": [[3, "9 px too tall"]], "wraps": [], "math": [], "sizes": [], "slides": 3}'
               '</script></body></html>')
        self.assertEqual(measure_slides.read_result(dom)["overflow"], [[3, "9 px too tall"]])
        with self.assertRaisesRegex(measure_slides.MeasureError, "could not draw"):
            measure_slides.read_result('<html data-mu-review-ready="error">')
        with self.assertRaisesRegex(measure_slides.MeasureError, "did not finish"):
            measure_slides.read_result("<html>")
        with unittest.mock.patch.dict(os.environ, {"CHROME_PATH": str(self.tmp / "images" / "p.png")}):
            self.assertEqual(measure_slides.find_browser(), str(self.tmp / "images" / "p.png"))

    def test_browser_commands(self):
        pipe = measure_slides.browser_command("chrome", self.tmp, "file:///x.html", pipe=True)
        dump = measure_slides.browser_command("chrome", self.tmp, "file:///x.html")
        self.assertIn("--remote-debugging-pipe", pipe)
        self.assertFalse([a for a in pipe if a.startswith("--virtual-time") or a == "--dump-dom"])
        self.assertIn("--dump-dom", dump)
        for cmd in (pipe, dump):
            self.assertIn("--no-proxy-server", cmd)
            self.assertIn("--disable-renderer-backgrounding", cmd)
            self.assertEqual(cmd[-1], "file:///x.html")

    @unittest.skipUnless(CHROME and os.name == "posix", "needs Chrome or Chromium on macOS or Linux")
    def test_pipe_route_measures_and_reports_a_stuck_page(self):
        page = self.tmp / "r_review.html"
        make_review.build_review(self.write("run.md", RUN_DECK), UMICH, page)
        piped = measure_slides.read_result(measure_slides.run_browser_pipe(CHROME, page, 120))
        dumped = measure_slides.read_result(measure_slides.run_browser_dump(CHROME, page, 120))
        self.assertEqual(piped["overflow"], dumped["overflow"])
        self.assertEqual(piped["wraps"], dumped["wraps"])
        self.assertEqual(piped["slides"], dumped["slides"])
        # a page that never reports: a clear message after the timeout, not a hang
        stuck = measure_slides.PAGE_STATE.replace("out ? out.textContent : null", "null")
        started = time.monotonic()
        with unittest.mock.patch.object(measure_slides, "PAGE_STATE", stuck), \
                self.assertRaisesRegex(measure_slides.MeasureError,
                                       r"did not finish measuring \(page \w+; measuring code loaded\); "
                                       r"stopped waiting after 3 s"):
            measure_slides.run_browser_pipe(CHROME, page, 3)
        self.assertLess(time.monotonic() - started, 15)
        with self.assertRaisesRegex(measure_slides.MeasureError, "did not answer; the browser exited"):
            measure_slides.run_browser_pipe("/usr/bin/false", page, 10)

    def test_review_page_has_the_wrap_check(self):
        out = self.tmp / "r.html"
        make_review.build_review(self.write("run.md", RUN_DECK), UMICH, out)
        page = out.read_text(encoding="utf-8")
        self.assertIn('<div id="mu-check-wrap"></div>', page)
        self.assertIn("WRAP_LINES", page)
        self.assertIn("mu-measured", page)

    # -- no bytecode in the skill folder -----------------------------------

    def test_scripts_write_no_bytecode(self):
        scripts = SKILL / "scripts"
        siblings = {p.stem for p in scripts.glob("*.py")} | {"markdown", "yaml"}
        for path in sorted(scripts.glob("*.py")):
            lines = path.read_text(encoding="utf-8").splitlines()
            flag = next((i for i, line in enumerate(lines)
                         if line.startswith("sys.dont_write_bytecode = True")), None)
            self.assertIsNotNone(flag, path.name)
            first = next((i for i, line in enumerate(lines)
                          if re.match(r"(?:import|from) (\w+)", line)
                          and re.match(r"(?:import|from) (\w+)", line).group(1) in siblings), None)
            if first is not None:
                self.assertLess(flag, first, path.name)
        # a build run from a copy of the skill leaves no __pycache__ in it
        copy = self.tmp / "skill"
        shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("__pycache__", "examples"))
        deck = self.write("run.md", RUN_DECK)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
        run = subprocess.run([sys.executable, str(copy / "scripts" / "build_deck.py"), str(deck),
                              "--engine", "3", "--no-measure", "--out", str(self.tmp / "o")],
                             capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(list(copy.rglob("__pycache__")), [])



class WrapUpTest(unittest.TestCase):
    """Measuring that fails in a browser, the Gemini .js names, the title order
    field and the smoke deck's figure slide."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-wrapup-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "p.png").write_bytes(PNG)

    def test_failed_measuring_is_named(self):
        deck = self.tmp / "run.md"
        deck.write_text(RUN_DECK, encoding="utf-8")

        def fail(page, browser):
            raise measure_slides.MeasureError("the page did not finish")

        with unittest.mock.patch.object(measure_slides, "find_browser", lambda: "/x/Google Chrome"), \
                unittest.mock.patch.object(measure_slides, "measure", fail), \
                contextlib.redirect_stderr(io.StringIO()):
            s = build_deck.build(deck, self.tmp / "out", tier=3, notes=False, measure=None)
        self.assertTrue(s["ok"], s["fatal"])
        o = s["overflow"]
        self.assertEqual((o["method"], o["browser"], o["error"]),
                         ("estimate", "Google Chrome", "the page did not finish"))
        self.assertIn("measuring failed in Google Chrome: the page did not finish; estimate only",
                      s["warnings"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            build_deck.print_summary(s)
        self.assertIn("overflow: measuring failed in Google Chrome: the page did not finish; "
                      "estimate only", out.getvalue())
        self.assertNotIn("no browser used", out.getvalue())

    def test_gemini_zip_keeps_js_names(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import build_zips
        js = SKILL / "scripts" / "render_node.js"
        self.assertEqual(build_zips.gemini_name("scripts/render_node.js", js), "scripts/render_node.js")
        r = SKILL / "examples" / "smoke-test" / "make_figures.R"
        self.assertEqual(build_zips.gemini_name("make_figures.R", r), "make_figures.R.txt")
        platforms = (SKILL / "references" / "platforms.md").read_text(encoding="utf-8")
        self.assertNotIn("renames every `.js`", platforms)

    def test_title_order_documented(self):
        profile = (SKILL / "references" / "profile.md").read_text(encoding="utf-8")
        self.assertIn("| `title_order` |", profile)
        template = (SKILL / "examples" / "profiles" / "template.yaml").read_text(encoding="utf-8")
        self.assertRegex(template, r"(?m)^title_order: title-first")

    def test_example_profile_is_generic(self):
        path = SKILL / "examples" / "profiles" / "umich.yaml"
        text = path.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^theme: umich$")
        self.assertRegex(text, r"(?m)^title_order: course-first")
        self.assertRegex(text, r"(?m)^course: DEPT 000$")
        self.assertFalse((SKILL / "examples" / "profiles" / "bios615.yaml").exists())
        pattern = re.compile(r"bios615|biostat ?615|FA25|Fall 2025", re.I)
        for f in [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")), path]:
            self.assertIsNone(pattern.search(f.read_text(encoding="utf-8")), f.name)

    def test_faithful_conversion_keeps_source_errors(self):
        conv = (SKILL / "references" / "conversion.md").read_text(encoding="utf-8")
        self.assertIn("**exactly as written**", conv)
        self.assertIn("kept as in the source. -->", conv)
        self.assertIn("where the profile's `title_order` puts it", conv)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("list of apparent\nsource errors kept as written", skill)
        profile = (SKILL / "references" / "profile.md").read_text(encoding="utf-8")
        self.assertIn("faithful or reworked, ask that one question", profile.replace("\n", " "))

    def test_smoke_figure_slide_bullets_are_short(self):
        md = (SKILL / "examples" / "smoke-test" / "smoke.md").read_text(encoding="utf-8")
        slide = md.split("## 6. A figure beside the text", 1)[1].split("\n---", 1)[0]
        bullets = [line for line in slide.splitlines() if line.startswith("- ")]
        self.assertEqual(len(bullets), 4)
        self.assertTrue(all(len(b) <= 45 for b in bullets), bullets)


sys.path.insert(0, str(ROOT / "tools"))
import build_zips  # noqa: E402

GEMINI_LEFT_OUT = ("scripts/measure_slides.py", "scripts/fill_outputs.py")
GEMINI_DECK = """---
title: "Gemini copy"
---
<!-- _class: lead -->
# Gemini copy

---

## Output

```r
> mean(1:10)
```

<!-- unverified: no R here -->
```text
[output: run snippets/slide-02.R]
```
"""


class GeminiCopyTest(unittest.TestCase):
    """A copy of the skill without measure_slides.py and fill_outputs.py still
    builds and packages (harmless robustness, kept from the dropped Gemini
    zip); marp-um gets no Gemini zip (GEMINI_SKIP)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="marp-um-gemini-"))
        cls.skill = cls.tmp / "marp-um"
        shutil.copytree(SKILL, cls.skill, ignore=shutil.ignore_patterns("__pycache__"))
        for rel in GEMINI_LEFT_OUT:
            (cls.skill / rel).unlink()
        cls.work = cls.tmp / "work"
        (cls.work / "snippets").mkdir(parents=True)
        (cls.work / "snippets" / "slide-02.R").write_text("mean(1:10)\n", encoding="utf-8")
        cls.deck = cls.work / "gem.md"
        cls.deck.write_text(GEMINI_DECK, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def run_script(self, name: str, *args: str) -> subprocess.CompletedProcess:
        proc = subprocess.run([sys.executable, str(self.skill / "scripts" / name), *args],
                              capture_output=True, text=True)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc

    def test_build_estimates_without_measure_slides(self):
        out = self.tmp / "build-json"
        s = json.loads(self.run_script("build_deck.py", str(self.deck), "--out", str(out),
                                       "--engine", "3", "--json").stdout)
        note = "estimate only (measuring not available in this copy of the skill)"
        self.assertTrue(s["ok"])
        self.assertEqual(s["overflow"]["method"], "estimate")
        self.assertEqual(s["overflow"]["note"], note)
        self.assertTrue(s["checks"]["overflow estimate"].endswith(note))
        self.assertTrue(s["unverified"])
        proc = self.run_script("build_deck.py", str(self.deck), "--out", str(self.tmp / "build"),
                               "--engine", "3", "--measure")
        self.assertIn(f"overflow: {note}: 0 slide(s) may overflow", proc.stdout)
        self.assertIn(f"warning: measure: {note}", proc.stdout)

    def test_package_without_fill_outputs(self):
        html = self.tmp / "html"
        self.run_script("build_deck.py", str(self.deck), "--out", str(html), "--engine", "3")
        out = self.tmp / "package"
        proc = self.run_script("package_deck.py", str(self.deck), "--out", str(out),
                               "--html-dir", str(html))
        self.assertIn("fill_outputs.py is not in this copy of the skill", proc.stderr)
        with zipfile.ZipFile(out / "gem.zip") as zf:
            names = set(zf.namelist())
            readme = zf.read("gem/README.md").decode()
        self.assertIn("gem/snippets/slide-02.R", names)
        self.assertNotIn("gem/fill_outputs.py", names)
        self.assertIn("https://github.com/hyunminkang/skills/tree/main/skills/marp-um/scripts",
                      readme)
        self.assertIn("python3 fill_outputs.py gem.md", readme)

    def test_zips(self):
        self.assertIn("marp-um", build_zips.GEMINI_SKIP)
        self.assertNotIn("canvas-quizbank", build_zips.GEMINI_SKIP)
        self.assertFalse(hasattr(build_zips, "GEMINI_EXCLUDE"))
        out = self.tmp / "zips"
        out.mkdir()
        build_zips.write_zip(out / "claude.zip", "marp-um/", SKILL)
        with zipfile.ZipFile(out / "claude.zip") as zf:
            claude = set(zf.namelist())
        for rel in GEMINI_LEFT_OUT:
            self.assertIn(f"marp-um/{rel}", claude)



CHAT_DECK = """---
marp: true
title: "Chat fixes"
---

<!-- _class: lead -->
# Chat fixes

---

## Shown code, no output

```r
f <- function(x) x + 1
```

---

## Output

```r
> mean(1:10)
```

<!-- unverified: no R here -->
```text
[output: run snippets/slide-03.R]
```

---

## More output

```r
> sd(1:10)
```

<!-- unverified: no R here -->
```text
[output: run snippets/slide-04.R]
```
"""

TITLE_DECK = (
    "---\nmarp: true\ntheme: umich\n---\n\n"
    "## Short title\n\n- one bullet\n\n---\n\n"
    "![bg right:60% fit A one-pixel picture](images/p.png)\n\n"
    "## A slide title far too long to fit on one line beside a wide figure\n\n- short\n"
)

HANDOVER = """# Hand-over: chat fixes

Download these two files:
1. chat.html: the slides; open in a browser.
2. chat.zip: the slides, notes and review page.
   Unzip and open the folder in VS Code.

Built with engine tier 3, 4 slides.

## Files

- chat.html
- chat.zip

## Defaults

- audience: PhD students

```bash
# a comment, not a heading
```
"""


class ChatFixesTest(unittest.TestCase):
    """Fixes from the chat runs (2026-11-03): the chat gate at the top of
    SKILL.md, the exact unverified-output line, no Gemini zip for marp-um,
    one rule for failed measuring, title wraps, the README's notes and its
    rebuild steps, and no process remarks in notes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-chat-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "p.png").write_bytes(PNG)
        (self.tmp / "snippets").mkdir()
        for name in ("slide-02.R", "slide-03.R", "slide-04.R"):
            (self.tmp / "snippets" / name).write_text("1\n", encoding="utf-8")
        self.deck = self.tmp / "chat.md"
        self.deck.write_text(CHAT_DECK, encoding="utf-8")

    def test_chat_gate_comes_first(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        body = text.split("\n---\n", 1)[1]
        gate = body[:body.index("## Outputs")]
        self.assertIn("/mnt/data/", gate)
        self.assertIn("/mnt/user-data/", gate)
        self.assertIn('"just build it"', gate)
        self.assertEqual(gate.count("END THE TURN"), 3)
        self.assertIn("never gets built in the first reply", gate)
        self.assertIn("**Outline**", gate)
        self.assertIn("**Pilot.**", gate)
        self.assertLess(body.index("FIRST: in a chat"), body.index("## Outputs"))
        self.assertLess(len(text.splitlines()), 260)
        self.assertNotIn("Gemini", text)
        self.assertIn("paste `handover.txt` as your reply", text)  # the scripts write the shape
        self.assertIn("exactly as the build lists them", text)
        self.assertIn("never retry it or run `measure_slides.py`", text)
        self.assertNotIn("(never retry it)", text)
        self.assertIn("In a coding agent,\n  `scripts/measure_slides.py", text)
        self.assertIn("final facts\nonly, no chat history", text)
        profile = (SKILL / "references" / "profile.md").read_text(encoding="utf-8")
        self.assertIn("at the end of the outline message, which ends the turn", profile)

    def test_unverified_line_matches_the_snippets(self):
        r = check_deck.unverified_outputs(CHAT_DECK, self.tmp)
        self.assertEqual(r["slides"], [3, 4])
        self.assertEqual(r["snippets"], ["snippets/slide-03.R", "snippets/slide-04.R"])
        self.assertEqual(r["orphans"], ["snippets/slide-02.R"])
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["line"], "Unverified output: slides 3, 4 (snippets/slide-03.R, "
                                    "snippets/slide-04.R): run fill_outputs.py, then rebuild.")
        one = CHAT_DECK.split("\n---\n\n## More output")[0]
        self.assertEqual(check_deck.unverified_outputs(one, self.tmp)["line"],
                         "Unverified output: slide 3 (snippets/slide-03.R): run fill_outputs.py, "
                         "then rebuild.")
        self.assertEqual(check_deck.unverified_outputs("## A\n", self.tmp / "none")["line"],
                         "Unverified output: none.")
        s = build_deck.build(self.deck, self.tmp / "out", tier=3, notes=False, measure=False)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual(s["unverified_output"]["slides"], [3, 4])
        self.assertTrue(any(w.startswith("snippets: snippets/slide-02.R fills no placeholder")
                            for w in s["warnings"]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            build_deck.print_summary(s)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[-2], r["line"])
        self.assertEqual(lines[-1], "Build OK.")

    def test_package_readme_nests_the_notes(self):
        html = self.tmp / "html"
        build_deck.build(self.deck, html, tier=3, measure=False)
        (self.tmp / "handover.md").write_text(HANDOVER, encoding="utf-8")
        out = self.tmp / "dl"
        run = subprocess.run([sys.executable, str(SKILL / "scripts" / "package_deck.py"),
                              str(self.deck), "--out", str(out), "--html-dir", str(html),
                              "--notes", str(self.tmp / "handover.md")],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Unverified output: slides 3, 4 (snippets/slide-03.R, snippets/slide-04.R)",
                      run.stdout)
        with zipfile.ZipFile(out / "chat.zip") as zf:
            readme = zf.read("chat/README.md").decode()
        # one H1, the README's own (the other "# " line is the comment in the bash block)
        self.assertEqual(re.findall(r"(?m)^# (?!a comment)", readme), ["# "])
        self.assertEqual(readme.count("## Files"), 1)
        self.assertNotIn("Download these two files", readme)
        notes = readme.split("## Notes from the build", 1)[1]
        self.assertIn("\n### Hand-over: chat fixes\n", notes)
        self.assertIn("\n#### Defaults\n", notes)
        self.assertIn("\n# a comment, not a heading\n", notes)  # code is left alone
        self.assertNotIn("- chat.zip", notes)
        self.assertIn("Built with engine tier 3", notes)
        fill = readme.split("## Fill in unverified output", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Slides with output the build could not produce: 3, 4.", fill)
        self.assertIn("zip this folder again and bring the zip back to a chat with the "
                      "marp-um skill", fill)
        self.assertIn("python3 <skill folder>/scripts/build_deck.py chat.md", fill)

    def test_no_gemini_zip_for_marp_um(self):
        self.assertIn("marp-um", build_zips.GEMINI_SKIP)
        self.assertFalse((ROOT / "zip" / "gemini" / "marp-um.zip").exists())
        self.assertFalse((ROOT / "zip" / "gemini-tests").exists())
        self.assertTrue((ROOT / "zip" / "gemini" / "canvas-quizbank.zip").exists())
        pages = [ROOT / "README.md", ROOT / "zip" / "README.md",
                 *sorted(p for p in (ROOT / "docs").rglob("*.md")
                         if "canvas-quizbank" not in p.parts
                         and p.name != "marp-um-design.md"),  # unpublished design record
                 *sorted((SKILL / "references").glob("*.md"))]
        for page in pages:
            text = page.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\]\([^)]*zip/gemini/marp-um\.zip\)", text), page)
            self.assertNotIn("Gemini Task", text, page)
        for page in ("index.md", "how-it-works.md", "test-prompts.md", "examples.md",
                     "usage.md", "troubleshooting.md"):
            self.assertNotIn("Gemini", (ROOT / "docs" / "marp-um" / page).read_text(encoding="utf-8"),
                             page)
        reasons = ("security scan", "generic upload error", "personal Google account", "2026-11-03")
        for page in (ROOT / "docs" / "marp-um" / "install.md", SKILL / "references" / "platforms.md"):
            text = " ".join(page.read_text(encoding="utf-8").split())
            for reason in reasons:
                self.assertIn(reason, text, page)

    def test_title_wraps_are_reported(self):
        s = {"overflow": [], "wraps": [], "titles": [[2, '"A slide title far too long" (2 lines)']],
             "math": [], "sizes": [], "slides": 2, "browser": "/x/Google Chrome"}
        deck = self.tmp / "titles.md"
        deck.write_text(TITLE_DECK, encoding="utf-8")
        with unittest.mock.patch.object(measure_slides, "find_browser", lambda: "/x/Google Chrome"), \
                unittest.mock.patch.object(measure_slides, "measure", lambda page, browser: s):
            r = build_deck.build(deck, self.tmp / "t", tier=3, notes=False, measure=None)
        self.assertEqual(r["overflow"]["titles"], [{"slide": 2, "title": r["overflow"]["titles"][0]["title"],
                                                    "text": '"A slide title far too long" (2 lines)'}])
        self.assertIn('title wraps, slide 2: "A slide title far too long" (2 lines)', r["warnings"])
        self.assertEqual(r["checks"]["title wraps (measured)"], "1 title(s) wrap")
        old = ('<script type="application/json" id="mu-measured">'
               '{"overflow": [], "wraps": [], "math": [], "sizes": [], "slides": 1}</script>')
        self.assertEqual(measure_slides.read_result(old)["titles"], [])
        page = self.tmp / "r.html"
        make_review.build_review(deck, UMICH, page)
        text = page.read_text(encoding="utf-8")
        self.assertIn('<div id="mu-check-title"></div>', text)
        self.assertIn("wrappedTitles", text)

    @unittest.skipUnless(CHROME, "needs Chrome or Chromium")
    def test_title_wraps_measured_in_a_browser(self):
        deck = self.tmp / "titles.md"
        deck.write_text(TITLE_DECK, encoding="utf-8")
        s = build_deck.build(deck, self.tmp / "t", tier=3, notes=False, measure=None)
        self.assertEqual(s["overflow"]["method"], "measured")
        self.assertEqual([t["slide"] for t in s["overflow"]["titles"]], [2])
        self.assertRegex(s["overflow"]["titles"][0]["text"], r'^"A slide title .*\(\d lines\)$')

    def test_notes_carry_no_process_remarks(self):
        guide = " ".join((SKILL / "references" / "authoring-guide.md").read_text(encoding="utf-8").split())
        self.assertIn("no process remarks in the notes or callouts", guide)
        self.assertIn('"this code has not been run here"', guide)


MEASURE_DECK = (
    "---\nmarp: true\ntheme: umich\n---\n\n"
    "## Fits\n\n- one short bullet with $x^2$\n\n---\n\n"
    "![bg right:50% fit A one-pixel picture](images/p.png)\n\n## Narrow\n\n"
    "- This bullet has far too many words to stay on one line in the narrow text column beside "
    "the picture\n- short\n\n---\n\n"
    "## Too tall\n\n" + "\n".join(f"- bullet {i}" for i in range(16)) + "\n\n---\n\n"
    "![bg right:60% fit A one-pixel picture](images/p.png)\n\n"
    "## A slide title far too long to fit on one line beside a wide figure\n\n- short\n"
)

HANDOVER_DECK = r"""---
marp: true
title: "Hand-over facts"
---

<!-- _class: lead -->
# Hand-over facts

---

## Retyped

<!-- retyped: page 4 -->
$$f(x \mid \theta) = \theta e^{-\theta x}$$

---

## A slip kept

$$L(\theta) = \sum_i f(\theta \mid x_i)$$

<!-- retyped: page 7 -->
<!-- note: Source page 7 reads $f(\theta \mid x_i)$; this looks like a slip for $f(x_i \mid \theta)$; kept as in the source. -->

---

## Output

```r
> mean(1:10)
```

<!-- unverified: no R here -->
```text
[output: run snippets/slide-04.R]
```
"""


class ChatFixes2Test(unittest.TestCase):
    """Fixes from the second round of chat runs (2026-11-03): measuring a tiers
    1-2 build on the slides page, the hand-over written by the scripts, math
    delimiters other than $ and $$, and faithful box labels."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-chat2-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "p.png").write_bytes(PNG)

    def deck(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    # -- 1. fast measurement ----------------------------------------------

    def test_light_copy_and_page_kinds(self):
        page = ("<!DOCTYPE html><html><head><style>x{}</style></head><body>"
                '<svg data-marpit-svg="" viewBox="0 0 1280 720"></svg>'
                "<script>/* marp-core browser */ customElements</script>"
                "<script>/* bespoke.js */ navigation</script></body></html>")
        self.assertEqual(measure_slides.page_kind(page), "slides")
        copy = measure_slides.light_copy(page)
        self.assertNotIn("bespoke", copy.split("MarpUMMeasure")[0])  # only measure.js may say it
        self.assertNotIn("navigation", copy)
        self.assertIn("customElements", copy)
        self.assertIn("window.MarpUMMeasure.standalone()", copy)
        self.assertLess(copy.index("standalone()"), copy.index("</body>"))
        self.assertLess(len(copy), len(page) + 20000)  # no engine bundle
        self.assertEqual(measure_slides.page_kind('<script id="mu-review-data">'), "review")
        with self.assertRaisesRegex(measure_slides.MeasureError, "tier-3 slides page"):
            measure_slides.page_kind('<script type="text/plain" id="mu-markdown">')
        with self.assertRaisesRegex(measure_slides.MeasureError, "not a marp-um"):
            measure_slides.page_kind("<html></html>")
        self.assertEqual(measure_slides.TIMEOUT_S, 120)
        self.assertLessEqual(measure_slides.SLIDES_TIMEOUT_S, 60)

    def test_review_page_and_light_copy_share_measure_js(self):
        viewer = SKILL / "scripts" / "viewer"
        shared = (viewer / "measure.js").read_text(encoding="utf-8")
        review = (viewer / "review.js").read_text(encoding="utf-8")
        for name in ("function measure(", "function textLines(", "function wrappedItems(",
                     "function wrappedTitles(", "WRAP_LINES = 1.6", "id = 'mu-measured'"):
            self.assertIn(name, shared)
            self.assertNotIn(name, review)
        self.assertIn("window.MarpUMMeasure", review)
        out = self.tmp / "r.html"
        make_review.build_review(self.deck("m.md", MEASURE_DECK), UMICH, out)
        page = out.read_text(encoding="utf-8")
        self.assertLess(page.index("window.MarpUMMeasure = "), page.index("const M = window.MarpUMMeasure"))
        with tempfile.TemporaryDirectory() as tmp:  # a host that renamed .js to .js.txt
            (Path(tmp) / "measure.js.txt").write_text("x", encoding="utf-8")
            self.assertEqual(engine.skill_file(Path(tmp), "measure.js").name, "measure.js.txt")

    @unittest.skipUnless(CHROME and HAVE_NODE, "needs Chrome or Chromium, and node >= 18")
    def test_slides_page_agrees_with_review_page(self):
        import time
        deck = self.deck("m.md", MEASURE_DECK)
        s = build_deck.build(deck, self.tmp / "out", tier=2, notes=False, measure=False)
        self.assertTrue(s["ok"], s["fatal"])
        slides, review = self.tmp / "out" / "m.html", self.tmp / "out" / "m_review.html"
        t0 = time.perf_counter()
        fast = measure_slides.measure(slides, CHROME)
        t1 = time.perf_counter()
        slow = measure_slides.measure(review, CHROME)
        t2 = time.perf_counter()
        print(f"\n  measuring m.md (4 slides): slides page {t1 - t0:.2f} s, review page "
              f"{t2 - t1:.2f} s", file=sys.stderr)
        self.assertEqual((fast["page"], slow["page"]), ("slides", "review"))
        self.assertEqual([x[0] for x in fast["overflow"]], [3])
        self.assertEqual([x[0] for x in fast["wraps"]], [2])
        self.assertEqual([x[0] for x in fast["titles"]], [4])
        for key in ("overflow", "wraps", "titles", "math", "slides"):
            self.assertEqual(fast[key], slow[key], key)
        for a, b in zip(fast["sizes"], slow["sizes"]):
            self.assertEqual(a["slide"], b["slide"])
            for k in ("content", "used", "room"):
                self.assertLessEqual(abs(a[k] - b[k]), 2, (a, b))

    @unittest.skipUnless(CHROME and HAVE_NODE, "needs Chrome or Chromium, and node >= 18")
    def test_build_measures_the_slides_page_in_tiers_1_2(self):
        deck = self.deck("m.md", MEASURE_DECK)
        for tier, page in ((2, "slides"), (3, "review")):
            s = build_deck.build(deck, self.tmp / f"t{tier}", tier=tier, notes=False, measure=None)
            self.assertTrue(s["ok"], s["fatal"])
            o = s["overflow"]
            self.assertEqual((o["method"], o["page"]), ("measured", page))
            self.assertEqual(([x["slide"] for x in o["slides"]], [x["slide"] for x in o["wraps"]],
                              [x["slide"] for x in o["titles"]]), ([3], [2], [4]))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                build_deck.print_summary(s)
            self.assertIn(f"(headless, the {page} page)", out.getvalue())
        s = build_deck.build(deck, self.tmp / "pilot", tier=2, pilot=True, measure=None)
        self.assertEqual(s["overflow"]["page"], "slides")
        shown = set(make_review.pilot_slides(MEASURE_DECK))
        self.assertTrue(all(x["slide"] in shown for x in s["overflow"]["slides"] + s["overflow"]["wraps"]))

    # -- 2. the hand-over from the build ------------------------------------

    def handover_deck(self) -> Path:
        (self.tmp / "snippets").mkdir(exist_ok=True)
        (self.tmp / "snippets" / "slide-04.R").write_text("mean(1:10)\n", encoding="utf-8")
        return self.deck("facts.md", HANDOVER_DECK)

    def test_build_writes_the_agent_handover(self):
        deck = self.handover_deck()
        run = subprocess.run([sys.executable, str(SKILL / "scripts" / "build_deck.py"), str(deck),
                              "--engine", "3", "--no-measure", "--handover"],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        text = (self.tmp / "handover.txt").read_text(encoding="utf-8")
        self.assertIn(text, run.stdout)
        lines = text.splitlines()
        self.assertEqual(lines[0], "Built facts.md: 4 slides, theme umich, 16:9.")
        self.assertEqual(lines[1], f"- {deck.resolve()}: the source; edit it, then rebuild")
        for name in ("facts.html", "facts_notes.html", "facts_notes_instructor.html",
                     "facts_review.html"):
            self.assertIn(f"- {(self.tmp / name).resolve()}: ", text)
        self.assertIn("Engine tier 3 (the slides draw themselves when opened); "
                      "tier 3 chosen with --engine 3.", lines)
        self.assertIn("Tier 3: Canvas", text)
        self.assertIn("Overflow and wraps: estimate only (not measured: built with --no-measure); "
                      "the review page measures them when opened.", lines)
        self.assertIn("Unverified output: slide 4 (snippets/slide-04.R): run fill_outputs.py, then "
                      "rebuild.", lines)
        self.assertIn("Retyped equations (check them against the source): slide 2 (page 4), "
                      "slide 3 (page 7).", lines)
        i = lines.index("Apparent source errors kept as written:")
        self.assertTrue(lines[i + 1].startswith("- slide 3: Source page 7 reads $f(\\theta \\mid x_i)$"))
        self.assertTrue(lines[-1].startswith(f"To review: open {(self.tmp / 'facts_review.html').resolve()}"))
        self.assertTrue((self.tmp / ".facts.marp-um.json").is_file())
        # without --handover nothing is written; a failed build writes none
        (self.tmp / "handover.txt").unlink()
        build_deck.build(deck, self.tmp, tier=3, notes=False, measure=False)
        self.assertFalse((self.tmp / "handover.txt").exists())

    def test_package_writes_the_chat_handover(self):
        deck = self.handover_deck()
        s = build_deck.build(deck, self.tmp, tier=3, measure=False)
        self.assertTrue(s["ok"], s["fatal"])
        out = self.tmp / "dl"
        run = subprocess.run([sys.executable, str(SKILL / "scripts" / "package_deck.py"), str(deck),
                              "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["facts.html", "facts.zip"])
        text = (self.tmp / "handover.txt").read_text(encoding="utf-8")
        self.assertIn(text, run.stdout)
        lines = text.splitlines()
        self.assertEqual(lines[0], "Download these two files:")
        self.assertRegex(lines[1], r"^1\. facts\.html \(\d+\.\d MB\): the slides")
        self.assertRegex(lines[2], r"^2\. facts\.zip \(\d+\.\d MB\): the slides, student notes")
        self.assertIn("Built with engine tier 3 (the slides draw themselves when opened), 4 slides, "
                      "theme umich, 16:9.", lines)
        self.assertIn("Engine: tier 3 chosen with --engine 3.", lines)
        self.assertIn("Overflow and wraps: estimate only (not measured: built with --no-measure); "
                      "the review page measures them when opened.", lines)
        self.assertIn("Unverified output: slide 4 (snippets/slide-04.R): run fill_outputs.py, then "
                      "rebuild.", lines)
        self.assertIn("slide 3 (page 7)", text)
        self.assertIn("- slide 3: Source page 7 reads", text)
        self.assertTrue(lines[-1].startswith("To review: open facts_review.html from the zip"))
        with zipfile.ZipFile(out / "facts.zip") as zf:
            readme = zf.read("facts/README.md").decode()
            self.assertNotIn("facts/handover.txt", zf.namelist())
        notes = readme.split("## Notes from the build", 1)[1]
        self.assertIn("- Unverified output: slide 4", notes)
        self.assertIn("  - slide 3: Source page 7 reads", notes)
        # a build record from another build is not used
        record = self.tmp / ".facts.marp-um.json"
        data = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({**data, "stamp": "marp-um-build 2000-01-01T00:00:00Z"}),
                          encoding="utf-8")
        r = package_deck.package(deck, out)
        self.assertIn("Overflow and wraps: not known", r["handover_text"])
        self.assertIn("engine tier 3 (", r["handover_text"])  # from the slides' stamp
        # ChatGPT's folder: the downloads become sandbox links
        with unittest.mock.patch.object(package_deck, "CHATGPT_FOLDER", out.resolve().as_posix()):
            r = package_deck.package(deck, out)
        self.assertIn(f"1. [facts.html](sandbox:{(out / 'facts.html').resolve().as_posix()})",
                      r["handover_text"])

    def test_skill_md_pastes_the_handover(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        flat = " ".join(text.split())
        self.assertIn("paste `handover.txt` as your reply, then add the defaults you chose and "
                      "anything the scripts cannot know", flat)
        self.assertIn("--handover", text)
        self.assertLess(len(text.splitlines()), 260)

    # -- 3. math delimiters ---------------------------------------------------

    def test_notes_keep_other_math_delimiters(self):
        md = ("---\nmarp: true\n---\n\n## A\n\n- Mean $\\bar X_n$ here\n\n"
              "<!-- note: Source page 3 reads \\(f(x \\mid \\theta)\\) and "
              "\\[\\sum_{i=1}^n x_i\\]; kept as in the source. -->\n")
        deck = self.deck("d.md", md)
        out = self.tmp / "d_i.html"
        with contextlib.redirect_stderr(io.StringIO()):
            stats = make_notes.build_notes(deck, UMICH, out, "instructor")
        page = out.read_text(encoding="utf-8")
        self.assertIn("\\(f(x \\mid \\theta)\\) and \\[\\sum_{i=1}^n x_i\\]", page)
        self.assertEqual(stats["math"], 3)
        self.assertIn("['\\\\(', '\\\\)']", make_notes.MATHJAX_CONFIG)
        self.assertIn("['\\\\[', '\\\\]']", make_notes.MATHJAX_CONFIG)
        self.assertEqual(make_notes.check_math(deck, page, "instructor")[1], [])
        spans = lambda t: [t[a:b] for a, b in make_notes.find_math(t)]  # noqa: E731
        self.assertEqual(spans(r"a \(x\) b \[y\] $z$"), [r"\(x\)", r"\[y\]", "$z$"])
        self.assertEqual(spans(r"\(x"), [])
        self.assertEqual(spans(r"$a \$ b$"), [r"$a \$ b$"])

    def test_check_deck_warns_about_other_delimiters(self):
        md = ("---\nmarp: true\n---\n\n## A\n\nText \\(x^2\\) here\n\n---\n\n"
              "## B\n\n$$\na \\\\[4pt] b\n$$\n\nCode `\\(x\\)` and\n\n```text\n\\[y\\]\n```\n\n---\n\n"
              "## C\n\n<!-- note: reads \\[\\sum x\\] -->\n")
        r = check_deck.check_deck(md, self.tmp)
        found = [w for w in r["warnings"] if "Marp slides render only $ and $$" in w]
        self.assertEqual([w.split(":")[0] for w in found], ["slide 1", "slide 3"])
        self.assertIn("math written with \\( \\)", found[0])
        self.assertIn("math written with \\[ \\]", found[1])
        for page in ("syntax.md", "authoring-guide.md"):
            text = " ".join((SKILL / "references" / page).read_text(encoding="utf-8").split())
            self.assertIn("$ and $$ only, in slides and in notes", text, page)

    # -- 4. faithful box labels --------------------------------------------

    def test_faithful_box_labels_and_symbols(self):
        conv = " ".join((SKILL / "references" / "conversion.md").read_text(encoding="utf-8").split())
        self.assertIn("> **Proof**", conv)
        self.assertIn("no added period", conv)
        self.assertIn("<label> (cont.)", conv)
        self.assertIn("\\boldsymbol", conv)
        self.assertIn("No silent symbol changes", conv)


import check_tables  # noqa: E402

COLS_DECK = r"""---
marp: true
theme: umich
paginate: true
footer: "A footer"
---

<!-- _class: cols -->

## Counts and frequencies

- $n_{AA} = 30$
- $n_{Aa} = 50$
- $n_{aa} = 20$

+ $\hat p_{AA} = 0.30$
+ $\hat p_{Aa} = 0.50$
+ $\hat p_{aa} = 0.20$

---

<!-- _class: cols-wide-left -->

## Labels

**Observed**

- 30, 50, 20

**Expected**

- 32.5, 45, 22.5

---

<!-- _class: cols-span -->

## Testing

- Consider a sample of $2N$ alleles

+ $n_A$ alleles of type A
+ $n_B$ alleles of type B

- Frequency $p_A = n_A / (2N)$
- Frequency $p_B = n_B / (2N)$
"""

# Reports where each block of the first two-column slides sit, in the format
# measure_slides.read_result reads.
COLS_PROBE = """<script>window.addEventListener('load', function () {
  var out = [];
  document.querySelectorAll('section[class*="cols"]').forEach(function (s) {
    var blocks = [];
    Array.prototype.forEach.call(s.children, function (e) {
      var r = e.getBoundingClientRect();
      blocks.push([e.tagName.toLowerCase(), r.left, r.top, r.right, r.bottom]);
    });
    var r = s.getBoundingClientRect();
    out.push({cls: s.className, left: r.left, right: r.right, blocks: blocks});
  });
  var el = document.createElement('script');
  el.type = 'application/json';
  el.id = 'mu-measured';
  el.textContent = JSON.stringify({slides: out});
  document.body.appendChild(el);
});</script>"""


class FixesFrom666Test(unittest.TestCase):
    """Fixes from the 666 conversion runs (2026-11-03): two columns without HTML,
    the pilot page's own name, empty table headers, faithful instructor notes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="marp-um-666-"))
        self.addCleanup(shutil.rmtree, self.tmp)

    def deck(self, text: str, name: str = "c.md") -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    # -- 1. two columns ------------------------------------------------------

    def test_themes_carry_the_cols_classes(self):
        palettes = json.loads(make_theme.PALETTES.read_text(encoding="utf-8"))
        for name in ("umich", "classic", "chalk"):
            css = (SKILL / "themes" / f"{name}.css").read_text(encoding="utf-8")
            self.assertEqual(css, make_theme.render(name, palettes[name]), name)  # regenerated
            for cls in make_theme.COLS_CLASSES:
                self.assertIn(f"section.{cls} > :nth-child(2 of {make_theme.COLS_BLOCK})", css)
            self.assertIn(f"section.cols-span > :nth-child(2 of {make_theme.COLS_SPAN_BLOCK})", css)
            self.assertIn("display: grid;", css)
            self.assertIn("section.cols-wide-left { grid-template-columns: minmax(0, 3fr) "
                          "minmax(0, 2fr); }", css)
            self.assertNotIn("{{", css)
        split = make_theme.cols_split()
        # the k-th block goes right when it is among the last k - 1 (more before than after)
        self.assertIn(":nth-child(3 of :not(header):not(footer):not(h1):not(h2))"
                      ":nth-last-child(-n+2 of :not(header):not(footer):not(h1):not(h2))", split)
        self.assertEqual(split.count("section.cols >"), make_theme.COLS_MAX_BLOCKS - 1)

    def test_cols_documented(self):
        syntax = " ".join((SKILL / "references" / "syntax.md").read_text(encoding="utf-8").split())
        conv = " ".join((SKILL / "references" / "conversion.md").read_text(encoding="utf-8").split())
        skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        writing = " ".join((ROOT / "docs" / "marp-um" / "writing.md").read_text(encoding="utf-8").split())
        for text in (syntax, conv, skill, writing):
            self.assertIn("<!-- _class: cols -->", text)
        self.assertIn("cols-wide-left", syntax)
        self.assertIn("<!-- _class: cols-span -->", syntax)
        self.assertIn("cols-span", writing)
        self.assertIn("different bullets (`-` then `+`)", syntax)
        self.assertIn("never make it a table with empty header cells", conv)
        self.assertIn("Never invent an empty header cell", conv)

    def test_notes_show_both_lists_in_order(self):
        md = COLS_DECK
        page, _ = make_notes.build_page(md, self.tmp, UMICH.read_text(encoding="utf-8"), "student",
                                        False, "c")
        first = page[page.index('id="slide-1"'):page.index('id="slide-2"')]
        self.assertEqual(first.count("<ul>"), 2)
        self.assertNotIn("<li>\n<p>", first)  # two tight lists, not one loose list
        self.assertLess(first.index("n_{AA}"), first.index("\\hat p_{AA}"))
        self.assertNotIn(make_notes.QUOTE_BREAK, page)
        self.assertEqual(make_notes.commonmark_blocks("- a\n- b\n\n- c"), "- a\n- b\n\n- c")
        self.assertEqual(make_notes.commonmark_blocks("1. a\n\n1) b").count(make_notes.QUOTE_BREAK), 1)

    @unittest.skipUnless(CHROME and HAVE_NODE, "needs Chrome or Chromium, and node >= 18")
    def test_cols_slide_puts_the_second_list_on_the_right(self):
        s = build_deck.build(self.deck(COLS_DECK), self.tmp / "out", tier=2, notes=False,
                             review=False, measure=None)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual(s["overflow"]["method"], "measured")
        self.assertEqual(s["overflow"]["slides"], [])
        page = (self.tmp / "out" / "c.html").read_text(encoding="utf-8")
        probe = measure_slides.light_copy(page).replace("window.MarpUMMeasure.standalone()", "")
        probe = probe.replace("</body>", COLS_PROBE + "</body>")
        (self.tmp / "probe.html").write_text(probe, encoding="utf-8")
        found = measure_slides.read_result(measure_slides.run_browser(CHROME, self.tmp / "probe.html", 60))
        one, two = found["slides"][:2]
        blocks = {}
        for tag, left, top, right, bottom in one["blocks"]:
            blocks.setdefault(tag, []).append((left, top, right, bottom))
        (h2,), (left, right) = blocks["h2"], blocks["ul"]
        self.assertLessEqual(left[2], right[0])           # the second list sits right of the first
        self.assertLess(abs(left[1] - right[1]), 2)        # at the same height
        self.assertGreater(left[1], h2[3] - 1)             # both under the title
        self.assertGreater(h2[2] - h2[0], 0.9 * (right[2] - left[0]))  # the title spans both
        self.assertGreater(right[0] - one["left"], 0.45 * (one["right"] - one["left"]))
        footer = blocks["footer"][0]
        self.assertLess(footer[0] - one["left"], 70)       # the footer stays at the left edge
        # cols-wide-left: label + list per side, left column wider, labels on one line
        b2 = [b for b in two["blocks"] if b[0] in ("p", "ul")]
        (_, l1, t1, r1, _), (_, l2, t2, r2, _) = b2[0], b2[2]
        self.assertLess(abs(t1 - t2), 2)
        self.assertGreater(l2, r1)
        self.assertGreater(l2 - l1, 1.3 * (two["right"] - l2 - 62))
        # cols-span: the intro list spans both columns, the next two lists sit side by side
        three = found["slides"][2]
        intro, first, second = [b[1:] for b in three["blocks"] if b[0] == "ul"]
        self.assertGreater(first[1], intro[3] - 1)         # both lists under the intro
        self.assertLess(abs(first[1] - second[1]), 2)      # side by side
        self.assertGreater(second[0], first[2])
        self.assertGreater(second[0] - three["left"], 0.45 * (three["right"] - three["left"]))

    # -- 2. the pilot page's name ---------------------------------------------

    def test_pilot_page_is_named_apart(self):
        deck = self.deck(COLS_DECK, "p.md")
        with contextlib.redirect_stderr(io.StringIO()):
            s = build_deck.build(deck, self.tmp / "dl", tier=3, pilot=True)
        self.assertTrue(s["ok"], s["fatal"])
        self.assertEqual([Path(f).name for f in s["files"]], ["p_pilot.html"])
        page = (self.tmp / "dl" / "p_pilot.html").read_text(encoding="utf-8")
        self.assertIn("<h1>Pilot review:", page)
        text = build_deck.handover_agent(s, self.tmp / "dl")
        self.assertIn("p_pilot.html: the pilot page", text)
        self.assertNotIn("dl/p_review.html", text)
        # the full build's review page keeps its name and heading; packaging drops the pilot
        with contextlib.redirect_stderr(io.StringIO()):
            s = build_deck.build(deck, self.tmp, tier=3)
        self.assertIn("<h1>Review:", (self.tmp / "p_review.html").read_text(encoding="utf-8"))
        r = package_deck.package(deck, self.tmp / "dl")
        self.assertFalse((self.tmp / "dl" / "p_pilot.html").exists())
        self.assertTrue(any("removed the stale p_pilot.html" in w for w in r["warnings"]))
        (self.tmp / "p_pilot.html").write_text("old pilot", encoding="utf-8")
        package_deck.package(deck, self.tmp)  # the build folder: the pilot goes too
        self.assertFalse((self.tmp / "p_pilot.html").exists())
        self.assertTrue((self.tmp / "p_review.html").exists())

    def test_pilot_name_documented(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("**only** `<deck>_pilot.html`", skill)
        self.assertIn("pilot stop the only download is `<deck>_pilot.html`", skill)
        self.assertLess(len(skill.splitlines()), 260)
        platforms = (SKILL / "references" / "platforms.md").read_text(encoding="utf-8")
        self.assertIn("`<deck>_pilot.html`", platforms)
        self.assertIn("_pilot.html", make_review.__doc__)

    # -- 3. empty table headers ----------------------------------------------

    def test_empty_header_cells_are_named_by_slide(self):
        page = ('<section id="1"><table><tr><th>a</th><th>b</th></tr></table></section>'
                '<section id="2"><table><caption>x</caption><thead><tr><th scope="col"></th>'
                '<th scope="col">freq</th></tr></thead><tr><td>AA</td><td>1</td></tr></table>'
                '</section><section id="slide-3"><table><tr><th>&nbsp;</th><th>b</th></tr>'
                '</table><table><tr><th><img src="x.png" alt="x"></th><th>b</th></tr></table>'
                '</section><script>"<table><tr><th></th></tr></table>"</script>')
        self.assertEqual(check_tables.empty_headers(page), [2, 3])
        self.assertEqual(check_tables.empty_headers("<table><tr><td></td></tr></table>"), [])
        self.assertIn("slide 2: a table header cell is empty", check_tables.empty_header_warning(2))

    def test_build_warns_about_empty_headers(self):
        deck = self.deck("---\nmarp: true\n---\n\n## One\n\ntext\n\n---\n\n## Counts\n\n"
                         "|   | freq |\n|---|---|\n| AA | 0.3 |\n")
        tiers = (2, 3) if HAVE_NODE else (3,)
        for tier in tiers:
            with contextlib.redirect_stderr(io.StringIO()):
                s = build_deck.build(deck, self.tmp / f"t{tier}", tier=tier, review=False)
            self.assertTrue(s["ok"], s["fatal"])  # a warning, not fatal
            found = [w for w in s["warnings"] if w.startswith("empty table headers")]
            self.assertEqual(len(found), 1, (tier, s["warnings"]))
            self.assertIn("slide 2:", found[0])
            self.assertIn("<!-- _class: cols -->", found[0])
        with contextlib.redirect_stderr(io.StringIO()):
            s = build_deck.build(deck, self.tmp / "none", tier=3, notes=False, review=False)
        self.assertEqual(s["checks"]["empty table headers"], build_deck.NOT_RUN)

    # -- 5. faithful instructor notes ------------------------------------------

    def test_faithful_notes_default_to_flags_and_marks(self):
        conv = " ".join((SKILL / "references" / "conversion.md").read_text(encoding="utf-8").split())
        self.assertIn("**Instructor notes (faithful):** by default only two kinds", conv)
        self.assertIn("added only when the instructor asks; offer them among the outline's questions",
                      conv)
        self.assertIn("--native", conv)
        skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn("a faithful job C only slip flags and figure-mark definitions", skill)


if __name__ == "__main__":
    unittest.main()
