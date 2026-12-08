#!/usr/bin/env python3
"""Crop a figure out of a slide page for a converted deck.

Usage:
  python3 crop_figure.py --pdf deck.pdf --page N [--dpi 144] --box x,y,w,h -o out.png
  python3 crop_figure.py --pdf deck.pdf --page N --native --box x,y,w,h -o out.png
  python3 crop_figure.py page.png --box x,y,w,h -o out.png
  options: [--px] [--max-width 1600] [--jpeg]

--box is the region's left, top, width and height as fractions (0-1) of the
page, or in pixels with --px (pixels of the page image, or of a render at
--dpi with --pdf). The crop is scaled down to at most --max-width pixels
wide (default 1600: sharp at the size a figure fills on a 1280 px slide,
and small enough that a figure-heavy deck stays a few MB per HTML file). --jpeg writes a JPEG
(quality 85) for photographs and screenshots; keep PNG for plots, diagrams
and text.

How it crops, first that works:
  1. --pdf/--page with pdftoppm (Poppler): renders only the region, at a
     lower resolution when that keeps the crop within --max-width;
  2. the page PNG (or a pypdfium2 render of --pdf/--page) with Pillow;
  3. otherwise it stops and says what is missing.

--native (with --pdf and --page) takes a raster figure (a photo, a
screenshot, a pasted table) at the resolution stored in the PDF instead of
rendering it: pdfimages -png (Poppler) extracts the page's images, and the
one that best matches --box is kept: the largest overlap with the box, from
the image positions pdftohtml -xml reports (without them, the largest
image). An image drawn stretched is resized to its shape on the page, one
that reaches well past the box is cut to the box, and one wider than
--max-width is scaled down (these three need Pillow). It falls back to the
normal crop, and says why, when the figure is vector (no raster image
covers most of the box), pdfimages is missing, or Pillow is needed and
missing. The summary line says which was used.

Standard library + optional tools. Python 3.9+.
"""
from __future__ import annotations

import argparse
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

class CropError(Exception):
    pass


class NativeUnavailable(Exception):
    """--native cannot take the figure from the PDF's images: the normal crop is used."""


# --native: the share of the box a raster image must cover to count as the
# figure (a crop box carries a margin of about 0.05 of the page around it);
# below it the figure is taken to be vector.
NATIVE_MIN_COVER = 0.4
# an image of which the box holds less than this share is cut to the box
NATIVE_KEEP_WHOLE = 0.85
# drawn shape vs stored shape: resized above ASPECT_TOLERANCE, refused above
# ASPECT_REFUSE (rotated or flipped images, which pdfimages stores unturned)
ASPECT_TOLERANCE = 0.02
ASPECT_REFUSE = 0.35
LIST_ROW = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\S+)\s+(\d+)\s+(\d+)\s+\S+\s+\d+\s+\d+\s+(\S+)"
                      r"\s+\S+\s+\d+\s+\d+\s+(\d+)\s+(\d+)")
XML_PAGE = re.compile(r'<page\b[^>]*\sheight="([\d.]+)"[^>]*\swidth="([\d.]+)"')
XML_IMAGE = re.compile(r'<image\b[^>]*\stop="(-?[\d.]+)"[^>]*\sleft="(-?[\d.]+)"[^>]*'
                       r'\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"')


