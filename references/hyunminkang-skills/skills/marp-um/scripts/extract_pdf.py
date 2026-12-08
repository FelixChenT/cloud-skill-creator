#!/usr/bin/env python3
"""Extract a PDF deck into an outline, page images and frame groups for conversion.

Usage:
  python3 extract_pdf.py deck.pdf -o WORKDIR [--no-pages-png] [--dpi 144]

  Pages are rendered by default (--pages-png is still accepted and does
  nothing); --no-pages-png skips the rendering.

Writes:
  WORKDIR/outline.md    one section per page: page and frame number, the
                        frame's group, its text (lines that repeat on most
                        pages, such as headers and footers, are listed once
                        at the top), likely equation lines marked [math?],
                        and '[N picture(s) not in the text: view the page]'
  WORKDIR/frames.json   the frame groups: pages, kind and the suggested
                        slides for each
  WORKDIR/pages/page-NNN.png   unless --no-pages-png, when pdftoppm or
                        pypdfium2 is present (crop figures from these with
                        crop_figure.py); older page-*.png files there are
                        deleted first

Frame grouping (overlay pages of one frame), first signal that works:
  1. /PageLabels: Beamer labels every overlay page with its frame number.
     Read with pypdf when installed, else with a small built-in parser.
     Some producers (xdvipdfmx) write the label tree with frame indices in
     place of page indices; that tree is detected and only its frame count
     is used.
  2. a 'k / N' frame counter in the footer (Beamer's default footline).
  3. text continuation: page N+1's text starts with page N's text.
  4. none: one slide per page.

Without a text extractor (no pdftotext or pypdf), outline.md still lists
every page with its frame, step and kind, '(no text: view the page)' and a
picture count (pdfimages, else the image XObjects the page draws).

Each group is a 'text reveal' (later pages only add text: one slide from the
last page) or a 'figure build' (pictures change, or the text is replaced:
one slide per page). Single pages are 'single'.

Standard library only; uses pdftotext, pdfimages and pdftoppm (Poppler),
pypdf and pypdfium2 when present. Python 3.9+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import shutil
import struct
import subprocess
import sys
import unicodedata
import zlib
from collections import Counter
from pathlib import Path


# ---------------------------------------------------------------------------
# Copied from canvas-quizbank's scripts/extract_material.py. Keep identical:
# tests/test_marp_um_convert.py compares the source of these functions.

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

def _pdf_pictures(src: Path) -> dict[int, int]:
    """Page -> number of real pictures (pdfimages -list), ignoring masks,
    icons and flat fills (under 200x100 px or under 1 KB stored). Empty when
    pdfimages is not installed."""
    if not shutil.which("pdfimages"):
        return {}
    r = subprocess.run(["pdfimages", "-list", str(src)], capture_output=True, text=True)
    scale = {"B": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}
    counts: dict[int, int] = {}
    for line in r.stdout.splitlines()[2:]:
        f = line.split()
        if len(f) < 15 or not f[0].isdigit() or f[2] != "image":
            continue
        m = re.match(r"([\d.]+)([BKMG])$", f[14])
        size = float(m.group(1)) * scale[m.group(2)] if m else 0
        if int(f[3]) >= 200 and int(f[4]) >= 100 and size >= 1024:
            counts[int(f[0])] = counts.get(int(f[0]), 0) + 1
    return counts

# ---------------------------------------------------------------------------


def page_texts(src: Path, layout: bool) -> tuple[list[str] | None, str]:
    """Per-page text and the tool that made it: pdftotext (Poppler), else
    pypdf. (None, '') when neither is present or both fail."""
    if shutil.which("pdftotext"):
        cmd = ["pdftotext", "-enc", "UTF-8"] + (["-layout"] if layout else []) + [str(src), "-"]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0:
            pages = r.stdout.decode("utf-8", "replace").split("\f")
            if pages and not pages[-1].strip():
                pages.pop()
            return pages, "pdftotext"
    try:
        import pypdf  # type: ignore
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        return [pg.extract_text() or "" for pg in pypdf.PdfReader(str(src)).pages], "pypdf"
    except Exception:
        return None, ""


# --------------------------------------------------------- built-in PDF reader

class Name(str):
    """A PDF name (/Foo), stored without the slash."""


class Ref(tuple):
    """An indirect reference (num, gen)."""


_WS = b"\x00\t\n\x0c\r "
_DELIM = b"()<>[]{}/%"
_OBJ_RE = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")


class PDFError(Exception):
    pass


class MiniPDF:
    """Just enough of a PDF reader for the page tree, /PageLabels and the
    XObjects each page draws: scans every 'N G obj' in the file (so a broken
    or missing xref table does not matter), opens object streams
    (FlateDecode), and resolves references. No encryption support."""

    def __init__(self, data: bytes):
        self.data = data
        self.where: dict[int, tuple] = {}     # num -> ("file", offset) | ("stm", num, index)
        self.cache: dict[int, object] = {}
        self.objstm: dict[int, tuple[bytes, list[tuple[int, int]], int]] = {}
        self._scan()

    # -- tokenizer
    def _skip(self, buf: bytes, i: int) -> int:
        n = len(buf)
        while i < n:
            c = buf[i]
            if c in _WS:
                i += 1
            elif c == 0x25:                      # % comment
                while i < n and buf[i] not in b"\r\n":
                    i += 1
            else:
                break
        return i

    def parse(self, buf: bytes, i: int):
        """Parse one object at buf[i:]; return (value, next index)."""
        i = self._skip(buf, i)
        if i >= len(buf):
            raise PDFError("unexpected end")
        c = buf[i:i + 1]
        if buf.startswith(b"<<", i):
            out, i = {}, i + 2
            while True:
                i = self._skip(buf, i)
                if buf.startswith(b">>", i):
                    return out, i + 2
                key, i = self.parse(buf, i)
                val, i = self.parse(buf, i)
                out[str(key)] = val
        if c == b"<":
            j = buf.index(b">", i)
            hexs = re.sub(rb"\s", b"", buf[i + 1:j])
            if len(hexs) % 2:
                hexs += b"0"
            return bytes.fromhex(hexs.decode("ascii")), j + 1
        if c == b"[":
            out, i = [], i + 1
            while True:
                i = self._skip(buf, i)
                if buf.startswith(b"]", i):
                    return out, i + 1
                val, i = self.parse(buf, i)
                out.append(val)
        if c == b"(":
            return self._literal(buf, i + 1)
        if c == b"/":
            j = i + 1
            while j < len(buf) and buf[j] not in _WS and buf[j] not in _DELIM:
                j += 1
            raw = re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), buf[i + 1:j])
            return Name(raw.decode("latin-1")), j
        j = i
        while j < len(buf) and buf[j] not in _WS and buf[j] not in _DELIM:
            j += 1
        tok = buf[i:j]
        if not tok:
            raise PDFError(f"bad token at {i}")
        if re.fullmatch(rb"\d+", tok):
            m = re.compile(rb"\s+(\d+)\s+R(?![^\x00\t\n\x0c\r ()<>\[\]{}/%])").match(buf, j)
            if m:
                return Ref((int(tok), int(m.group(1)))), m.end()
            return int(tok), j
        if re.fullmatch(rb"[+-]?(\d+\.?\d*|\.\d+)", tok):
            return float(tok) if b"." in tok else int(tok), j
        return {b"true": True, b"false": False, b"null": None}.get(tok, Name(tok.decode("latin-1"))), j

    def _literal(self, buf: bytes, i: int):
        out, depth = bytearray(), 1
        esc = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
        while i < len(buf):
            c = buf[i]
            if c == 0x5C:                        # backslash
                i += 1
                d = buf[i]
                if d in esc:
                    out.append(esc[d])
                elif 0x30 <= d <= 0x37:
                    m = re.compile(rb"[0-7]{1,3}").match(buf, i)
                    out.append(int(m.group(0), 8) & 0xFF)
                    i = m.end() - 1
                elif d == 0x0D:
                    if buf[i + 1:i + 2] == b"\n":
                        i += 1
                elif d != 0x0A:
                    out.append(d)
            elif c == 0x28:
                depth += 1
                out.append(c)
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    return bytes(out), i + 1
                out.append(c)
            else:
                out.append(c)
            i += 1
        raise PDFError("unterminated string")

    # -- objects
    def _stream_bounds(self, start: int, length) -> tuple[int, int]:
        if self.data.startswith(b"\r\n", start):
            start += 2
        elif self.data[start:start + 1] in (b"\n", b"\r"):
            start += 1
        if isinstance(length, int) and self.data[start + length:start + length + 12].lstrip().startswith(b"endstream"):
            return start, start + length
        end = self.data.find(b"endstream", start)
        if end < 0:
            raise PDFError("no endstream")
        return start, end

    def _scan(self):
        pos, data = 0, self.data
        while True:
            m = _OBJ_RE.search(data, pos)
            if not m:
                break
            num = int(m.group(1))
            pos = m.end()
            try:
                val, after = self.parse(data, m.end())
            except (PDFError, ValueError, IndexError):
                continue
            self.where[num] = ("file", m.end())
            self.cache.pop(num, None)
            k = self._skip(data, after)
            if isinstance(val, dict) and data.startswith(b"stream", k):
                s, e = self._stream_bounds(k + 6, val.get("Length"))
                pos = e + 9
                if val.get("Type") == "ObjStm":
                    self._index_objstm(num, val, data[s:e])
            else:
                pos = after

    def _index_objstm(self, num: int, d: dict, raw: bytes):
        try:
            body = self.decode(d, raw)
            n, first = int(d["N"]), int(d["First"])
            nums = [int(x) for x in body[:first].split()]
        except Exception:
            return
        pairs = list(zip(nums[0::2], nums[1::2]))[:n]
        self.objstm[num] = (body, pairs, first)
        for idx, (onum, _off) in enumerate(pairs):
            self.where[onum] = ("stm", num, idx)
            self.cache.pop(onum, None)

    @staticmethod
    def decode(d: dict, raw: bytes) -> bytes:
        filters = d.get("Filter")
        filters = filters if isinstance(filters, list) else ([filters] if filters else [])
        for f in filters:
            if f in ("FlateDecode", "Fl"):
                raw = zlib.decompressobj().decompress(raw)
            else:
                raise PDFError(f"unsupported filter {f}")
        return raw

    def get(self, num: int):
        if num in self.cache:
            return self.cache[num]
        loc = self.where.get(num)
        val = None
        if loc and loc[0] == "file":
            val, _ = self.parse(self.data, loc[1])
        elif loc:
            body, pairs, first = self.objstm[loc[1]]
            val, _ = self.parse(body, first + pairs[loc[2]][1])
        self.cache[num] = val
        return val

    def resolve(self, v, depth: int = 0):
        while isinstance(v, Ref) and depth < 32:
            v, depth = self.get(v[0]), depth + 1
        return v

    def stream(self, ref) -> bytes | None:
        """Decoded data of a stream object given by reference."""
        if not isinstance(ref, Ref):
            return None
        loc = self.where.get(ref[0])
        if not loc or loc[0] != "file":
            return None
        d, after = self.parse(self.data, loc[1])
        k = self._skip(self.data, after)
        if not (isinstance(d, dict) and self.data.startswith(b"stream", k)):
            return None
        s, e = self._stream_bounds(k + 6, self.resolve(d.get("Length")))
        return self.decode(d, self.data[s:e])

    def root(self) -> dict:
        roots = re.findall(rb"/Root\s+(\d+)\s+(\d+)\s+R", self.data)
        if not roots:
            raise PDFError("no /Root")
        if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", self.data):
            raise PDFError("encrypted")
        return self.resolve(Ref((int(roots[-1][0]), int(roots[-1][1]))))

    def pages(self) -> list[tuple[Ref | None, dict]]:
        """Leaf pages in order as (reference, page dict with inherited
        /Resources)."""
        out: list[tuple] = []
        seen: set = set()

        def walk(ref, node, res):
            if isinstance(ref, Ref):
                if ref in seen:
                    return
                seen.add(ref)
            node = self.resolve(node)
            if not isinstance(node, dict):
                return
            res = node.get("Resources", res)
            if node.get("Type") == "Pages" or "Kids" in node:
                for kid in self.resolve(node.get("Kids")) or []:
                    walk(kid, kid, res)
            else:
                page = dict(node)
                page["Resources"] = res
                out.append((ref, page))

        pages = self.root().get("Pages")
        walk(pages, pages, None)
        return out

    def page_labels(self, npages: int) -> list[str] | None:
        tree = self.resolve(self.root().get("PageLabels"))
        if not isinstance(tree, dict):
            return None
        nums: list[tuple[int, dict]] = []

        def walk(node, depth=0):
            node = self.resolve(node)
            if not isinstance(node, dict) or depth > 16:
                return
            arr = self.resolve(node.get("Nums")) or []
            for k, v in zip(arr[0::2], arr[1::2]):
                v = self.resolve(v)
                if isinstance(k, int) and isinstance(v, dict):
                    nums.append((k, {"S": v.get("S"), "P": _pdf_string(self.resolve(v.get("P"))),
                                     "St": self.resolve(v.get("St"))}))
            for kid in self.resolve(node.get("Kids")) or []:
                walk(kid, depth + 1)

        walk(tree)
        return labels_from_nums(nums, npages) if nums else None

    def _drawn_xobjects(self, page: dict) -> list[tuple[str, object]] | None:
        """(name, reference or None) of each XObject a page draws with 'Do',
        in order of first use; None when its content cannot be decoded."""
        res = self.resolve(page.get("Resources")) or {}
        xobj = self.resolve(res.get("XObject")) if isinstance(res, dict) else None
        xobj = xobj if isinstance(xobj, dict) else {}
        contents = page.get("Contents")
        refs = self.resolve(contents) if isinstance(contents, Ref) and not self._is_stream(contents) else contents
        refs = refs if isinstance(refs, list) else [refs]
        try:
            body = b"\n".join(self.stream(r) or b"" for r in refs)
        except (PDFError, zlib.error):
            return None
        used = re.findall(rb"/([^\s/\[\]<>(){}%]+)\s*Do\b", body)
        return [(name, xobj.get(name)) for name in dict.fromkeys(u.decode("latin-1") for u in used)]

    def page_xobjects(self, page: dict) -> list[str] | None:
        """Object numbers of the XObjects (images and forms) a page draws
        with 'Do'; None when its content cannot be decoded."""
        drawn = self._drawn_xobjects(page)
        if drawn is None:
            return None
        return [f"{ref[0]}" if isinstance(ref, Ref) else f"/{name}" for name, ref in drawn]

    def page_image_count(self, page: dict) -> int | None:
        """Number of image XObjects (/Subtype /Image) a page draws directly
        with 'Do'; None when its content cannot be decoded."""
        drawn = self._drawn_xobjects(page)
        if drawn is None:
            return None
        count = 0
        for _name, ref in drawn:
            try:
                d = self.resolve(ref)
            except (PDFError, ValueError, IndexError):
                continue
            if isinstance(d, dict) and d.get("Subtype") == "Image":
                count += 1
        return count

    def _is_stream(self, ref: Ref) -> bool:
        loc = self.where.get(ref[0])
        if not loc or loc[0] != "file":
            return False
        _, after = self.parse(self.data, loc[1])
        return self.data.startswith(b"stream", self._skip(self.data, after))


def _pdf_string(v) -> str | None:
    if isinstance(v, bytes):
        if v.startswith(b"\xfe\xff"):
            return v[2:].decode("utf-16-be", "replace")
        if v.startswith(b"\xef\xbb\xbf"):
            return v[3:].decode("utf-8", "replace")
        return v.decode("latin-1")
    return str(v) if v is not None else None


def _roman(n: int) -> str:
    out = ""
    for value, sym in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
                       (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= value:
            out, n = out + sym, n - value
    return out


def labels_from_nums(nums: list[tuple[int, dict]], npages: int) -> list[str]:
    """Labels of pages 0..npages-1 from /PageLabels number-tree entries
    (key, {'S': style, 'P': prefix, 'St': start}), as the PDF spec reads
    them: each entry covers the pages from its key to the next key."""
    nums = sorted(nums, key=lambda kv: kv[0])
    labels = []
    for i in range(npages):
        entry = None
        for k, d in nums:
            if k <= i:
                entry = (k, d)
        if entry is None:
            labels.append(str(i + 1))
            continue
        k, d = entry
        st = d.get("St") if isinstance(d.get("St"), int) else 1
        value = st + i - k
        style = str(d.get("S") or "")
        num = {"D": str(value), "R": _roman(value).upper(), "r": _roman(value),
               "A": chr(65 + (value - 1) % 26) * ((value - 1) // 26 + 1),
               "a": chr(97 + (value - 1) % 26) * ((value - 1) // 26 + 1)}.get(style, "")
        labels.append((d.get("P") or "") + num)
    return labels


def read_pdf_structure(src: Path, npages_hint: int | None = None) -> dict:
    """Page labels and per-page XObjects. Labels come from pypdf when
    importable, else the built-in reader. Keys: labels, labels_how,
    xobjects (list or None), image_counts (images drawn per page, list or
    None), npages, notes."""
    out = {"labels": None, "labels_how": "", "xobjects": None, "image_counts": None,
           "npages": npages_hint, "notes": []}
    pdf = None
    try:
        pdf = MiniPDF(src.read_bytes())
        pages = pdf.pages()
        out["npages"] = len(pages) or npages_hint
        out["xobjects"] = [pdf.page_xobjects(p) for _, p in pages]
        out["image_counts"] = [pdf.page_image_count(p) for _, p in pages]
    except Exception as exc:          # a damaged or encrypted file
        out["notes"].append(f"Built-in PDF reader could not read the page tree ({exc}).")
        pdf = None
    try:
        import pypdf  # type: ignore
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        reader = pypdf.PdfReader(str(src))
        if "/PageLabels" in reader.trailer["/Root"]:
            out["labels"], out["labels_how"] = list(reader.page_labels), "pypdf"
        else:
            out["labels_how"] = "pypdf: no /PageLabels"
        out["npages"] = out["npages"] or len(reader.pages)
        return out
    except ImportError:
        pass
    except Exception as exc:
        out["notes"].append(f"pypdf could not read the labels ({exc}).")
    if pdf is not None and out["npages"]:
        try:
            out["labels"] = pdf.page_labels(out["npages"])
            out["labels_how"] = "built-in reader" if out["labels"] else "built-in reader: no /PageLabels"
        except Exception as exc:
            out["notes"].append(f"Built-in reader could not read /PageLabels ({exc}).")
    elif pdf is None:
        out["labels_how"] = "not read"
    return out


# ------------------------------------------------------------------ grouping

_COUNTER = re.compile(r"(?<![\d.,])(\d{1,4})\s*/\s*(\d{1,4})(?![\d.,])")


def _norm_line(line: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", line)).strip()


def chrome_lines(texts: list[str]) -> set[str]:
    """Lines (whitespace-normalized, 'k / N' counters masked) that repeat on
    at least 60% of the pages, spread over the deck (on 90% of the pages, or
    in two or more separate runs, so a long reveal frame is not chrome):
    headers, footers, navigation. Needs 5+ pages."""
    if len(texts) < 5:
        return set()
    where: dict[str, list[int]] = {}
    for i, t in enumerate(texts):
        for ln in {_COUNTER.sub("#/#", _norm_line(ln)) for ln in t.split("\n") if ln.strip()}:
            where.setdefault(ln, []).append(i)
    out = set()
    for ln, pages in where.items():
        runs = 1 + sum(1 for a, b in zip(pages, pages[1:]) if b > a + 1)
        if len(pages) >= 0.6 * len(texts) and (len(pages) >= 0.9 * len(texts) or runs >= 2):
            out.add(ln)
    return out


def _is_chrome(line: str, chrome: set[str]) -> bool:
    n = _norm_line(line)
    return not n or _COUNTER.sub("#/#", n) in chrome or re.fullmatch(r"[.\s·•]+", n) is not None


def content_words(text: str, chrome: set[str]) -> list[str]:
    """Words of a page without its chrome lines and dot-only lines."""
    words: list[str] = []
    for ln in text.split("\n"):
        if not _is_chrome(ln, chrome):
            words.extend(_norm_line(ln).split(" "))
    return words


def footer_counters(texts: list[str]) -> list[int | None] | None:
    """The 'k / N' frame counter of each page (the last such match on the
    page), when at least 80% of pages carry one with the same N, k never
    decreases, and it is not simply the page number."""
    found = []
    for t in texts:
        ms = _COUNTER.findall(t)
        found.append((int(ms[-1][0]), int(ms[-1][1])) if ms else None)
    hits = [f for f in found if f]
    if len(texts) < 2 or len(hits) < 0.8 * len(texts):
        return None
    total = Counter(n for _, n in hits).most_common(1)[0][0]
    ks = [f[0] if f and f[1] == total and 1 <= f[0] <= total else None for f in found]
    seq = [k for k in ks if k is not None]
    if len(seq) < 0.8 * len(texts) or any(b < a for a, b in zip(seq, seq[1:])):
        return None
    if all(k == i + 1 for i, k in enumerate(ks)):
        return None                     # a page counter, not a frame counter
    return ks


def _contains(a: list[str], b: list[str]) -> bool:
    """Every word of a also appears in b (as a multiset). Order is not
    checked: pdftotext reorders the pieces of a multi-line equation."""
    cb = Counter(b)
    return all(cb[w] >= c for w, c in Counter(a).items())


def continues(prev: list[str], cur: list[str]) -> bool:
    """Text continuation: cur starts with prev's text, or keeps prev's
    first words (the title) and contains all of prev's words."""
    if not prev or len(cur) < len(prev):
        return False
    head = min(5, len(prev))
    return cur[:len(prev)] == prev or (cur[:head] == prev[:head] and _contains(prev, cur))


