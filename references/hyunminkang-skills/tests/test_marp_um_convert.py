"""Tests for the marp-um conversion scripts (standard library only):
extract_pdf.py, crop_figure.py and extract_pptx.py.

Run from the repository root:  python3 -m unittest discover -s tests
Tests that need Poppler (pdftotext, pdftoppm) are skipped without it.
"""
from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "marp-um" / "scripts"
CQ_EXTRACT = ROOT / "skills" / "canvas-quizbank" / "scripts" / "extract_material.py"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True  # the suite imports the skill's scripts: no __pycache__ in the skill

import crop_figure  # noqa: E402
import extract_pdf  # noqa: E402
import extract_pptx  # noqa: E402

HAVE_PDFTOTEXT = shutil.which("pdftotext") is not None
HAVE_PDFTOPPM = shutil.which("pdftoppm") is not None


def run(script: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


# ------------------------------------------------------------ tiny PDF writer

def make_pdf(pages: list[list[str]], label_nums: str | None = None, objstm: bool = False,
             images: dict[int, int] | None = None, label_kids: bool = False) -> bytes:
    """A small valid PDF: one page per entry of `pages` (lines of Helvetica
    text), an optional /PageLabels /Nums array body (PDF syntax), and
    1x1 image XObjects drawn on pages ({page index: image number}).
    objstm=True puts the catalog and the label tree in a compressed object
    stream with a cross-reference stream, as xdvipdfmx and pdfTeX do."""
    images = images or {}
    objs: dict[int, bytes] = {}
    n_pages = len(pages)
    # 1 catalog, 2 pages, 3 font, 4 labels, 10+ images, 100+ page/content pairs
    kids = " ".join(f"{100 + 2 * i} 0 R" for i in range(n_pages))
    labels = ""
    if label_nums is not None:
        labels = " /PageLabels 4 0 R"
        objs[4] = (b"<< /Kids [5 0 R] >>" if label_kids else f"<< /Nums [{label_nums}] >>".encode())
        if label_kids:
            objs[5] = f"<< /Limits [0 99] /Nums [{label_nums}] >>".encode()
    objs[1] = f"<< /Type /Catalog /Pages 2 0 R{labels} >>".encode()
    objs[2] = f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode()
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    streams: dict[int, tuple[bytes, bytes]] = {}
    for k in sorted(set(images.values())):
        streams[10 + k] = (b"/Type /XObject /Subtype /Image /Width 1 /Height 1 "
                           b"/ColorSpace /DeviceGray /BitsPerComponent 8", bytes([40 * k % 256]))
    for i, lines in enumerate(pages):
        page, content = 100 + 2 * i, 101 + 2 * i
        xo = f" /XObject << /Im{images[i]} {10 + images[i]} 0 R >>" if i in images else ""
        objs[page] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 720 405] /Contents {content} 0 R "
                      f"/Resources << /Font << /F1 3 0 R >>{xo} >> >>").encode()
        ops = ["BT /F1 20 Tf 24 TL 40 360 Td"]
        for ln in lines:
            esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"({esc}) Tj T*")
        ops.append("ET")
        if i in images:
            ops.append(f"q 200 0 0 100 400 40 cm /Im{images[i]} Do Q")
        body = zlib.compress("\n".join(ops).encode("latin-1"))
        streams[content] = (b"/Filter /FlateDecode", body)

    in_stm = [1, 4, 5] if objstm else []
    in_stm = [n for n in in_stm if n in objs]
    out = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    for num in sorted(set(objs) | set(streams)):
        if num in in_stm:
            continue
        offsets[num] = len(out)
        if num in streams:
            d, body = streams[num]
            out += f"{num} 0 obj\n<< ".encode() + d + f" /Length {len(body)} >>\nstream\n".encode()
            out += body + b"\nendstream\nendobj\n"
        else:
            out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    size = max(set(objs) | set(streams)) + 3
    if objstm:
        stm_num = size - 2
        header, payload = [], b""
        for n in in_stm:
            header.append(f"{n} {len(payload)}")
            payload += objs[n] + b"\n"
        head = (" ".join(header) + "\n").encode()
        body = zlib.compress(head + payload)
        offsets[stm_num] = len(out)
        out += (f"{stm_num} 0 obj\n<< /Type /ObjStm /N {len(in_stm)} /First {len(head)} "
                f"/Filter /FlateDecode /Length {len(body)} >>\nstream\n").encode()
        out += body + b"\nendstream\nendobj\n"
        xref_num = size - 1
        offsets[xref_num] = len(out)
        rows = bytearray()
        for n in range(size):
            if n in in_stm:
                rows += bytes([2]) + stm_num.to_bytes(4, "big") + in_stm.index(n).to_bytes(2, "big")
            elif n in offsets:
                rows += bytes([1]) + offsets[n].to_bytes(4, "big") + (0).to_bytes(2, "big")
            else:
                rows += bytes([0]) + (0).to_bytes(4, "big") + (65535 if n == 0 else 0).to_bytes(2, "big")
        out += (f"{xref_num} 0 obj\n<< /Type /XRef /Size {size} /W [1 4 2] /Root 1 0 R "
                f"/Length {len(rows)} >>\nstream\n").encode()
        out += bytes(rows) + b"\nendstream\nendobj\n"
        out += f"startxref\n{offsets[xref_num]}\n%%EOF\n".encode()
        return bytes(out)
    xref = len(out)
    out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
    for n in range(1, size):
        out += (f"{offsets[n]:010d} 00000 n \n" if n in offsets else "0000000000 00000 f \n").encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


