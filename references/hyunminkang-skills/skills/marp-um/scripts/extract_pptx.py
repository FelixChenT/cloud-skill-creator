#!/usr/bin/env python3
"""Extract a PowerPoint deck (.pptx) into an outline, its pictures and a JSON
summary for conversion to Marp.

Usage:
  python3 extract_pptx.py deck.pptx -o WORKDIR

Writes:
  WORKDIR/outline.md    per slide: title, body text in reading order
                        (bullets with their levels), tables as Markdown,
                        speaker notes, and the pictures with their alt text
  WORKDIR/slides.json   the same as data, plus the slide size
  WORKDIR/media/        the pictures, named slideNNN-K.ext by the slide they
                        appear on

Reading order: the title first, then the shapes from top to bottom and, on
one row, left to right (placeholders without their own position take it
from the slide layout or master). Charts, SmartArt and equations are noted;
view them in a PDF export of the deck.

Standard library only (zipfile + xml.etree). Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET

# ---------------------------------------------------------------------------
# Copied from canvas-quizbank's scripts/extract_material.py. Keep identical:
# tests/test_marp_um_convert.py compares the source of these names.

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
R_ID = f"{{{NS['r']}}}id"
R_EMBED = f"{{{NS['r']}}}embed"


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _rels(zf: zipfile.ZipFile, part: str) -> dict[str, tuple[str, str]]:
    """rId -> (type suffix, absolute part name) for an OOXML part."""
    p = PurePosixPath(part)
    rel_path = str(p.parent / "_rels" / (p.name + ".rels"))
    if rel_path not in zf.namelist():
        return {}
    out = {}
    for rel in ET.fromstring(zf.read(rel_path)):
        target = rel.get("Target", "")
        if rel.get("TargetMode") == "External":
            continue
        full = PurePosixPath(p.parent, target)
        parts = []
        for seg in full.parts:
            if seg == "..":
                parts.pop()
            elif seg != ".":
                parts.append(seg)
        out[rel.get("Id")] = (rel.get("Type", "").rsplit("/", 1)[-1], "/".join(parts))
    return out


def _para_text(p) -> str:
    bits = []
    for el in p.iter():
        name = local(el.tag)
        if name == "t" and el.text:
            bits.append(el.text)
        elif name == "br":
            bits.append("\n")
        elif name == "tab":
            bits.append("\t")
    return "".join(bits).strip()

# ---------------------------------------------------------------------------

A, P = f"{{{NS['a']}}}", f"{{{NS['p']}}}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
EMU_PER_INCH = 914400
SKIP_PH = ("sldNum", "dt", "ftr", "hdr")
TITLE_PH = ("title", "ctrTitle")
WEB_IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")


def _xfrm(el) -> tuple[int, int, int, int] | None:
    """(x, y, cx, cy) in EMU of a shape, picture, frame or group."""
    for path in ("p:spPr/a:xfrm", "p:xfrm", "p:grpSpPr/a:xfrm"):
        x = el.find(path, NS)
        if x is not None:
            off, ext = x.find("a:off", NS), x.find("a:ext", NS)
            if off is not None:
                return (int(off.get("x", 0)), int(off.get("y", 0)),
                        int(ext.get("cx", 0)) if ext is not None else 0,
                        int(ext.get("cy", 0)) if ext is not None else 0)
    return None


def _ph(el) -> tuple[str, str] | None:
    """(type, idx) of a placeholder shape, or None."""
    ph = el.find("./*/p:nvPr/p:ph", NS)
    if ph is None:
        return None
    return ph.get("type", "body" if ph.get("idx") else "obj"), ph.get("idx", "")


def _placeholder_positions(zf: zipfile.ZipFile, part: str) -> dict:
    """{('type', t) or ('idx', i): (x, y, cx, cy)} from a layout or master."""
    out: dict = {}
    if part not in zf.namelist():
        return out
    root = ET.fromstring(zf.read(part))
    for sp in root.iter(f"{P}sp"):
        ph, pos = _ph(sp), _xfrm(sp)
        if ph and pos:
            out.setdefault(("type", ph[0]), pos)
            if ph[1]:
                out.setdefault(("idx", ph[1]), pos)
    return out


def _inherited(ph: tuple[str, str], maps: list[dict]):
    kinds = [ph[0]] + (["title", "ctrTitle"] if ph[0] in TITLE_PH else [])
    if ph[0] in ("obj", "body"):
        kinds += ["body", "obj"]
    for m in maps:
        if ph[1] and ("idx", ph[1]) in m:
            return m[("idx", ph[1])]
        for k in kinds:
            if ("type", k) in m:
                return m[("type", k)]
    return None


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def table_markdown(tbl) -> str:
    rows = [[_md_cell(" ".join(_para_text(p) for p in tc.findall(".//a:p", NS) if _para_text(p)))
             for tc in tr.findall("a:tc", NS)] for tr in tbl.findall("a:tr", NS)]
    rows = [r for r in rows if r]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def _paragraphs(sp, bulleted: bool) -> list[dict]:
    out = []
    for p in sp.findall("p:txBody/a:p", NS):
        text = _para_text(p)
        if not text:
            continue
        ppr = p.find("a:pPr", NS)
        lvl = int(ppr.get("lvl", "0")) if ppr is not None else 0
        bullet = bulleted
        numbered = False
        if ppr is not None:
            if ppr.find("a:buNone", NS) is not None:
                bullet = False
            elif ppr.find("a:buAutoNum", NS) is not None:
                bullet, numbered = True, True
            elif ppr.find("a:buChar", NS) is not None:
                bullet = True
        math = p.find(".//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath") is not None
        out.append({"level": lvl, "text": text.replace("\n", " "), "bullet": bullet,
                    "numbered": numbered, "math": math})
    return out


class Slide:
    def __init__(self, n: int):
        self.n = n
        self.title = ""
        self.items: list[tuple[tuple[int, int], str, object]] = []   # (pos, kind, data)
        self.images: list[dict] = []
        self.notes: list[str] = []
        self.hidden = False
        self.layout = ""
        self.flags: list[str] = []


def _walk(container, slide: Slide, maps: list[dict], zf, rels: dict, media: Path,
          workdir: Path):
    """Collect text, tables, pictures and object markers with their (y, x).
    Group members keep their own offsets (exact unless the group is scaled)."""
    for el in container:
        tag = local(el.tag)
        if el.tag == f"{MC}AlternateContent":
            choice = el.find(f"{MC}Choice")
            if choice is not None:
                _walk(choice, slide, maps, zf, rels, media, workdir)
            continue
        pos = _xfrm(el)
        ph = _ph(el)
        if pos is None and ph:
            pos = _inherited(ph, maps)
        xy = (pos[1], pos[0]) if pos else (0, 0)
        if tag == "grpSp":
            _walk(el, slide, maps, zf, rels, media, workdir)
        elif tag == "sp":
            if ph and ph[0] in SKIP_PH:
                continue
            if ph and ph[0] in TITLE_PH and not slide.title:
                slide.title = " ".join(_para_text(p) for p in el.findall("p:txBody/a:p", NS)
                                       if _para_text(p)).replace("\n", " ")
                continue
            paras = _paragraphs(el, bulleted=bool(ph) and ph[0] in ("body", "obj"))
            if paras:
                slide.items.append((xy, "text", paras))
            fill = el.find("p:spPr/a:blipFill/a:blip", NS)
            if fill is not None:
                _picture(el, fill, xy, pos, slide, zf, rels, media, workdir)
        elif tag == "pic":
            blip = el.find("p:blipFill/a:blip", NS)
            if blip is not None:
                _picture(el, blip, xy, pos, slide, zf, rels, media, workdir)
            if el.find(".//p:nvPr/a:videoFile", NS) is not None or el.find(".//p:nvPr/a:audioFile", NS) is not None:
                slide.flags.append("audio or video")
        elif tag == "graphicFrame":
            data = el.find("a:graphic/a:graphicData", NS)
            uri = data.get("uri", "") if data is not None else ""
            tbl = data.find("a:tbl", NS) if data is not None else None
            if tbl is not None:
                md = table_markdown(tbl)
                if md:
                    slide.items.append((xy, "table", md))
            elif uri.endswith("/chart"):
                slide.items.append((xy, "note", "[chart: view the slide in a PDF export]"))
                slide.flags.append("chart")
            elif uri.endswith("/diagram"):
                slide.items.append((xy, "note", "[SmartArt diagram: view the slide in a PDF export]"))
                slide.flags.append("SmartArt")
            elif data is not None:
                slide.items.append((xy, "note", "[embedded object: view the slide in a PDF export]"))
                slide.flags.append("embedded object")


def _picture(el, blip, xy, pos, slide: Slide, zf, rels, media: Path, workdir: Path):
    rid = blip.get(R_EMBED)
    if rid not in rels or rels[rid][1] not in zf.namelist():
        return
    target = rels[rid][1]
    c = el.find("./*/p:cNvPr", NS)
    alt = (c.get("descr") or "").strip() if c is not None else ""
    name = c.get("name", "") if c is not None else ""
    ext = PurePosixPath(target).suffix.lower() or ".bin"
    k = len(slide.images) + 1
    media.mkdir(parents=True, exist_ok=True)
    fname = f"slide{slide.n:03d}-{k}{ext}"
    (media / fname).write_bytes(zf.read(target))
    info = {"file": (media / fname).relative_to(workdir).as_posix(), "alt": alt, "name": name,
            "source_part": target, "web_format": ext in WEB_IMAGES}
    if pos:
        info["box_emu"] = list(pos)
    slide.images.append(info)
    slide.items.append((xy, "image", info))


def _reading_order(items: list, row_tol: int) -> list:
    items = sorted(items, key=lambda it: it[0])
    rows: list[list] = []
    for it in items:
        if rows and it[0][0] - rows[-1][0][0][0] <= row_tol:
            rows[-1].append(it)
        else:
            rows.append([it])
    return [it for row in rows for it in sorted(row, key=lambda it: it[0][1])]


def extract(src: Path, workdir: Path) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    media = workdir / "media"
    zf = zipfile.ZipFile(src)
    pres = ET.fromstring(zf.read("ppt/presentation.xml"))
    prels = _rels(zf, "ppt/presentation.xml")
    parts = [prels[s.get(R_ID)][1] for s in pres.iter(f"{P}sldId") if s.get(R_ID) in prels]
    sz = pres.find("p:sldSz", NS)
    cx, cy = (int(sz.get("cx")), int(sz.get("cy"))) if sz is not None else (12192000, 6858000)
    size = {"cx_emu": cx, "cy_emu": cy, "inches": [round(cx / EMU_PER_INCH, 2), round(cy / EMU_PER_INCH, 2)],
            "aspect": _aspect(cx, cy)}
    slides = []
    for n, part in enumerate(parts, start=1):
        root = ET.fromstring(zf.read(part))
        srels = _rels(zf, part)
        s = Slide(n)
        s.hidden = root.get("show") == "0"
        maps = []
        layout = next((t for k, t in srels.values() if k == "slideLayout"), None)
        if layout:
            lroot = ET.fromstring(zf.read(layout)) if layout in zf.namelist() else None
            cs = lroot.find("p:cSld", NS) if lroot is not None else None
            s.layout = cs.get("name", "") if cs is not None else ""
            maps.append(_placeholder_positions(zf, layout))
            master = next((t for k, t in _rels(zf, layout).values() if k == "slideMaster"), None)
            if master:
                maps.append(_placeholder_positions(zf, master))
        tree = root.find("p:cSld/p:spTree", NS)
        if tree is not None:
            _walk(tree, s, maps, zf, srels, media, workdir)
        s.items = _reading_order(s.items, row_tol=cy // 40)
        notes = [t for k, t in srels.values() if k == "notesSlide"]
        if notes and notes[0] in zf.namelist():
            nroot = ET.fromstring(zf.read(notes[0]))
            for sp in nroot.iter(f"{P}sp"):
                ph = sp.find(".//p:nvPr/p:ph", NS)
                if ph is not None and ph.get("type") in ("sldNum", "sldImg", "hdr", "ftr", "dt"):
                    continue
                s.notes += [_para_text(p) for p in sp.findall(".//a:p", NS) if _para_text(p)]
        slides.append(s)
    data = {"source": src.name, "slide_size": size, "slides": [_slide_json(s) for s in slides]}
    (workdir / "slides.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    (workdir / "outline.md").write_text(_outline(src, size, slides), encoding="utf-8")
    return data


def _aspect(cx: int, cy: int) -> str:
    for name, r in (("16:9", 16 / 9), ("4:3", 4 / 3), ("16:10", 16 / 10)):
        if abs(cx / cy - r) < 0.01:
            return name
    return f"{cx / cy:.3f}:1"


def _slide_json(s: Slide) -> dict:
    body, tables, notes_inline = [], [], []
    for _, kind, d in s.items:
        if kind == "text":
            body += [{"level": p["level"], "text": p["text"], "bullet": p["bullet"],
                      "numbered": p["numbered"], "math": p["math"]} for p in d]
        elif kind == "table":
            tables.append(d)
        elif kind == "note":
            notes_inline.append(d)
    return {"slide": s.n, "title": s.title, "hidden": s.hidden, "layout": s.layout,
            "body": body, "tables": tables, "objects": notes_inline, "notes": "\n".join(s.notes),
            "images": s.images, "flags": sorted(set(s.flags))}


def _outline(src: Path, size: dict, slides: list[Slide]) -> str:
    w, h = size["inches"]
    L = [f"# Source: {src.name} (PowerPoint, {len(slides)} slides, {w} x {h} in, {size['aspect']})", ""]
    n_img = sum(len(s.images) for s in slides)
    no_alt = sum(1 for s in slides for i in s.images if not i["alt"])
    if n_img:
        L += [f"{n_img} picture(s) saved in media/ ({no_alt} without alt text: write it).", ""]
    odd = sorted({PurePosixPath(i["file"]).suffix for s in slides for i in s.images if not i["web_format"]})
    if odd:
        L += [f"Pictures in {', '.join(odd)} do not show in browsers: crop those figures "
              f"from a PDF export of the deck instead.", ""]
    for s in slides:
        L += [f"## Slide {s.n}{' — ' + s.title if s.title else ''}{' (hidden)' if s.hidden else ''}", ""]
        body = []
        for _, kind, d in s.items:
            if kind == "text":
                for p in d:
                    mark = "1. " if p["numbered"] else ("- " if p["bullet"] else "")
                    body.append("  " * p["level"] + mark + p["text"] + ("   [math?]" if p["math"] else ""))
            elif kind == "table":
                body += ["", d, ""]
            elif kind == "note":
                body.append(d)
            elif kind == "image":
                alt = f'alt: "{d["alt"]}"' if d["alt"] else "no alt text"
                body.append(f"[picture: {d['file']} ({alt})]")
        L += ["\n".join(body).strip() or "(no text)", ""]
        if s.notes:
            L += ["Notes:", *("> " + t for t in s.notes), ""]
    return "\n".join(L).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pptx", type=Path)
    ap.add_argument("-o", "--workdir", type=Path, required=True,
                    help="folder for outline.md, slides.json and media/")
    a = ap.parse_args(argv)
    if not a.pptx.is_file():
        ap.error(f"no such file: {a.pptx}")
    try:
        data = extract(a.pptx, a.workdir)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        print(f"error: could not read {a.pptx} as .pptx ({exc}). Old .ppt files: save as "
              f".pptx or export a PDF first.", file=sys.stderr)
        return 1
    n_img = sum(len(s["images"]) for s in data["slides"])
    print(f"{a.pptx.name}: {len(data['slides'])} slides ({data['slide_size']['aspect']}), "
          f"{n_img} picture(s)")
    print(f"Wrote {a.workdir / 'outline.md'} and {a.workdir / 'slides.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