def groups_from_keys(keys: list) -> list[list[int]]:
    """Consecutive pages with the same key (None never joins) -> groups of
    1-based page numbers."""
    groups: list[list[int]] = []
    for i, k in enumerate(keys):
        if groups and k is not None and keys[i - 1] == k:
            groups[-1].append(i + 1)
        else:
            groups.append([i + 1])
    return groups


def labels_plausible(labels: list[str], words: list[list[str]] | None = None,
                     counters: list | None = None) -> tuple[bool, str]:
    """Reject the label trees some producers (xdvipdfmx) write with frame
    indices as keys: every page gets its own label except the last label,
    which covers all remaining pages. Such a tree is broken when that tail
    is over a third of the pages, a footer frame counter splits it, or its
    pages do not share a title or continue each other's text. With neither
    text nor a footer counter to check it, a tree of that shape is
    rejected (one slide per page is the safe reading)."""
    groups = groups_from_keys(labels)
    sizes = [len(g) for g in groups]
    if len(labels) < 6 or len(groups) < 2 or max(sizes[:-1]) > 1 or sizes[-1] < 2:
        return True, ""
    if not words and not counters:
        return False, ("label tree looks like xdvipdfmx frame indices and there is no text "
                       "to check it; one slide per page")
    tail = groups[-1]
    broken = sizes[-1] > len(labels) / 3
    if not broken and counters:
        broken = len({counters[p - 1] for p in tail}) > 1
    if not broken and words:
        broken = not all(continues(words[a - 1], words[b - 1])
                         or (words[a - 1][:3] == words[b - 1][:3] and words[a - 1])
                         for a, b in zip(tail, tail[1:]))
    if broken:
        return False, (f"/PageLabels lists {len(groups)} labels but its keys are frame indices, "
                       f"not page indices (pages {tail[0]}-{tail[-1]} all get the last "
                       f"label), so only its frame count ({len(groups)}) is usable")
    return True, ""