BEAMER_NUMS = "0 << /P (1) >> 1 << /P (2) >> 4 << /P (3) >>"
REVEAL_PAGES = [["Title page", "Ann Author"],
                ["Questions", "1. first"],
                ["Questions", "1. first", "2. second"],
                ["Questions", "1. first", "2. second", "3. third"],
                ["Summary", "done"]]


class SharedCodeTest(unittest.TestCase):
    """The PDF/PPTX helpers copied from canvas-quizbank must stay identical."""

    SHARED = {"extract_pdf.py": ["_pdf_pictures"],
              "extract_pptx.py": ["NS", "R_ID", "R_EMBED", "local", "_rels", "_para_text"]}

    @staticmethod
    def segments(path: Path) -> dict[str, str]:
        text = path.read_text(encoding="utf-8")
        out = {}
        for node in ast.parse(text).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                out[node.name] = ast.get_source_segment(text, node)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        out[t.id] = ast.get_source_segment(text, node)
        return out

    def test_copied_functions_match_canvas_quizbank(self):
        theirs = self.segments(CQ_EXTRACT)
        for script, names in self.SHARED.items():
            ours = self.segments(SCRIPTS / script)
            for name in names:
                with self.subTest(script=script, name=name):
                    self.assertIn(name, theirs, f"{name} is gone from extract_material.py")
                    self.assertIn(name, ours)
                    self.assertEqual(ours[name], theirs[name],
                                     f"{script}:{name} differs from canvas-quizbank; copy it again")


class MiniPDFTest(unittest.TestCase):
    def labels(self, data: bytes, n: int):
        return extract_pdf.MiniPDF(data).page_labels(n)

    def test_beamer_labels_plain_xref(self):
        data = make_pdf(REVEAL_PAGES, BEAMER_NUMS)
        self.assertEqual(self.labels(data, 5), ["1", "2", "2", "2", "3"])

    def test_labels_in_object_stream(self):
        data = make_pdf(REVEAL_PAGES, BEAMER_NUMS, objstm=True)
        self.assertNotIn(b"/PageLabels", data)          # only inside the compressed stream
        self.assertEqual(self.labels(data, 5), ["1", "2", "2", "2", "3"])

    def test_labels_in_kids_and_styles(self):
        nums = "0 << /S /r >> 2 << /S /D /St 1 >> 4 << /P <FEFF0041002D> /S /A >>"
        data = make_pdf([["x"]] * 6, nums, label_kids=True)
        self.assertEqual(self.labels(data, 6), ["i", "ii", "1", "2", "A-A", "A-B"])

    def test_no_labels(self):
        self.assertIsNone(self.labels(make_pdf(REVEAL_PAGES), 5))

    def test_page_tree_and_xobjects(self):
        pdf = extract_pdf.MiniPDF(make_pdf([["a"], ["a"], ["a"]], images={1: 1, 2: 2}))
        pages = pdf.pages()
        self.assertEqual(len(pages), 3)
        self.assertEqual([pdf.page_xobjects(p) for _, p in pages], [[], ["11"], ["12"]])
        self.assertEqual([pdf.page_image_count(p) for _, p in pages], [0, 1, 1])

    def test_labels_from_nums(self):
        nums = [(0, {"S": "R"}), (3, {"P": "App-", "S": "D", "St": 7})]
        self.assertEqual(extract_pdf.labels_from_nums(nums, 5), ["I", "II", "III", "App-7", "App-8"])


