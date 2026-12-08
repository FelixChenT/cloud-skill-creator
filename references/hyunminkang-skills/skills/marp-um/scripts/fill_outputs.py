#!/usr/bin/env python3
"""Run a deck's code snippets and paste their real output over the placeholders.

Usage:
  python3 fill_outputs.py DECK.md [--timeout SECONDS]

A placeholder is a fenced `text` block whose first line names a snippet in the
snippets/ folder next to the deck, usually just below a marker comment:

  <!-- unverified: no R in the sandbox -->
  ```text
  [output: run snippets/slide-07.R]
  ```

Each named snippet runs once, in the snippets/ folder:
  .R / .r            Rscript
  .py                this Python (python3)
  .cpp / .cc / .cxx  compiled with c++ (or g++, clang++) -std=c++17, then run
  .sh / .bash        bash
Its output (stdout and stderr together, as in a console) replaces the
placeholder: the marker comment, the blank lines after it and the block become
one `text` block holding the output. Nothing else in the deck changes, line
endings included. Before the first change the deck is copied to DECK.md.bak.

A snippet whose interpreter or compiler is missing is skipped with a message,
and so is one that fails (non-zero exit, time-out) or prints nothing; its
placeholder stays. Exit status 1 when any snippet failed. Rebuild the deck
afterwards. This script uses only the standard library and works on its own,
next to the deck.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
PLACEHOLDER = re.compile(r"^\[output: run (snippets/[^\]\s]+)\]\s*$")
MARKER_START = re.compile(r"^\s*<!--\s*unverified\s*:", re.IGNORECASE)
CXX_SUFFIXES = (".cpp", ".cc", ".cxx")
INTERPRETERS = {".r": "Rscript", ".sh": "bash", ".bash": "bash"}


def find_placeholders(lines: list[str]) -> list[dict]:
    """Placeholders outside other code blocks: {"start", "end" (exclusive),
    "fence", "info", "snippet"}; start includes an unverified marker comment
    directly above (blank lines between allowed)."""
    found = []
    i = 0
    while i < len(lines):
        m = FENCE.match(lines[i])
        if not m:
            i += 1
            continue
        fence = m.group(1)
        if fence[0] == "`" and "`" in m.group(2):  # not a fence: an inline code span
            i += 1
            continue
        end = i + 1
        while end < len(lines):
            c = FENCE.match(lines[end])
            if c and c.group(1)[0] == fence[0] and len(c.group(1)) >= len(fence) \
                    and not c.group(2).strip():
                break
            end += 1
        first = PLACEHOLDER.match(lines[i + 1]) if i + 1 < len(lines) else None
        if m.group(2).strip() == "text" and first and end < len(lines):
            start = i
            j = i - 1
            while j >= 0 and not lines[j].strip():
                j -= 1
            if j >= 0 and lines[j].rstrip().endswith("-->"):
                k = j
                while k > 0 and "<!--" not in lines[k]:
                    k -= 1
                if MARKER_START.match(lines[k]):
                    start = k
            found.append({"start": start, "end": end + 1, "fence": fence,
                          "info": m.group(2), "snippet": first.group(1), "line": i + 1})
        i = end + 1
    return found


class MissingTool(Exception):
    """The interpreter or compiler a snippet needs is not installed."""


def command(snippet: Path, workdir: Path) -> list[str] | str:
    """The command that runs snippet, or a message saying why it failed to
    compile; raises MissingTool when its interpreter or compiler is missing."""
    suffix = snippet.suffix.lower()
    if suffix == ".py":
        return [sys.executable, snippet.name]
    if suffix in INTERPRETERS:
        tool = shutil.which(INTERPRETERS[suffix])
        if not tool:
            raise MissingTool(f"{INTERPRETERS[suffix]} is not installed")
        return [tool, snippet.name]
    if suffix in CXX_SUFFIXES:
        cxx = next((shutil.which(c) for c in ("c++", "g++", "clang++") if shutil.which(c)), None)
        if not cxx:
            raise MissingTool("no C++ compiler (c++, g++ or clang++) is installed")
        exe = workdir / "snippet"
        build = subprocess.run([cxx, "-std=c++17", "-O2", str(snippet), "-o", str(exe)],
                               capture_output=True, text=True, errors="replace")
        if build.returncode:
            return "did not compile:\n" + build.stderr.strip()
        return [str(exe)]
    raise MissingTool(f"no runner for {suffix or 'files without an extension'} files")


def run_snippet(snippet: Path, timeout: float) -> tuple[str | None, str]:
    """(output, "") on success, or (None, why it failed); raises MissingTool."""
    with tempfile.TemporaryDirectory(prefix="fill-outputs-") as tmp:
        cmd = command(snippet, Path(tmp))
        if isinstance(cmd, str):
            return None, cmd
        try:
            r = subprocess.run(cmd, cwd=snippet.parent, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace",
                               timeout=timeout)
        except subprocess.TimeoutExpired:
            return None, f"did not finish in {timeout:g} s"
        except OSError as e:
            return None, f"could not start {cmd[0]}: {e.strerror or e}"
    out = r.stdout.replace("\r\n", "\n").rstrip("\n")
    if r.returncode:
        tail = "\n".join(out.split("\n")[-8:])
        return None, f"exited with status {r.returncode}:\n{tail}"
    if not out.strip():
        return None, "printed nothing"
    return out, ""


def output_block(fence: str, info: str, output: str) -> list[str]:
    """A fenced block holding output, its fence longer than any fence-like run inside."""
    runs = re.findall("^ {0,3}(" + re.escape(fence[0]) + "{3,})", output, re.MULTILINE)
    fence = fence[0] * max([len(fence)] + [len(r) + 1 for r in runs])
    return [fence + info] + output.split("\n") + [fence]


def fill(deck: Path, timeout: float = 120) -> tuple[list[str], list[str], bool]:
    """Fill deck's placeholders; returns (replaced, skipped, any_failed) messages."""
    raw = deck.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    snippets_dir = (deck.parent / "snippets").resolve()
    results: dict[str, tuple[str | None, str]] = {}
    replaced, skipped, failed = [], [], False
    edits = []
    for p in find_placeholders(lines):
        name = p["snippet"]
        path = (deck.parent / name).resolve()
        if name not in results:
            if path.parent != snippets_dir and snippets_dir not in path.parents:
                results[name] = (None, "is outside the snippets folder")
            elif not path.is_file():
                results[name] = (None, "is missing")
            else:
                print(f"running {name} ...", flush=True)
                try:
                    results[name] = run_snippet(path, timeout)
                    failed = failed or results[name][0] is None
                except MissingTool as e:
                    results[name] = (None, f"not run: {e}")
        output, why = results[name]
        if output is None:
            skipped.append(f"line {p['line']}: {name} {why}; placeholder left")
            continue
        edits.append((p, output_block(p["fence"], p["info"], output)))
        replaced.append(f"line {p['line']}: {name} -> {output.count(chr(10)) + 1} lines of output")
    if edits:
        shutil.copyfile(deck, deck.with_name(deck.name + ".bak"))
        for p, block in reversed(edits):
            lines[p["start"]:p["end"]] = block
        text = "\n".join(lines)
        deck.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return replaced, skipped, failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--timeout", type=float, default=120, help="seconds per snippet (default 120)")
    a = ap.parse_args()
    replaced, skipped, failed = fill(a.deck, a.timeout)
    for msg in replaced:
        print(f"replaced {msg}")
    for msg in skipped:
        print(f"skipped {msg}")
    if not replaced and not skipped:
        print("No placeholders found.")
    elif replaced:
        print(f"{a.deck} updated ({a.deck.name}.bak holds the version before); rebuild the deck.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