def group_pages(texts: list[str] | None, labels: list[str] | None = None,
                npages: int | None = None) -> dict:
    """Frame groups from the first signal that works (page labels, footer
    counter, text continuation, none). texts are pdftotext pages without
    -layout. Returns {signal, groups (lists of 1-based pages), frame_ids (one
    per group), notes}."""
    n = npages or (len(texts) if texts else len(labels or []))
    if texts is not None and len(texts) != n:
        texts = None
    notes: list[str] = []
    ks = footer_counters(texts) if texts else None
    chrome = chrome_lines(texts) if texts else set()
    words = [content_words(t, chrome) for t in texts] if texts else None
    expected = None
    if labels and len(labels) == n:
        ok, why = labels_plausible(labels, words, ks)
        groups = groups_from_keys(labels)
        if ok:
            if len(groups) == n:
                notes.append("/PageLabels gives every page its own label (no overlay pages recorded).")
            return {"signal": "page labels", "groups": groups,
                    "frame_ids": [labels[g[0] - 1] for g in groups], "notes": notes}
        notes.append(why + ".")
        expected = len(groups)
    elif labels:
        notes.append(f"/PageLabels has {len(labels)} labels for {n} pages; ignored.")
    else:
        notes.append("No /PageLabels in the PDF (or it could not be read).")
    if ks:
        groups = groups_from_keys(ks)
        nk = len({k for k in ks if k is not None})
        note = f"Used the 'k / N' frame counter in the footer: {nk} frames."
        if expected is not None:
            note += (" It agrees with the /PageLabels frame count." if nk == expected
                     else f" /PageLabels says {expected}: check the grouping.")
        notes.append(note)
        return {"signal": "footer counter", "groups": groups,
                "frame_ids": [str(ks[g[0] - 1]) if ks[g[0] - 1] else "" for g in groups],
                "notes": notes}
    if words:
        keys: list = []
        frame = 0
        for i, w in enumerate(words):
            if not (i and continues(words[i - 1], w)):
                frame += 1
            keys.append(frame)
        groups = groups_from_keys(keys)
        if len(groups) < n:
            notes.append(f"Grouped by text continuation (page N+1 starts with page N's text, "
                         f"or keeps its title and all its words): {len(groups)} frames.")
            return {"signal": "text continuation", "groups": groups,
                    "frame_ids": [str(i + 1) for i in range(len(groups))], "notes": notes}
        notes.append("No page continues the previous page's text.")
    elif texts is None:
        notes.append("No page text to compare (no pdftotext or pypdf).")
    notes.append("No frame signal found: one slide per page.")
    return {"signal": "none", "groups": [[i + 1] for i in range(n)],
            "frame_ids": [str(i + 1) for i in range(n)], "notes": notes}