class GroupingTest(unittest.TestCase):
    def texts(self, pages):
        return ["\n".join(p) for p in pages]

    def test_page_labels_signal(self):
        g = extract_pdf.group_pages(self.texts(REVEAL_PAGES), ["1", "2", "2", "2", "3"])
        self.assertEqual(g["signal"], "page labels")
        self.assertEqual(g["groups"], [[1], [2, 3, 4], [5]])
        self.assertEqual(g["frame_ids"], ["1", "2", "3"])

    def test_xdvipdfmx_labels_rejected_for_footer_counter(self):
        # keys written as frame indices: labels 1..4, then every later page gets "4"
        pages = [["Title", "1 / 4"], ["Recap", "a", "2 / 4"], ["Recap", "a", "b", "2 / 4"],
                 ["Model", "x", "3 / 4"], ["Model", "x", "y", "3 / 4"], ["End", "4 / 4"]]
        labels = ["1", "2", "3", "4", "4", "4"]
        g = extract_pdf.group_pages(self.texts(pages), labels)
        self.assertEqual(g["signal"], "footer counter")
        self.assertEqual(g["groups"], [[1], [2, 3], [4, 5], [6]])
        self.assertTrue(any("frame indices" in n for n in g["notes"]))
        self.assertTrue(any("agrees" in n for n in g["notes"]))

    def test_xdvipdfmx_shape_without_text_is_rejected(self):
        labels = ["1", "2", "3", "4", "5", "5"]
        ok, why = extract_pdf.labels_plausible(labels, None, None)
        self.assertFalse(ok)
        self.assertIn("xdvipdfmx frame indices and there is no text to check it", why)
        self.assertIn("one slide per page", why)
        g = extract_pdf.group_pages(None, labels, npages=6)
        self.assertEqual(g["signal"], "none")
        self.assertEqual(g["groups"], [[i] for i in range(1, 7)])
        self.assertTrue(any("no text to check it" in n for n in g["notes"]))
        # other shapes are still trusted without text
        self.assertEqual(extract_pdf.labels_plausible(["1", "2", "2", "3", "4", "5"], None, None),
                         (True, ""))

    def test_last_frame_with_overlays_is_kept(self):
        pages = [["A"], ["B"], ["C"], ["D"], ["E", "1"], ["E", "1", "2"]]
        labels = ["1", "2", "3", "4", "5", "5"]
        g = extract_pdf.group_pages(self.texts(pages), labels)
        self.assertEqual(g["signal"], "page labels")
        self.assertEqual(g["groups"][-1], [5, 6])

    def test_text_continuation_fallback(self):
        g = extract_pdf.group_pages(self.texts(REVEAL_PAGES), None)
        self.assertEqual(g["signal"], "text continuation")
        self.assertEqual(g["groups"], [[1], [2, 3, 4], [5]])

    def test_continuation_tolerates_reordered_equation_pieces(self):
        prev = "Factorization f ( x | θ ) = g".split()
        cur = "Factorization f ( x | θ ) h ( x ) = g ∏".split()
        self.assertTrue(extract_pdf.continues(prev, cur))
        self.assertFalse(extract_pdf.continues(prev, "Other title f ( x | θ ) = g".split()))
        self.assertFalse(extract_pdf.continues([], ["a"]))

    def test_no_signal(self):
        g = extract_pdf.group_pages(self.texts([["One"], ["Two"], ["Three"]]), None)
        self.assertEqual(g["signal"], "none")
        self.assertEqual(g["groups"], [[1], [2], [3]])
        self.assertIn("one slide per page", g["notes"][-1])

    def test_no_text_no_labels(self):
        g = extract_pdf.group_pages(None, None, npages=3)
        self.assertEqual(g["signal"], "none")
        self.assertEqual(len(g["groups"]), 3)

    def test_footer_counter_rules(self):
        t = self.texts([["a", "1 / 3"], ["b", "2 / 3"], ["b", "2 / 3"], ["c", "3 / 3"]])
        self.assertEqual(extract_pdf.footer_counters(t), [1, 2, 2, 3])
        page_counter = self.texts([["a", "1 / 3"], ["b", "2 / 3"], ["c", "3 / 3"]])
        self.assertIsNone(extract_pdf.footer_counters(page_counter))
        backwards = self.texts([["a", "2 / 3"], ["b", "1 / 3"], ["c", "3 / 3"]])
        self.assertIsNone(extract_pdf.footer_counters(backwards))

    def test_chrome_lines_removed(self):
        pages = [["Head  Nav", f"body {i}", f"Author   {i} / 9"] for i in range(1, 7)]
        chrome = extract_pdf.chrome_lines(self.texts(pages))
        self.assertIn("Head Nav", chrome)
        self.assertIn("Author #/#", chrome)
        self.assertEqual(extract_pdf.content_words("Head  Nav\nbody 3\n. . .\nAuthor 3 / 9", chrome),
                         ["body", "3"])


class ClassifyTest(unittest.TestCase):
    W = [["t", "a"], ["t", "a", "b"], ["t", "a", "b", "c"], ["t", "x"]]

    def test_text_reveal(self):
        kind, steps = extract_pdf.classify([1, 2, 3], self.W)
        self.assertEqual((kind, steps), ("text reveal", ["text added", "text added"]))

    def test_picture_change_is_a_build(self):
        kind, steps = extract_pdf.classify([1, 2], self.W, xobjects=[["11"], ["12"], [], []])
        self.assertEqual((kind, steps), ("figure build", ["picture changed"]))

    def test_replaced_text_is_a_build(self):
        self.assertEqual(extract_pdf.classify([3, 4], self.W)[0], "figure build")

    def test_same_text_uses_page_images(self):
        w = [["t", "a"], ["t", "a"], ["t", "a", "b"]]
        self.assertEqual(extract_pdf.classify([1, 2, 3], w, hashes=["h", "h", "k"]),
                         ("text reveal", ["same page", "text added"]))
        self.assertEqual(extract_pdf.classify([1, 2], w, hashes=["h", "k", "z"]),
                         ("figure build", ["drawing changed"]))
        self.assertEqual(extract_pdf.classify([1, 2], w)[0], "figure build")

    def test_single(self):
        self.assertEqual(extract_pdf.classify([2], self.W), ("single", []))

    def test_likely_equation(self):
        self.assertTrue(extract_pdf.likely_equation("Suppose X1 , · · · , Xn ∼ Bernoulli(p), 0 < p < 1."))
        self.assertTrue(extract_pdf.likely_equation("   ∑"))
        self.assertFalse(extract_pdf.likely_equation("What is a sufficient statistic for θ?"))
        self.assertFalse(extract_pdf.likely_equation("Plain words only here"))
        self.assertTrue(extract_pdf.likely_equation("• pA = pAA + ½ pAB"))
        self.assertFalse(extract_pdf.likely_equation('for(int i=0; i < n; ++i) { x = a + b; }'))
        self.assertFalse(extract_pdf.likely_equation("C++ Basics & Implementing Fisher's Exact Test"))


class ExtractPdfCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    @unittest.skipUnless(HAVE_PDFTOTEXT, "pdftotext not installed")
    def test_labels_end_to_end(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES, BEAMER_NUMS, objstm=True))
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "work")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads((self.tmp / "work" / "frames.json").read_text(encoding="utf-8"))
        self.assertEqual(data["signal"], "page labels")
        self.assertEqual([f["pages"] for f in data["frames"]], [[1], [2, 3, 4], [5]])
        self.assertEqual(data["frames"][1]["kind"], "text reveal")
        self.assertEqual(data["frames"][1]["slides_from_pages"], [4])
        self.assertEqual(data["summary"]["suggested_slides"], 3)
        outline = (self.tmp / "work" / "outline.md").read_text(encoding="utf-8")
        self.assertIn("5 pages -> 3 frames", outline)
        self.assertIn("## Page 4 (frame 2, step 3 of 3, text reveal pages 2-4)", outline)
        self.assertIn("(reveal step: its text is part of page 4)", outline)
        self.assertIn("3. third", outline)

    @unittest.skipUnless(HAVE_PDFTOTEXT, "pdftotext not installed")
    def test_figure_build_from_images(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf([["Plot"], ["Plot"], ["End"]], "0 << /P (1) >> 2 << /P (2) >>",
                                 images={0: 1, 1: 2}))
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "work")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads((self.tmp / "work" / "frames.json").read_text(encoding="utf-8"))
        self.assertEqual(data["frames"][0]["kind"], "figure build")
        self.assertEqual(data["frames"][0]["slides_from_pages"], [1, 2])

    @unittest.skipUnless(HAVE_PDFTOPPM, "pdftoppm not installed")
    def test_pages_png_is_the_default(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "work", "--dpi", "36")
        self.assertEqual(r.returncode, 0, r.stderr)
        made = sorted(p.name for p in (self.tmp / "work" / "pages").glob("*.png"))
        self.assertEqual(made, [f"page-{i:03d}.png" for i in range(1, 6)])
        self.assertEqual(crop_figure.png_size(self.tmp / "work" / "pages" / "page-001.png"), (360, 203))
        self.assertIn("page images: 5 (pdftoppm)", r.stdout)
        # --pages-png is a no-op alias
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "alias", "--pages-png", "--dpi", "36")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(list((self.tmp / "alias" / "pages").glob("*.png"))), 5)

    def test_no_pages_png_opts_out(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "work", "--no-pages-png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.tmp / "work" / "pages").exists())
        data = json.loads((self.tmp / "work" / "frames.json").read_text(encoding="utf-8"))
        self.assertIsNone(data["page_images"])
        outline = (self.tmp / "work" / "outline.md").read_text(encoding="utf-8")
        self.assertIn("not rendered (run again without --no-pages-png", outline)
        self.assertNotIn("page images:", r.stdout)

    def test_count_targets(self):
        out = self.tmp / "pages"
        out.mkdir()
        for name in ("page-001.png", "page-002.png", "page-004.png", "page-01.png"):
            (out / name).write_bytes(b"x")
        self.assertEqual(extract_pdf._count_targets(out, 3), 2)
        self.assertEqual(extract_pdf._count_targets(out, None), 2)

    @unittest.skipUnless(HAVE_PDFTOPPM, "pdftoppm not installed")
    def test_render_pages_twice_does_not_double_count(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        out = self.tmp / "pages"
        out.mkdir()
        for name in ("page-1.png", "page-01.png", "page-009.png", "page-012.png"):   # stale renders
            (out / name).write_bytes(b"old")
        for _ in range(2):
            self.assertEqual(extract_pdf.render_pages(pdf, out, 36, 5), (5, "pdftoppm"))
            self.assertEqual(sorted(p.name for p in out.glob("page-*.png")),
                             [f"page-{i:03d}.png" for i in range(1, 6)])
        self.assertEqual(extract_pdf.render_pages(pdf, out, 36), (5, "pdftoppm"))

    def test_degraded_outline_lists_every_page(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES, BEAMER_NUMS, images={2: 1, 3: 1}))
        with mock.patch.object(extract_pdf, "page_texts", return_value=(None, "")), \
                mock.patch.object(extract_pdf, "_pdf_pictures", return_value={}), \
                mock.patch.dict(sys.modules, {"pypdf": None}):
            res = extract_pdf.extract(pdf, self.tmp / "work", pages_png=False)
        self.assertEqual(res["signal"], "page labels")
        outline = (self.tmp / "work" / "outline.md").read_text(encoding="utf-8")
        self.assertIn("No PDF text extractor here", outline)
        self.assertIn("## Page 1 (frame 1, step 1 of 1, single)\n\n(no text: view the page)\n"
                      "Pictures: 0 (image XObjects drawn on the page)", outline)
        self.assertIn("## Page 3 (frame 2, step 2 of 3, figure build)\n\n(no text: view the page)\n"
                      "Pictures: 1 (image XObjects drawn on the page)", outline)
        self.assertEqual(outline.count("(no text: view the page)"), 5)
        # with pdfimages counts, those are used instead
        with mock.patch.object(extract_pdf, "page_texts", return_value=(None, "")), \
                mock.patch.object(extract_pdf, "_pdf_pictures", return_value={3: 2}), \
                mock.patch.dict(sys.modules, {"pypdf": None}):
            extract_pdf.extract(pdf, self.tmp / "work2", pages_png=False)
        outline = (self.tmp / "work2" / "outline.md").read_text(encoding="utf-8")
        self.assertIn("Pictures: 2 (pdfimages)", outline)
        self.assertIn("## Page 2 (frame 2, step 1 of 3, figure build)\n\n(no text: view the page)\n"
                      "Pictures: 0 (pdfimages)", outline)

    def test_png_writer(self):
        out = self.tmp / "x.png"
        extract_pdf._png_rgb(out, 2, 1, [bytes([255, 0, 0, 0, 0, 255])])
        self.assertEqual(crop_figure.png_size(out), (2, 1))
        data = out.read_bytes()
        idat = data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8]
        self.assertEqual(zlib.decompress(idat), b"\x00\xff\x00\x00\x00\x00\xff")