def parse_box(text: str, px: bool = False) -> tuple[float, float, float, float]:
    """'x,y,w,h' -> four numbers. Fractions must lie in 0-1 with the box
    inside the page; pixels must be whole and non-negative. Width and height
    must be positive."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 4:
        raise CropError(f"--box needs four numbers x,y,w,h; got {text!r}")
    try:
        x, y, w, h = (float(p) for p in parts)
    except ValueError:
        raise CropError(f"--box needs numbers; got {text!r}") from None
    if w <= 0 or h <= 0:
        raise CropError("--box width and height must be positive")
    if px:
        if any(v < 0 or v != int(v) for v in (x, y, w, h)):
            raise CropError("--box in pixels (--px) needs whole non-negative numbers")
        return x, y, w, h
    if any(v < 0 or v > 1 for v in (x, y, w, h)) or x + w > 1 + 1e-9 or y + h > 1 + 1e-9:
        raise CropError("--box fractions must lie in 0-1 and the box must fit on the page "
                        "(use --px for pixels)")
    return x, y, w, h


def box_pixels(box, px: bool, width: int, height: int) -> tuple[int, int, int, int]:
    """Box in pixels of a width x height image, clipped to the image."""
    x, y, w, h = box
    if not px:
        x, y, w, h = x * width, y * height, w * width, h * height
    x0, y0 = max(0, int(round(x))), max(0, int(round(y)))
    x1, y1 = min(width, int(round(x + w))), min(height, int(round(y + h)))
    if x1 <= x0 or y1 <= y0:
        raise CropError(f"--box lies outside the {width} x {height} page")
    return x0, y0, x1 - x0, y1 - y0


def pdftoppm_plan(box, px: bool, page_pt: tuple[float, float], dpi: float,
                  max_width: int) -> tuple[float, tuple[int, int, int, int]]:
    """(resolution, (x, y, w, h)) for pdftoppm -r -x -y -W -H. Pixel boxes
    refer to a render at dpi; the resolution drops when the crop would be
    wider than max_width."""
    def at(r: float):
        size = (int(round(page_pt[0] * r / 72)), int(round(page_pt[1] * r / 72)))
        b = tuple(v * r / dpi for v in box) if px else box
        return box_pixels(b, px, *size)

    r = float(dpi)
    x, y, w, h = at(r)
    while w > max_width and r > 1:
        r = round(r * max_width / w * 0.999, 3)
        x, y, w, h = at(r)
    return r, (x, y, w, h)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise CropError(f"{path} is not a PNG")
    return struct.unpack(">II", data[16:24])


def pdf_page_size(pdf: Path, page: int) -> tuple[float, float]:
    """Page size in points as rendered (rotation applied), from pdfinfo, or
    from a 72-dpi pdftoppm render when pdfinfo is missing."""
    if shutil.which("pdfinfo"):
        r = subprocess.run(["pdfinfo", "-f", str(page), "-l", str(page), str(pdf)],
                           capture_output=True, text=True)
        size = re.search(rf"Page\s+{page} size:\s*([\d.]+) x ([\d.]+)", r.stdout)
        rot = re.search(rf"Page\s+{page} rot:\s*(\d+)", r.stdout)
        if size:
            w, h = float(size.group(1)), float(size.group(2))
            return (h, w) if rot and int(rot.group(1)) % 180 == 90 else (w, h)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "p"
        subprocess.run(["pdftoppm", "-r", "72", "-f", str(page), "-l", str(page), "-png",
                        "-singlefile", str(pdf), str(base)], capture_output=True)
        if not base.with_suffix(".png").exists():
            raise CropError(f"pdftoppm could not render page {page} of {pdf}")
        return png_size(base.with_suffix(".png"))


def crop_with_pdftoppm(pdf: Path, page: int, dpi: int, box, px: bool, out: Path,
                       max_width: int, jpeg: bool) -> str:
    r, (x, y, w, h) = pdftoppm_plan(box, px, pdf_page_size(pdf, page), dpi, max_width)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "crop"
        cmd = ["pdftoppm", "-f", str(page), "-l", str(page), "-r", f"{r:g}",
               "-x", str(x), "-y", str(y), "-W", str(w), "-H", str(h), "-singlefile"]
        cmd += ["-jpeg", "-jpegopt", "quality=85"] if jpeg else ["-png"]
        res = subprocess.run(cmd + [str(pdf), str(base)], capture_output=True, text=True)
        made = base.with_suffix(".jpg" if jpeg else ".png")
        if res.returncode or not made.exists():
            raise CropError(f"pdftoppm failed: {res.stderr.strip() or 'no output'}")
        shutil.move(str(made), str(out))
    return f"{w} x {h} px, pdftoppm at {r:g} dpi"


def crop_with_pillow(image, box, px: bool, out: Path, max_width: int, jpeg: bool,
                     how: str) -> str:
    from PIL import Image  # type: ignore
    x, y, w, h = box_pixels(box, px, *image.size)
    img = image.crop((x, y, x + w, y + h))
    if img.width > max_width:
        img = img.resize((max_width, max(1, round(img.height * max_width / img.width))),
                         Image.LANCZOS)
    if jpeg:
        img.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    else:
        img.save(out, "PNG", optimize=True)
    return f"{img.width} x {img.height} px, {how}"


def crop(page_png: Path | None, box, px: bool, out: Path, max_width: int = 1600,
         jpeg: bool = False, pdf: Path | None = None, page: int | None = None,
         dpi: int = 144) -> str:
    """Crop with the first method that works; return a one-line summary."""
    if pdf is not None and shutil.which("pdftoppm"):
        return crop_with_pdftoppm(pdf, page, dpi, box, px, out, max_width, jpeg)
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        Image = None
    if Image is not None and page_png is not None:
        with Image.open(page_png) as im:
            return crop_with_pillow(im, box, px, out, max_width, jpeg, "Pillow")
    if Image is not None and pdf is not None:
        try:
            import pypdfium2 as pdfium  # type: ignore
        except ImportError:
            pdfium = None
        if pdfium is not None:
            im = pdfium.PdfDocument(str(pdf))[page - 1].render(scale=dpi / 72).to_pil()
            return crop_with_pillow(im, box, px, out, max_width, jpeg, f"pypdfium2 at {dpi} dpi")
    missing = []
    if pdf is None:
        missing.append("pass --pdf deck.pdf --page N to crop with pdftoppm (Poppler)")
    else:
        missing.append("pdftoppm (Poppler) is not installed")
    if Image is None:
        missing.append("Pillow is not installed (pip install Pillow)")
    elif page_png is None:
        missing.append("give the page PNG, or install pypdfium2 to render --pdf")
    raise CropError("cannot crop here: " + "; ".join(missing) + ". Use a placeholder for "
                    "this figure and list it in the hand-over.")


def page_images(pdf: Path, page: int) -> list[dict]:
    """The page's raster images as pdfimages -list reports them (masks left
    out): {"num", "width", "height", "enc", "xppi", "yppi"}."""
    r = subprocess.run(["pdfimages", "-list", "-f", str(page), "-l", str(page), str(pdf)],
                       capture_output=True, text=True)
    if r.returncode:
        raise NativeUnavailable(f"pdfimages failed: {r.stderr.strip() or 'no output'}")
    found = []
    for line in r.stdout.splitlines():
        m = LIST_ROW.match(line)
        if m and m.group(3) == "image":
            found.append({"num": int(m.group(2)), "width": int(m.group(4)),
                          "height": int(m.group(5)), "enc": m.group(6),
                          "xppi": int(m.group(7)), "yppi": int(m.group(8))})
    return found


def image_positions(pdf: Path, page: int) -> list[tuple[float, float, float, float]] | None:
    """Each drawn image's (x, y, w, h) as fractions of the page, in drawing
    order, from pdftohtml -xml; None when pdftohtml is missing or fails."""
    if not shutil.which("pdftohtml"):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["pdftohtml", "-xml", "-q", "-f", str(page), "-l", str(page),
                            str(pdf), str(Path(tmp) / "p")], capture_output=True, text=True)
        xml = Path(tmp) / "p.xml"
        if r.returncode or not xml.is_file():
            return None
        text = xml.read_text(encoding="utf-8", errors="replace")
    size = XML_PAGE.search(text)
    if not size:
        return None
    ph, pw = float(size.group(1)), float(size.group(2))
    return [(float(m.group(2)) / pw, float(m.group(1)) / ph, float(m.group(3)) / pw,
             float(m.group(4)) / ph) for m in XML_IMAGE.finditer(text)]


def overlap(a, b) -> float:
    """Area shared by two (x, y, w, h) rectangles."""
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def choose_image(images: list[dict], positions, box) -> tuple[dict, tuple | None]:
    """(image, its page rectangle or None) that best matches box: the largest
    overlap when positions pair up with the images, else the largest image.
    NativeUnavailable when no raster image covers enough of the box."""
    if positions is not None and len(positions) == len(images):
        scored = sorted(zip(images, positions), key=lambda ip: overlap(ip[1], box), reverse=True)
        image, rect = scored[0]
        cover = overlap(rect, box) / (box[2] * box[3])
        if cover < NATIVE_MIN_COVER:
            raise NativeUnavailable(f"the raster images cover at most {cover:.0%} of the box "
                                    "(a vector figure)")
        return image, rect
    return max(images, key=lambda i: i["width"] * i["height"]), None


def native(pdf: Path, page: int, box, px: bool, dpi: int, out: Path, max_width: int,
           jpeg: bool) -> str:
    """Take the figure from the page's raster images at their own resolution;
    NativeUnavailable when it cannot (the caller crops normally)."""
    if not shutil.which("pdfimages"):
        raise NativeUnavailable("pdfimages (Poppler) is not installed")
    images = page_images(pdf, page)
    if not images:
        raise NativeUnavailable(f"page {page} has no raster image (a vector figure)")
    if px:  # pixels of a render at dpi -> fractions of the page
        pw, ph = (v * dpi / 72 for v in pdf_page_size(pdf, page))
        box = (box[0] / pw, box[1] / ph, box[2] / pw, box[3] / ph)
    positions = image_positions(pdf, page)
    image, rect = choose_image(images, positions, box)
    where = "the image under --box" if rect else "the largest image (positions not known)"
    # the drawn shape: from the position, else from the resolutions pdfimages reports
    if rect is not None:
        pw, ph = pdf_page_size(pdf, page)
        drawn = (rect[2] * pw) / (rect[3] * ph)
    else:
        drawn = (image["width"] / max(image["xppi"], 1)) / (image["height"] / max(image["yppi"], 1))
    stored = image["width"] / image["height"]
    off = abs(drawn / stored - 1)
    if off > ASPECT_REFUSE:
        raise NativeUnavailable(f"image {image['num']} is drawn rotated or strongly stretched")
    cut = None
    if rect is not None:
        inside = overlap(rect, box) / (rect[2] * rect[3])
        if inside < NATIVE_KEEP_WHOLE:  # the box holds only part of the image: cut it
            x0, y0 = max(box[0], rect[0]), max(box[1], rect[1])
            x1 = min(box[0] + box[2], rect[0] + rect[2])
            y1 = min(box[1] + box[3], rect[1] + rect[3])
            cut = tuple(round(v) for v in ((x0 - rect[0]) / rect[2] * image["width"],
                                           (y0 - rect[1]) / rect[3] * image["height"],
                                           (x1 - rect[0]) / rect[2] * image["width"],
                                           (y1 - rect[1]) / rect[3] * image["height"]))
    width = image["width"] if cut is None else cut[2] - cut[0]
    shape = off > ASPECT_TOLERANCE
    needs = [why for why, on in (("resizing to the drawn shape", shape),
                                 ("cutting to the box", cut is not None),
                                 (f"scaling to --max-width {max_width}", width > max_width),
                                 ("writing JPEG", jpeg)) if on]
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        Image = None
    if needs and Image is None:
        raise NativeUnavailable(f"{', '.join(needs)} needs Pillow (pip install Pillow)")
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["pdfimages", "-png", "-f", str(page), "-l", str(page), str(pdf),
                            str(Path(tmp) / "img")], capture_output=True, text=True)
        made = Path(tmp) / f"img-{image['num']:03d}.png"
        if r.returncode or not made.is_file():
            raise NativeUnavailable(f"pdfimages -png failed: {r.stderr.strip() or 'no output'}")
        if not needs:
            shutil.move(str(made), str(out))
            w, h = png_size(out)
            return (f"{w} x {h} px, native image {image['num']} of page {page} ({where}), "
                    "from pdfimages")
        with Image.open(made) as im:
            im.load()
            img = im.crop(cut) if cut else im
            w, h = img.size
            if shape:  # the drawn shape: shrink the side the page draws shorter
                stretch = drawn / stored
                w, h = (w, round(h / stretch)) if stretch > 1 else (round(w * stretch), h)
            if w > max_width:
                w, h = max_width, round(h * max_width / w)
            if (w, h) != img.size:
                img = img.resize((max(1, w), max(1, h)), Image.LANCZOS)
            if jpeg:
                img.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
            else:
                img.save(out, "PNG", optimize=True)
    return (f"{img.width} x {img.height} px, native image {image['num']} of page {page} "
            f"({image['width']} x {image['height']} px stored; {where}; {', '.join(needs)})")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image", nargs="?", type=Path, help="page image (PNG) to crop")
    ap.add_argument("--box", required=True, help="x,y,w,h as fractions 0-1 (pixels with --px)")
    ap.add_argument("--px", action="store_true", help="--box is in pixels")
    ap.add_argument("-o", "--out", type=Path, required=True, help="output .png (or .jpg)")
    ap.add_argument("--max-width", type=int, default=1600,
                    help="scale down to at most this many pixels wide (default: 1600)")
    ap.add_argument("--jpeg", action="store_true", help="write JPEG (photographic content)")
    ap.add_argument("--pdf", type=Path, help="crop from this PDF with pdftoppm")
    ap.add_argument("--page", type=int, help="page number in --pdf (from 1)")
    ap.add_argument("--dpi", type=int, default=144,
                    help="render resolution with --pdf; --px boxes refer to it (default: 144)")
    ap.add_argument("--native", action="store_true",
                    help="with --pdf: take the raster image under --box at its own resolution "
                         "(pdfimages); falls back to the normal crop for a vector figure")
    return ap


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.image is None and a.pdf is None:
        ap.error("give a page image, or --pdf deck.pdf --page N")
    if a.pdf is not None and (a.page is None or a.page < 1):
        ap.error("--pdf needs --page N (N >= 1)")
    if a.native and a.pdf is None:
        ap.error("--native needs --pdf deck.pdf --page N")
    if a.max_width < 16:
        ap.error("--max-width must be at least 16")
    try:
        a.box = parse_box(a.box, a.px)
    except CropError as exc:
        ap.error(str(exc))
    if a.out.suffix.lower() in (".jpg", ".jpeg"):
        a.jpeg = True
    elif a.jpeg:
        a.out = a.out.with_suffix(".jpg")
    return a


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    for p in (a.image, a.pdf):
        if p is not None and not p.is_file():
            print(f"error: no such file: {p}", file=sys.stderr)
            return 2
    a.out.parent.mkdir(parents=True, exist_ok=True)
    try:
        how = None
        if a.native:
            try:
                how = "--native: " + native(a.pdf, a.page, a.box, a.px, a.dpi, a.out,
                                            a.max_width, a.jpeg)
            except NativeUnavailable as exc:
                print(f"--native: {exc}; using the normal crop", file=sys.stderr)
        if how is None:
            how = crop(a.image, a.box, a.px, a.out, a.max_width, a.jpeg, a.pdf, a.page, a.dpi)
            if a.native:
                how = "normal crop, not native: " + how
    except CropError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {a.out} ({how})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