def classify(pages: list[int], words: list[list[str]] | None,
             xobjects: list | None = None, hashes: list | None = None) -> tuple[str, list[str]]:
    """Kind of one group ('single', 'text reveal' or 'figure build') and the
    change at each step. words/xobjects/hashes are indexed by page - 1."""
    if len(pages) == 1:
        return "single", []
    steps = []
    for a, b in zip(pages, pages[1:]):
        wa, wb = (words[a - 1], words[b - 1]) if words else (None, None)
        xa = xobjects[a - 1] if xobjects else None
        xb = xobjects[b - 1] if xobjects else None
        ha = hashes[a - 1] if hashes else None
        hb = hashes[b - 1] if hashes else None
        if xa is not None and xb is not None and xa != xb:
            steps.append("picture changed")
        elif wa is None:
            steps.append("unknown (no text)")
        elif wa == wb:
            if ha and hb:
                steps.append("same page" if ha == hb else "drawing changed")
            else:
                steps.append("same text (view the pages)")
        elif len(wb) > len(wa) and _contains(wa, wb):
            steps.append("text added")
        else:
            steps.append("text replaced")
    reveal = all(s in ("text added", "same page") for s in steps) and "text added" in steps
    return ("text reveal" if reveal else "figure build"), steps


# ----------------------------------------------------------------- equations