class CropTest(unittest.TestCase):
    def test_parse_box(self):
        self.assertEqual(crop_figure.parse_box("0.1, 0.2,0.5,0.25"), (0.1, 0.2, 0.5, 0.25))
        self.assertEqual(crop_figure.parse_box("10,20,300,200", px=True), (10, 20, 300, 200))
        for bad, px in (("0.1,0.2,0.5", False), ("a,b,c,d", False), ("0.6,0,0.5,0.5", False),
                        ("0,0,0,0.5", False), ("0,0,1.5,1", False), ("1.5,0,10,10", True),
                        ("-1,0,10,10", True)):
            with self.subTest(box=bad), self.assertRaises(crop_figure.CropError):
                crop_figure.parse_box(bad, px)

    def test_box_pixels(self):
        self.assertEqual(crop_figure.box_pixels((0.5, 0.25, 0.5, 0.5), False, 200, 100), (100, 25, 100, 50))
        self.assertEqual(crop_figure.box_pixels((150, 50, 100, 100), True, 200, 100), (150, 50, 50, 50))
        with self.assertRaises(crop_figure.CropError):
            crop_figure.box_pixels((300, 0, 10, 10), True, 200, 100)

    def test_pdftoppm_plan_downscales(self):
        # a 720 x 405 pt page at 144 dpi is 1440 x 810 px
        self.assertEqual(crop_figure.pdftoppm_plan((0, 0, 0.5, 0.5), False, (720, 405), 144, 2560),
                         (144.0, (0, 0, 720, 405)))
        r, (x, y, w, h) = crop_figure.pdftoppm_plan((0, 0, 1, 1), False, (720, 405), 144, 600)
        self.assertLessEqual(w, 600)
        self.assertGreater(w, 590)
        self.assertLess(r, 144)
        # a pixel box (right half of the 144-dpi render) scales with the resolution
        r, (x, y, w, h) = crop_figure.pdftoppm_plan((720, 0, 720, 405), True, (720, 405), 144, 360)
        self.assertLessEqual(w, 360)
        self.assertAlmostEqual(x, w, delta=2)

    def test_parse_args(self):
        a = crop_figure.parse_args(["p.png", "--box", "0,0,1,1", "-o", "f.png", "--jpeg"])
        self.assertEqual((a.out.name, a.jpeg, a.max_width), ("f.jpg", True, 1600))
        a = crop_figure.parse_args(["--pdf", "d.pdf", "--page", "3", "--box", "1,2,3,4", "--px",
                                    "-o", "f.jpeg"])
        self.assertEqual((a.page, a.box, a.jpeg, a.dpi), (3, (1, 2, 3, 4), True, 144))
        with mock.patch("sys.stderr"):
            for argv in (["--box", "0,0,1,1", "-o", "f.png"],                    # no input
                         ["--pdf", "d.pdf", "--box", "0,0,1,1", "-o", "f.png"],   # no --page
                         ["p.png", "--box", "0,0,2,1", "-o", "f.png"],            # off the page
                         ["p.png", "-o", "f.png"]):                               # no --box
                with self.subTest(argv=argv), self.assertRaises(SystemExit):
                    crop_figure.parse_args(argv)

    def test_no_tools_fails_clearly(self):
        with mock.patch.object(crop_figure.shutil, "which", return_value=None), \
                mock.patch.dict(sys.modules, {"PIL": None, "pypdfium2": None}):
            with self.assertRaises(crop_figure.CropError) as cm:
                crop_figure.crop(Path("p.png"), (0, 0, 1, 1), False, Path("o.png"))
        self.assertIn("Pillow is not installed", str(cm.exception))
        self.assertIn("placeholder", str(cm.exception))

    @unittest.skipUnless(HAVE_PDFTOPPM, "pdftoppm not installed")
    def test_crop_from_pdf(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        pdf = tmp / "d.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        r = run("crop_figure.py", "--pdf", pdf, "--page", "2", "--box", "0,0,0.5,0.5",
                "-o", tmp / "c.png", "--max-width", "300")
        self.assertEqual(r.returncode, 0, r.stderr)
        w, h = crop_figure.png_size(tmp / "c.png")
        self.assertLessEqual(w, 300)
        self.assertGreater(w, 290)


# ------------------------------------------------------------ synthetic pptx

_P_NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
         'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
         'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def _rels_xml(rels: list[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{i}" Type="{_REL}{t}" Target="{tg}"/>' for i, t, tg in rels)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{body}</Relationships>")


def _sp(id_, name, paras, ph=None, off=None):
    ph_xml = f"<p:ph {ph}/>" if ph else ""
    xfrm = (f'<a:xfrm><a:off x="{off[0]}" y="{off[1]}"/><a:ext cx="3000000" cy="1000000"/></a:xfrm>'
            if off else "")
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{id_}" name="{name}"/><p:cNvSpPr/><p:nvPr>{ph_xml}</p:nvPr>'
            f"</p:nvSpPr><p:spPr>{xfrm}</p:spPr><p:txBody><a:bodyPr/>{paras}</p:txBody></p:sp>")


def _para(text, lvl=0, extra=""):
    ppr = f'<a:pPr lvl="{lvl}">{extra}</a:pPr>' if (lvl or extra) else ""
    return f"<a:p>{ppr}<a:r><a:t>{text}</a:t></a:r></a:p>"


