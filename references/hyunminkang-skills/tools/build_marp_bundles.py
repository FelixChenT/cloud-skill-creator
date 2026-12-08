#!/usr/bin/env python3
"""Build marp-um's vendored engine from pinned npm packages (dev time only).

Usage:
  python3 tools/build_marp_bundles.py [--skip-install]

Inputs (tools/marp_bundles/, not shipped):
  package.json, package-lock.json   exact pins: marp-core 4.4.0, marp-cli 4.5.1
                                    (for its bespoke template), esbuild 0.25.12
  entry.js                          the bundle's source: MarpUM.render/browser
  katex_stub/                       stands in for KaTeX (marp-um uses MathJax only)

Outputs (skills/marp-um/scripts/_vendor/):
  marp-core.bundle.js   one minified IIFE defining the global MarpUM; runs under
                        plain node (tier 2) and in a browser from file:// (tier 3)
  bespoke.js            marp-cli 4.5.1's bespoke viewer script, copied as is
  bespoke.css           the bespoke template's stylesheet, taken from marp-cli
  THIRD_PARTY_LICENSES.txt
                        the license of every package the outputs contain, as
                        listed by esbuild's metafile, after an index table (one
                        file: some chat hosts cap a skill at 100 files)
  highlight.min.js      highlight.js (common languages) as the global hljs, for
                        make_notes.py's code highlighting
  mathjax-tex-svg.js    MathJax 3.2.2's tex-svg-full.js, for make_notes.py --offline

Runs `npm ci` when node_modules is missing or older than the lock file (or
never, with --skip-install), then esbuild. Running it again with the same
pins rewrites identical files. Prints each output's size and sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "marp_bundles"
MODULES = SRC / "node_modules"
VENDOR = ROOT / "skills" / "marp-um" / "scripts" / "_vendor"
CLI_LIB = MODULES / "@marp-team" / "marp-cli" / "lib"
BANNER = ("/*! marp-um engine: @marp-team/marp-core {core} and its dependencies, bundled with "
          "esbuild. Licenses: see THIRD_PARTY_LICENSES.txt beside this file. */")
LICENSE_FILE = re.compile(r"^licen[cs]e", re.IGNORECASE)  # LICENSE, LICENSE-MIT.txt, licence.md, ...


def run(cmd: list[str], cwd: Path) -> None:
    print("$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def install(skip: bool) -> None:
    """npm ci, unless node_modules is already installed from the current lock file."""
    lock, stamp = SRC / "package-lock.json", MODULES / ".package-lock.json"
    if skip or (stamp.exists() and stamp.stat().st_mtime >= lock.stat().st_mtime):
        return
    run(["npm", "ci", "--no-audit", "--no-fund"], SRC)


def version(pkg: str) -> str:
    return json.loads((MODULES / pkg / "package.json").read_text())["version"]


def bundle(meta_path: Path) -> Path:
    """esbuild entry.js into the IIFE; returns the output path."""
    out = VENDOR / "marp-core.bundle.js"
    core = version("@marp-team/marp-core")
    run([str(MODULES / ".bin" / "esbuild"), "entry.js", "--bundle", "--format=iife",
         "--global-name=MarpUM", "--platform=browser", "--target=es2020", "--minify",
         "--legal-comments=eof", "--charset=utf8", "--alias:katex=./katex_stub",
         f'--define:MARP_CORE_VERSION="{core}"', f"--banner:js={BANNER.format(core=core)}",
         f"--metafile={meta_path}", f"--outfile={out}", "--log-level=warning"], SRC)
    return out


def bespoke_assets() -> list[Path]:
    """Copy bespoke.js and pull the bespoke template's CSS out of marp-cli's code."""
    js = VENDOR / "bespoke.js"
    shutil.copyfile(CLI_LIB / "bespoke.js", js)
    code = "".join(p.read_text(encoding="utf-8") for p in sorted(CLI_LIB.glob("marp-cli-*.js")))
    found = re.findall(r"bespoke:\{css:'([^'\\]*)',js:await", code)
    if len(found) != 1:
        sys.exit(f"Found {len(found)} bespoke stylesheets in marp-cli {version('@marp-team/marp-cli')}"
                 "; expected exactly one. Update bespoke_assets() for this version.")
    css = VENDOR / "bespoke.css"
    css.write_text(found[0], encoding="utf-8")
    return [js, css]


def package_of(path: str) -> str | None:
    """'node_modules/@scope/name/lib/x.js' -> '@scope/name' (the innermost package)."""
    found = re.findall(r"node_modules/((?:@[^/]+/)?[^/]+)", path)
    return found[-1] if found else None


def package_dir(input_path: str) -> Path:
    """The folder of the package an esbuild input comes from (nested installs included)."""
    head = input_path[:input_path.rfind("node_modules/")]
    return SRC / head / "node_modules" / package_of(input_path)


def write_licenses(meta_path: Path) -> list[str]:
    """LICENSES/<package>.txt for every bundled package, the bespoke script and template."""
    meta = json.loads(meta_path.read_text())
    dirs: dict[str, Path] = {}
    for output in meta["outputs"].values():
        for path, info in output["inputs"].items():
            # "(disabled):..." inputs are node built-ins a package's "browser" field turns off
            if info["bytesInOutput"] > 0 and package_of(path) and not path.startswith("(disabled)"):
                dirs.setdefault(package_of(path), package_dir(path))
    dirs["@marp-team/marp-cli"] = MODULES / "@marp-team" / "marp-cli"
    # Compiled into marp-core's browser script, so esbuild sees only marp-core.
    dirs["@marp-team/marpit-svg-polyfill"] = MODULES / "@marp-team" / "marpit-svg-polyfill"

    folder = VENDOR / "LICENSES"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    index = []
    for name in sorted(dirs):
        info = json.loads((dirs[name] / "package.json").read_text())
        text = next((f.read_text(encoding="utf-8") for f in sorted(dirs[name].iterdir())
                     if f.is_file() and LICENSE_FILE.match(f.name)), None)
        if text is None:
            sys.exit(f"No license file in {dirs[name]}; add it by hand before shipping.")
        notice = dirs[name] / "NOTICE"
        if notice.is_file():
            text += "\n\n---- NOTICE ----\n\n" + notice.read_text(encoding="utf-8")
        used = "bespoke template and stylesheet (bespoke.css, render_node.js)" \
            if name == "@marp-team/marp-cli" else "marp-core.bundle.js"
        header = f"{name} {info['version']} ({info.get('license', '?')}), used in {used}\n\n"
        (folder / (name.replace("/", "__") + ".txt")).write_text(header + text, encoding="utf-8")
        index.append(f"{name}\t{info['version']}\t{info.get('license', '?')}\t{used}")
    # bespoke.js carries third-party code (bespoke, vhtml, ...) with its own notice file.
    shutil.copyfile(CLI_LIB / "bespoke.js.LICENSE.txt", folder / "bespoke.js.LICENSE.txt")
    index.append("bespoke.js third-party code\t-\tMIT\tbespoke.js (see bespoke.js.LICENSE.txt)")
    index.append("marp-core build-time code (Twemoji parser, emoji regex)\t-\tMIT\t"
                 "marp-core.bundle.js (notices kept as /*! comments at its end)")
    (folder / "INDEX.txt").write_text(
        "package\tversion\tlicense\tused in\n" + "\n".join(index) + "\n", encoding="utf-8")
    return [line.split("\t")[0] for line in index]


# The notes (make_notes.py) highlight code with highlight.js's "common" set of 36
# languages (r, python, cpp, c, java, bash, makefile, sql, plaintext, ...): the
# same highlight.js as marp-core's, so notes and slides color code alike.
HIGHLIGHT_ENTRY = "module.exports = require('highlight.js/lib/common')\n"
HIGHLIGHT_BANNER = ("/*! marp-um notes highlighter: highlight.js {version} (BSD-3-Clause), common "
                    "languages, bundled with esbuild. License: see THIRD_PARTY_LICENSES.txt. */")
# make_notes.py --offline inlines MathJax. The "full" TeX build carries every TeX
# package, as marp-core's MathJax does (AllPackages): an inlined page cannot load
# a package later.
MATHJAX_SOURCE = MODULES / "mathjax-full" / "es5" / "tex-svg-full.js"


def highlight_bundle() -> Path:
    """highlight.min.js: one minified IIFE defining the global hljs (node and browsers)."""
    out = VENDOR / "highlight.min.js"
    banner = HIGHLIGHT_BANNER.format(version=version("highlight.js"))
    cmd = [str(MODULES / ".bin" / "esbuild"), "--bundle", "--format=iife", "--global-name=hljs",
           "--platform=browser", "--target=es2020", "--minify", "--legal-comments=eof",
           "--charset=utf8", "--sourcefile=highlight_entry.js", f"--banner:js={banner}",
           f"--outfile={out}", "--log-level=warning"]
    print("$ " + " ".join(cmd) + " < highlight_entry.js", flush=True)
    subprocess.run(cmd, cwd=SRC, input=HIGHLIGHT_ENTRY, text=True, check=True)
    return out


def mathjax_copy() -> Path:
    out = VENDOR / "mathjax-tex-svg.js"
    shutil.copyfile(MATHJAX_SOURCE, out)
    return out


def notes_assets() -> list[Path]:
    """The notes' highlighter and offline MathJax, plus their rows in LICENSES/INDEX.txt
    (run after write_licenses, which rewrites LICENSES/)."""
    outputs = [highlight_bundle(), mathjax_copy()]
    folder = VENDOR / "LICENSES"
    rows = []
    for name, used in (("highlight.js", "highlight.min.js"), ("mathjax-full", "mathjax-tex-svg.js")):
        info = json.loads((MODULES / name / "package.json").read_text())
        license_file = folder / f"{name}.txt"
        if not license_file.is_file():  # no longer inside marp-core.bundle.js
            text = next(f.read_text(encoding="utf-8") for f in sorted((MODULES / name).iterdir())
                        if f.is_file() and LICENSE_FILE.match(f.name))
            license_file.write_text(f"{name} {info['version']} ({info['license']}), used in {used}\n\n"
                                    + text, encoding="utf-8")
        rows.append(f"{name}\t{info['version']}\t{info['license']}\t{used} (license: {license_file.name})")
    with (folder / "INDEX.txt").open("a", encoding="utf-8") as fh:
        fh.write("\n".join(rows) + "\n")
    return outputs


def merge_licenses() -> Path:
    """Fold LICENSES/ (written by write_licenses and notes_assets) into one file:
    the index table, then each license text under a rule."""
    folder = VENDOR / "LICENSES"
    parts = ["Third-party code in marp-um's scripts/_vendor (engine, viewer, highlighter, MathJax).",
             "", (folder / "INDEX.txt").read_text(encoding="utf-8")]
    for f in sorted(folder.iterdir()):
        if f.name != "INDEX.txt":
            parts += ["=" * 78, f.name, "=" * 78, "", f.read_text(encoding="utf-8").rstrip(), ""]
    out = VENDOR / "THIRD_PARTY_LICENSES.txt"
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    shutil.rmtree(folder)
    return out


def describe(path: Path) -> str:
    data = path.read_bytes()
    return f"{path.relative_to(ROOT)}  {len(data):,} bytes  sha256 {hashlib.sha256(data).hexdigest()}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--skip-install", action="store_true", help="use node_modules as it is")
    a = ap.parse_args()

    install(a.skip_install)
    pins = {p: version(p) for p in ("@marp-team/marp-core", "@marp-team/marp-cli", "esbuild")}
    print("pins: " + ", ".join(f"{p} {v}" for p, v in pins.items()))
    VENDOR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        meta = Path(tmp) / "meta.json"
        outputs = [bundle(meta)] + bespoke_assets()
        packages = write_licenses(meta)
    outputs += notes_assets()
    outputs.append(merge_licenses())
    for path in outputs:
        print(describe(path))
    print(f"THIRD_PARTY_LICENSES.txt: {len(packages)} entries: " + ", ".join(packages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