def likely_equation(line: str) -> bool:
    """Heuristic: non-ASCII math (operators, Greek, math italics), or a run of
    one-character tokens (pdftotext splits sub- and superscripts off) on a
    line that does not look like code."""
    s = line.strip()
    if not s:
        return False
    strong = sum(1 for ch in s if ord(ch) > 127 and (
        unicodedata.category(ch) == "Sm" or "\u0370" <= ch <= "\u03ff"
        or "\u2200" <= ch <= "\u22ff" or "\U0001d400" <= ch <= "\U0001d7ff"))
    toks = s.lstrip("•◦▪‣–-*· ").split() or s.split()
    single = sum(1 for t in toks if len(t) == 1 and not t.isdigit() and t not in "aAI")
    ratio = single / len(toks)
    if strong:
        return strong >= 2 or len(toks) <= 2 or ratio >= 0.3
    code = re.search(r"[;{}#]|<<|>>|//|::|\w\(", s) is not None
    return not code and len(toks) >= 4 and ratio >= 0.5


# ------------------------------------------------------------------- render

def _png_rgb(path: Path, width: int, height: int, rows) -> None:
    """Write 8-bit RGB rows (bytes of width*3) as a PNG (standard library)."""
    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def _count_targets(outdir: Path, npages: int | None) -> int:
    """Number of outdir/page-001.png .. page-NNN.png that exist (NNN =
    npages); without npages, the length of the unbroken run from 001."""
    if npages:
        return sum((outdir / f"page-{i:03d}.png").is_file() for i in range(1, npages + 1))
    made = 0
    while (outdir / f"page-{made + 1:03d}.png").is_file():
        made += 1
    return made