def make_pptx(path: Path):
    """Two slides: (1) layout-positioned title and body with bullet levels, a
    plain text box, a numbered list, a picture with alt text and notes;
    (2) hidden, a table, a chart, a grouped text box. 16:9."""
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    body = _sp(3, "Content", _para("First point") + _para("Detail", 1) + _para("Second point"),
               ph='type="body" idx="1"')                       # position from the layout
    side = _sp(4, "TextBox", _para("A side remark"), off=(8000000, 1500000))
    numbered = _sp(5, "Steps", _para("Resample", 0, '<a:buAutoNum type="arabicPeriod"/>')
                   + _para("No bullet here", 0, "<a:buNone/>"), off=(600000, 5000000))
    pic = ('<p:pic><p:nvPicPr><p:cNvPr id="6" name="Picture 6" descr="Histogram of bootstrap means"/>'
           '<p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId2"/></p:blipFill>'
           '<p:spPr><a:xfrm><a:off x="600000" y="3500000"/><a:ext cx="2000000" cy="1000000"/></a:xfrm>'
           "</p:spPr></p:pic>")
    title = _sp(2, "Title", _para("The bootstrap"), ph='type="title"')
    slide1 = (f'<p:sld {_P_NS}><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/>'
              f"<p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>{numbered}{pic}{side}{body}{title}"
              f"</p:spTree></p:cSld></p:sld>")
    cells = "".join(f"<a:tr h=\"1\">{''.join(f'<a:tc><a:txBody>{_para(c)}</a:txBody></a:tc>' for c in row)}</a:tr>"
                    for row in (("n", "SE"), ("10", "0.31"), ("100", "a|b")))
    table = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="3" name="Table"/><p:cNvGraphicFramePr/>'
             '<p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="600000" y="1500000"/><a:ext cx="1" cy="1"/>'
             '</p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
             f"<a:tbl>{cells}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>")
    chart = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="4" name="Chart"/><p:cNvGraphicFramePr/>'
             '<p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="600000" y="4000000"/><a:ext cx="1" cy="1"/>'
             '</p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"/>'
             "</a:graphic></p:graphicFrame>")
    group = ('<p:grpSp><p:nvGrpSpPr><p:cNvPr id="5" name="Group"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
             '<p:grpSpPr/>' + _sp(6, "Inner", _para("Grouped text"), off=(600000, 6000000)) + "</p:grpSp>")
    title2 = _sp(2, "Title", _para("Results"), ph='type="title"')
    slide2 = (f'<p:sld {_P_NS} show="0"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
              f"<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>{group}{chart}{table}{title2}"
              f"</p:spTree></p:cSld></p:sld>")
    layout = (f'<p:sldLayout {_P_NS}><p:cSld name="Title and Content"><p:spTree>'
              + _sp(2, "T", "", ph='type="title"', off=(600000, 300000))
              + _sp(3, "B", "", ph='type="body" idx="1"', off=(600000, 1500000))
              + "</p:spTree></p:cSld></p:sldLayout>")
    master = f'<p:sldMaster {_P_NS}><p:cSld><p:spTree/></p:cSld></p:sldMaster>'
    notes = (f'<p:notes {_P_NS}><p:cSld><p:spTree>'
             + _sp(2, "Slide Image", "", ph='type="sldImg"')
             + _sp(3, "Notes", _para("Ask: why resample with replacement?"), ph='type="body" idx="1"')
             + "</p:spTree></p:cSld></p:notes>")
    pres = (f'<p:presentation {_P_NS}><p:sldIdLst><p:sldId id="256" r:id="rId1"/>'
            '<p:sldId id="257" r:id="rId2"/></p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/>'
            "</p:presentation>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml",
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("_rels/.rels", _rels_xml([("rId1", "officeDocument", "ppt/presentation.xml")]))
        z.writestr("ppt/presentation.xml", pres)
        z.writestr("ppt/_rels/presentation.xml.rels",
                   _rels_xml([("rId1", "slide", "slides/slide1.xml"), ("rId2", "slide", "slides/slide2.xml")]))
        z.writestr("ppt/slides/slide1.xml", slide1)
        z.writestr("ppt/slides/_rels/slide1.xml.rels",
                   _rels_xml([("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"),
                              ("rId2", "image", "../media/image1.png"),
                              ("rId3", "notesSlide", "../notesSlides/notesSlide1.xml")]))
        z.writestr("ppt/slides/slide2.xml", slide2)
        z.writestr("ppt/slides/_rels/slide2.xml.rels",
                   _rels_xml([("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")]))
        z.writestr("ppt/slideLayouts/slideLayout1.xml", layout)
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels",
                   _rels_xml([("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]))
        z.writestr("ppt/slideMasters/slideMaster1.xml", master)
        z.writestr("ppt/notesSlides/notesSlide1.xml", notes)
        z.writestr("ppt/media/image1.png", png)


class ExtractPptxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        make_pptx(cls.tmp / "deck.pptx")
        cls.result = run("extract_pptx.py", cls.tmp / "deck.pptx", "-o", cls.tmp / "work")
        cls.data = json.loads((cls.tmp / "work" / "slides.json").read_text(encoding="utf-8"))
        cls.outline = (cls.tmp / "work" / "outline.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_runs(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_slide_size(self):
        self.assertEqual(self.data["slide_size"]["aspect"], "16:9")
        self.assertEqual(self.data["slide_size"]["inches"], [13.33, 7.5])
        self.assertEqual(extract_pptx._aspect(9144000, 6858000), "4:3")

    def test_title_and_reading_order(self):
        s1 = self.data["slides"][0]
        self.assertEqual(s1["title"], "The bootstrap")
        self.assertEqual([b["text"] for b in s1["body"]],
                         ["First point", "Detail", "Second point", "A side remark", "Resample",
                          "No bullet here"])
        self.assertEqual([b["level"] for b in s1["body"]][:3], [0, 1, 0])
        self.assertIn("- First point\n  - Detail\n- Second point\nA side remark", self.outline)
        self.assertIn("1. Resample\nNo bullet here", self.outline)
        pic = self.outline.index("[picture: media/slide001-1.png")
        self.assertLess(self.outline.index("A side remark"), pic)      # same row as the body
        self.assertLess(pic, self.outline.index("1. Resample"))

    def test_picture_alt_and_media(self):
        img = self.data["slides"][0]["images"][0]
        self.assertEqual(img["alt"], "Histogram of bootstrap means")
        self.assertEqual(img["file"], "media/slide001-1.png")
        self.assertTrue((self.tmp / "work" / img["file"]).is_file())
        self.assertIn('alt: "Histogram of bootstrap means"', self.outline)

    def test_notes(self):
        self.assertEqual(self.data["slides"][0]["notes"], "Ask: why resample with replacement?")
        self.assertIn("Notes:\n> Ask: why resample with replacement?", self.outline)

    def test_table_chart_group_hidden(self):
        s2 = self.data["slides"][1]
        self.assertTrue(s2["hidden"])
        self.assertEqual(s2["tables"], ["| n | SE |\n|---|---|\n| 10 | 0.31 |\n| 100 | a\\|b |"])
        self.assertEqual(s2["flags"], ["chart"])
        self.assertEqual([b["text"] for b in s2["body"]], ["Grouped text"])
        self.assertIn("## Slide 2 — Results (hidden)", self.outline)
        self.assertLess(self.outline.index("| n | SE |"), self.outline.index("[chart:"))

    def test_bad_file(self):
        bad = self.tmp / "bad.pptx"
        bad.write_bytes(b"not a zip")
        r = run("extract_pptx.py", bad, "-o", self.tmp / "bad")
        self.assertEqual(r.returncode, 1)
        self.assertIn("could not read", r.stderr)



class OutlineCropHintTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    @unittest.skipUnless(HAVE_PDFTOPPM, "pdftoppm not installed")
    def test_crop_hint_uses_the_pdf_at_300_dpi(self):
        pdf = self.tmp / "deck.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        r = run("extract_pdf.py", pdf, "-o", self.tmp / "work", "--dpi", "36")
        self.assertEqual(r.returncode, 0, r.stderr)
        outline = (self.tmp / "work" / "outline.md").read_text(encoding="utf-8")
        self.assertIn("crop_figure.py --pdf deck.pdf --page N --dpi 300 --box x,y,w,h", outline)
        self.assertNotIn("--dpi 36 --box", outline)


HAVE_PDFIMAGES = shutil.which("pdfimages") is not None
try:
    import PIL  # noqa: F401
    HAVE_PILLOW = True
except ImportError:
    HAVE_PILLOW = False


def image_pdf(images: list[tuple[int, int, tuple[float, float, float, float]]],
              page=(720, 405)) -> bytes:
    """A one-page PDF drawing gray images: (stored width, stored height,
    (x, y, w, h) drawn on the page in points from the top left)."""
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>"}
    xo = " ".join(f"/Im{k} {10 + k} 0 R" for k in range(len(images)))
    objs[2] = b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
    objs[3] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page[0]} {page[1]}] /Contents 4 0 R "
               f"/Resources << /XObject << {xo} >> >> >>").encode()
    streams = {}
    ops = []
    for k, (w, h, (x, y, dw, dh)) in enumerate(images):
        pixels = bytes((17 * (i % w) + 5 * (i // w) + 60 * k) % 256 for i in range(w * h))
        streams[10 + k] = (f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace "
                           f"/DeviceGray /BitsPerComponent 8 /Filter /FlateDecode".encode(),
                           zlib.compress(pixels))
        ops.append(f"q {dw} 0 0 {dh} {x} {page[1] - y - dh} cm /Im{k} Do Q")
    streams[4] = (b"/Filter /FlateDecode", zlib.compress("\n".join(ops).encode()))
    out = bytearray(b"%PDF-1.5\n")
    offsets = {}
    for num in sorted(set(objs) | set(streams)):
        offsets[num] = len(out)
        if num in streams:
            d, body = streams[num]
            out += f"{num} 0 obj\n<< ".encode() + d + f" /Length {len(body)} >>\nstream\n".encode()
            out += body + b"\nendstream\nendobj\n"
        else:
            out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    size = max(offsets) + 1
    xref = len(out)
    out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
    for n in range(1, size):
        out += (f"{offsets[n]:010d} 00000 n \n" if n in offsets else "0000000000 00000 f \n").encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


class NativeCropTest(unittest.TestCase):
    """crop_figure.py --native: a raster figure at the resolution the PDF stores."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def pdf(self, images) -> Path:
        path = self.tmp / "d.pdf"
        path.write_bytes(image_pdf(images))
        return path

    def test_choose_image(self):
        images = [{"num": 0, "width": 10, "height": 10}, {"num": 1, "width": 50, "height": 40}]
        rects = [(0.1, 0.1, 0.3, 0.3), (0.5, 0.5, 0.2, 0.2)]
        image, rect = crop_figure.choose_image(images, rects, (0.05, 0.05, 0.4, 0.4))
        self.assertEqual((image["num"], rect), (0, rects[0]))  # the overlap, not the size
        image, rect = crop_figure.choose_image(images, None, (0.05, 0.05, 0.4, 0.4))
        self.assertEqual((image["num"], rect), (1, None))  # no positions: the largest
        with self.assertRaisesRegex(crop_figure.NativeUnavailable, "vector figure"):
            crop_figure.choose_image(images, rects, (0.0, 0.0, 1.0, 1.0))
        self.assertAlmostEqual(crop_figure.overlap((0, 0, 2, 2), (1, 1, 2, 2)), 1.0)

    def test_parse_args_and_missing_pdfimages(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            crop_figure.parse_args(["p.png", "--native", "--box", "0,0,1,1", "-o", "f.png"])
        a = crop_figure.parse_args(["--pdf", "d.pdf", "--page", "2", "--native", "--box",
                                    "0,0,1,1", "-o", "f.png"])
        self.assertTrue(a.native)
        real = shutil.which
        with mock.patch.object(crop_figure.shutil, "which",
                               side_effect=lambda n: None if n == "pdfimages" else real(n)):
            with self.assertRaisesRegex(crop_figure.NativeUnavailable, "pdfimages"):
                crop_figure.native(Path("d.pdf"), 1, (0, 0, 1, 1), False, 144, Path("o.png"),
                                   1600, False)

    @unittest.skipUnless(HAVE_PDFIMAGES and HAVE_PDFTOPPM, "Poppler not installed")
    def test_native_image_at_its_own_size(self):
        # a 120 x 60 image drawn 360 x 180 pt (5 times the pixels a 72 dpi crop would have)
        pdf = self.pdf([(120, 60, (300, 150, 360, 180)), (20, 20, (20, 20, 60, 60))])
        r = run("crop_figure.py", "--pdf", pdf, "--page", "1", "--native",
                "--box", "0.38,0.3,0.6,0.6", "-o", self.tmp / "n.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(crop_figure.png_size(self.tmp / "n.png"), (120, 60))
        self.assertIn("--native: 120 x 60 px, native image 0 of page 1 (the image under --box)",
                      r.stdout)
        # the small image in the corner, by its box
        r = run("crop_figure.py", "--pdf", pdf, "--page", "1", "--native",
                "--box", "0.01,0.02,0.12,0.2", "-o", self.tmp / "s.png")
        self.assertEqual(crop_figure.png_size(self.tmp / "s.png"), (20, 20), r.stdout + r.stderr)
        # a box with no raster image under it: the normal crop, said twice
        r = run("crop_figure.py", "--pdf", pdf, "--page", "1", "--native",
                "--box", "0.4,0.0,0.5,0.3", "-o", self.tmp / "v.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--native: the raster images cover at most", r.stderr)
        self.assertIn("using the normal crop", r.stderr)
        self.assertIn("normal crop, not native:", r.stdout)

    @unittest.skipUnless(HAVE_PDFIMAGES and HAVE_PDFTOPPM, "Poppler not installed")
    def test_vector_page_falls_back(self):
        pdf = self.tmp / "v.pdf"
        pdf.write_bytes(make_pdf(REVEAL_PAGES))
        r = run("crop_figure.py", "--pdf", pdf, "--page", "2", "--native",
                "--box", "0,0,0.5,0.5", "-o", self.tmp / "v.png")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("page 2 has no raster image (a vector figure)", r.stderr)
        self.assertTrue((self.tmp / "v.png").is_file())

    @unittest.skipUnless(HAVE_PDFIMAGES and HAVE_PDFTOPPM, "Poppler not installed")
    def test_stretched_cut_and_wide_images(self):
        # drawn 20% wider than stored; a box over the left half; a cap below the width
        pdf = self.pdf([(100, 50, (100, 100, 480, 200))])
        cases = [("0.1,0.2,0.75,0.6", "1600", (100, 42)),   # drawn shape 2.4:1
                 ("0.1,0.2,0.4,0.6", "1600", (54, 42)),     # cut to the box (its left 54%)
                 ("0.1,0.2,0.75,0.6", "50", (50, 21))]      # and scaled to --max-width
        for box, cap, size in cases:
            r = run("crop_figure.py", "--pdf", pdf, "--page", "1", "--native", "--box", box,
                    "--max-width", cap, "-o", self.tmp / "n.png")
            self.assertEqual(r.returncode, 0, r.stderr)
            if HAVE_PILLOW:
                self.assertIn("--native:", r.stdout)
                w, h = crop_figure.png_size(self.tmp / "n.png")
                self.assertLessEqual(abs(w - size[0]) + abs(h - size[1]), 2, (box, cap, w, h))
            else:
                self.assertIn("needs Pillow", r.stderr)
                self.assertIn("normal crop, not native:", r.stdout)

    def test_conversion_prefers_native_for_raster_figures(self):
        conv = " ".join((ROOT / "skills" / "marp-um" / "references" / "conversion.md")
                        .read_text(encoding="utf-8").split())
        self.assertIn("**Photos, screenshots and pasted tables: `--native`.**", conv)
        self.assertIn("**Vector plots and diagrams**", conv)
        self.assertIn("--native", crop_figure.__doc__)


if __name__ == "__main__":
    unittest.main()