def render_pages(src: Path, outdir: Path, dpi: int, npages: int | None = None) -> tuple[int, str]:
    """Render every page to outdir/page-NNN.png: pdftoppm, else pypdfium2.
    Older page-*.png files in outdir are deleted first, so a second run
    does not count stale renders. Returns (count, tool); (0, '') when
    neither is present."""
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("page-*.png"):
        if old.is_file():
            old.unlink()
    if shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(src), str(outdir / "page")],
                       check=False, capture_output=True)
        for p in outdir.glob("page-*.png"):
            m = re.fullmatch(r"page-(\d+)\.png", p.name)
            if m:
                target = outdir / f"page-{int(m.group(1)):03d}.png"
                if target != p:
                    p.replace(target)
        made = _count_targets(outdir, npages)
        if made:
            return made, "pdftoppm"
    try:
        import pypdfium2 as pdfium  # type: ignore
    except ImportError:
        return 0, ""
    doc = pdfium.PdfDocument(str(src))
    for i in range(len(doc)):
        bitmap = doc[i].render(scale=dpi / 72)
        target = outdir / f"page-{i + 1:03d}.png"
        try:
            bitmap.to_pil().save(target)
            continue
        except Exception:               # no Pillow: write the PNG ourselves
            pass
        w, h, stride = bitmap.width, bitmap.height, bitmap.stride
        buf = bytes(bitmap.buffer)
        mode = getattr(bitmap, "mode", "BGRA")
        n = {"BGR": 3, "BGRA": 4, "BGRX": 4, "L": 1}.get(mode, 4)
        rows = []
        for y in range(h):
            r = buf[y * stride:y * stride + w * n]
            rgb = bytearray(w * 3)
            if n == 1:
                rgb[0::3] = rgb[1::3] = rgb[2::3] = r
            else:
                rgb[0::3], rgb[1::3], rgb[2::3] = r[2::n], r[1::n], r[0::n]
            rows.append(rgb)
        _png_rgb(target, w, h, rows)
    return _count_targets(outdir, npages or len(doc)), "pypdfium2"


# ---------------------------------------------------------------------- main

def _page_range(pages: list[int]) -> str:
    return f"page {pages[0]}" if len(pages) == 1 else f"pages {pages[0]}-{pages[-1]}"


def extract(src: Path, workdir: Path, pages_png: bool = True, dpi: int = 144) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    layout, tool = page_texts(src, layout=True)
    raw, _ = page_texts(src, layout=False) if tool == "pdftotext" else (layout, tool)
    struct_info = read_pdf_structure(src, len(layout) if layout else None)
    n = len(layout) if layout else (struct_info["npages"] or 0)
    if raw is not None and len(raw) != n:
        raw = None
    labels = struct_info["labels"]

    images = {"tool": "", "count": 0, "dpi": dpi, "dir": "pages"}
    hashes = None
    if pages_png:
        images["count"], images["tool"] = render_pages(src, workdir / "pages", dpi, n or None)
        if images["count"]:
            hashes = []
            for i in range(n):
                p = workdir / "pages" / f"page-{i + 1:03d}.png"
                hashes.append(hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else None)

    grouping = group_pages(raw, labels, n)
    chrome = chrome_lines(raw) if raw else set()
    words = [content_words(t, chrome) for t in raw] if raw else None
    xobjects = struct_info["xobjects"] if struct_info["xobjects"] and len(struct_info["xobjects"]) == n else None
    pictures = _pdf_pictures(src)

    frames = []
    for gi, (pages, fid) in enumerate(zip(grouping["groups"], grouping["frame_ids"]), start=1):
        kind, steps = classify(pages, words, xobjects, hashes)
        slides = [pages[-1]] if kind == "text reveal" else list(pages)
        frames.append({"frame": gi, "label": fid, "pages": pages, "kind": kind,
                       "steps": steps, "slides_from_pages": slides})
    summary = {
        "pages": n, "frames": len(frames),
        "single": sum(f["kind"] == "single" for f in frames),
        "text_reveals": sum(f["kind"] == "text reveal" for f in frames),
        "figure_builds": sum(f["kind"] == "figure build" for f in frames),
        "suggested_slides": sum(len(f["slides_from_pages"]) for f in frames),
    }
    result = {
        "source": src.name, "text_tool": tool or None, "signal": grouping["signal"],
        "labels_read_with": struct_info["labels_how"] or None,
        "notes": struct_info["notes"] + grouping["notes"] + (
            ["Text came from pypdf, which also returns text hidden by overlays, so text reveals "
             "can look like figure builds; view the pages of each build."]
            if tool == "pypdf" and summary["figure_builds"] else []),
        "summary": summary,
        "page_images": dict(images, count=images["count"]) if images["count"] else None,
        "frames": frames, "labels": labels,
    }
    (workdir / "frames.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    image_counts = struct_info["image_counts"]
    if not image_counts or len(image_counts) != n:
        image_counts = None
    _write_outline(workdir, src, result, layout, pictures, pages_png, image_counts)
    return result


def _write_outline(workdir: Path, src: Path, res: dict, layout, pictures, pages_png: bool,
                   image_counts: list | None = None):
    s = res["summary"]
    L = [f"# Source: {src.name} (PDF, {s['pages']} pages)", ""]
    L.append(f"Frames: {s['pages']} pages -> {s['frames']} frames -> about "
             f"{s['suggested_slides']} slides ({s['text_reveals']} text reveal(s) merged into "
             f"their last page, {s['figure_builds']} figure build(s) kept one slide per page, "
             f"{s['single']} single page(s)). Signal: {res['signal']}.")
    L += [""] + [f"- {note}" for note in res["notes"]] + [""]
    if res["signal"] == "none":
        L += ["No frame grouping: convert one slide per page, and say so in the hand-over.", ""]
    merged = [f"{_page_range(f['pages'])} -> page {f['pages'][-1]}"
              for f in res["frames"] if f["kind"] == "text reveal"]
    if merged:
        L += ["Merged reveals: " + "; ".join(merged) + ".", ""]
    img = res["page_images"]
    if img:
        L += [f"Page images ({img['count']}, {img['dpi']} dpi, {img['tool']}): pages/page-NNN.png. "
              f"Crop a figure from the PDF itself, sharper than these renders: "
              f"python3 crop_figure.py --pdf {src.name} --page N --dpi 300 "
              f"--box x,y,w,h -o images/NAME.png (if that fails, give the page PNG "
              f"in place of --pdf and --page).", ""]
    elif pages_png:
        L += ["Page images: no renderer here (pdftoppm or pypdfium2); figures become "
              "placeholders unless you can read the PDF pages directly.", ""]
    else:
        L += ["Page images: not rendered (run again without --no-pages-png to crop figures).", ""]
    if pictures:
        L += [f"{sum(pictures.values())} picture(s) on {len(pictures)} page(s) are not in this "
              f"text (diagrams, or code and formulas shown as images). View those pages "
              f"directly; they are flagged below.", ""]
    if layout is None:
        L += ["No PDF text extractor here (pdftotext or pypdf). Read the PDF directly; "
              "cite pages as 'p. N'.", ""]
        for f in res["frames"]:
            m = len(f["pages"])
            for step, p in enumerate(f["pages"], start=1):
                L += [f"## Page {p} (frame {f['frame']}, step {step} of {m}, {f['kind']})", "",
                      "(no text: view the page)"]
                if pictures:
                    L.append(f"Pictures: {pictures.get(p, 0)} (pdfimages)")
                elif image_counts and image_counts[p - 1] is not None:
                    L.append(f"Pictures: {image_counts[p - 1]} (image XObjects drawn on the page)")
                L.append("")
        (workdir / "outline.md").write_text("\n".join(L).rstrip() + "\n", encoding="utf-8")
        return
    chrome = chrome_lines(layout)
    shown = sorted(c for c in chrome if not re.fullmatch(r"[.\s\u00b7\u2022]+", c))
    if shown:
        L += ["Repeated on most pages (left out below; #/# is a page or frame counter):", ""]
        L += [f"> {c}" for c in shown] + [""]
    L += ["Lines ending in [math?] look like equations: retype them as LaTeX from the page image.", ""]
    for f in res["frames"]:
        for step, p in enumerate(f["pages"], start=1):
            where = f"frame {f['frame']}"
            if len(f["pages"]) > 1:
                where += f", step {step} of {len(f['pages'])}, {f['kind']} {_page_range(f['pages'])}"
            flag = (f" [{pictures[p]} picture(s) not in the text: view the page]"
                    if p in pictures else "")
            L += [f"## Page {p} ({where}){flag}", ""]
            if f["kind"] == "text reveal" and p != f["pages"][-1]:
                L += [f"(reveal step: its text is part of page {f['pages'][-1]})", ""]
                continue
            lines = [ln.rstrip() for ln in layout[p - 1].split("\n") if not _is_chrome(ln, chrome)]
            body = "\n".join(ln + ("   [math?]" if likely_equation(ln) else "") for ln in lines).strip("\n")
            L += [body or "(no text layer: a scanned page or a figure)", ""]
    if sum(len(p.strip()) for p in layout) < 40 * max(1, len(layout)):
        L += ["Note: little text was found; the PDF may be scanned. Read it directly.", ""]
    (workdir / "outline.md").write_text("\n".join(L).rstrip() + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("-o", "--workdir", type=Path, required=True,
                    help="folder for outline.md, frames.json and pages/")
    ap.add_argument("--no-pages-png", dest="pages_png", action="store_false",
                    help="do not render the pages to pages/page-NNN.png (rendered by default "
                         "with pdftoppm or pypdfium2)")
    ap.add_argument("--pages-png", dest="pages_png_alias", action="store_true",
                    help="accepted for compatibility; pages are rendered by default")
    ap.add_argument("--dpi", type=int, default=144, help="page image resolution (default: 144)")
    a = ap.parse_args(argv)
    if not a.pdf.is_file():
        ap.error(f"no such file: {a.pdf}")
    res = extract(a.pdf, a.workdir, a.pages_png, a.dpi)
    s = res["summary"]
    print(f"{a.pdf.name}: {s['pages']} pages, {s['frames']} frames ({res['signal']}), "
          f"{s['text_reveals']} text reveal(s), {s['figure_builds']} figure build(s), "
          f"about {s['suggested_slides']} slides")
    if a.pages_png:
        img = res["page_images"]
        print(f"page images: {img['count']} ({img['tool']})" if img else
              "page images: none (no pdftoppm or pypdfium2)")
    for note in res["notes"]:
        print("note:", note)
    print(f"Wrote {a.workdir / 'outline.md'} and {a.workdir / 'frames.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
