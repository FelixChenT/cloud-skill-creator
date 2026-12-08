#!/usr/bin/env python3
"""Discover existing skills similar to a proposed skill name or intent.

Run before scaffolding a new skill so near-duplicates do not dilute triggering.
Uses Python 3 standard library only (no network, no server, no external deps).

Usage:
    python3 scripts/discover_skills.py "<proposed name or intent>" --skills-dir <dir>
    python3 scripts/discover_skills.py "clean csv data" --skills-dir ./skills --threshold 0.35 --json

Exit codes:
    0 - Completed scan (whether or not matches were found)
    2 - Invalid arguments or missing skills directory
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "with",
    "this", "that", "it", "is", "are", "be", "use", "used", "using", "when",
    "skill", "new", "create", "build", "make", "user", "asks", "want", "wants",
}


def parse_basic_frontmatter(content: str) -> dict[str, str]:
    """Minimal stdlib YAML frontmatter extractor for name and description."""
    content = content.lstrip("\ufeff")
    if not content.startswith("---"):
        return {}
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", content, re.DOTALL)
    if not match:
        return {}
    fm: dict[str, str] = {}
    lines = match.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        km = re.match(r"^([A-Za-z][\w-]*)\s*:\s*(.*)$", line)
        if not km:
            continue
        key, rest = km.group(1), km.group(2).strip()
        if rest in ("|", ">", "|-", ">-", "|+", ">+"):
            block: list[str] = []
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
                block.append(lines[i].strip())
                i += 1
            fm[key] = " ".join(b for b in block if b).strip()
        else:
            if (rest.startswith('"') and rest.endswith('"')) or (
                rest.startswith("'") and rest.endswith("'")
            ):
                rest = rest[1:-1]
            fm[key] = rest
    return fm


def tokenize(text: str) -> set[str]:
    """Extract lowercase alphanumeric tokens plus CJK bigrams/chars for recall."""
    ascii_tokens = {
        tok
        for tok in re.split(r"[^a-z0-9]+", text.lower())
        if len(tok) > 2 and tok not in _STOPWORDS
    }
    cjk_runs = re.findall(r"[\u4e00-\u9fff]+", text)
    cjk_tokens: set[str] = set()
    for run in cjk_runs:
        if len(run) == 1:
            cjk_tokens.add(run)
        else:
            for idx in range(len(run) - 1):
                cjk_tokens.add(run[idx : idx + 2])
    return ascii_tokens | cjk_tokens


def overlap_coefficient(a: set[str], b: set[str]) -> float:
    """Asymmetric overlap coefficient favoring recall on short queries."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def score_skill(query: str, name: str, description: str) -> float:
    q = query.strip().lower()
    name_sim = difflib.SequenceMatcher(None, q, name.lower()).ratio()
    kw = overlap_coefficient(tokenize(query), tokenize(f"{name} {description}"))
    return round(max(name_sim, kw), 3)


def find_similar(query: str, skills_dir: Path) -> list[dict]:
    results: list[dict] = []
    if not skills_dir.is_dir():
        return results

    candidates: list[Path] = []
    if (skills_dir / "SKILL.md").is_file():
        candidates.append(skills_dir)
    for child in sorted(skills_dir.iterdir()):
        if child.is_dir() and not child.name.startswith(".") and (child / "SKILL.md").is_file():
            candidates.append(child)

    for skill_dir in candidates:
        skill_md = skill_dir / "SKILL.md"
        try:
            fm = parse_basic_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        name = fm.get("name") or skill_dir.name
        description = fm.get("description") or ""
        results.append(
            {
                "name": name,
                "path": str(skill_dir),
                "description": description,
                "score": score_skill(query, name, description),
            }
        )

    results.sort(key=lambda item: (-item["score"], item["name"]))
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find existing skills similar to a proposed skill name or intent.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/discover_skills.py \"clean messy csv\" --skills-dir ./skills\n"
            "  python3 scripts/discover_skills.py \"invoice-parser\" --skills-dir . --json\n"
        ),
    )
    parser.add_argument("query", help="Proposed skill name or one-line intent")
    parser.add_argument("--skills-dir", default=".", help="Directory containing skill folders")
    parser.add_argument(
        "--threshold", type=float, default=0.35, help="Minimum similarity score (0.0-1.0, default 0.35)"
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    skills_dir = Path(args.skills_dir)
    if not skills_dir.is_dir():
        print(f"Error: Skills directory not found: {skills_dir}", file=sys.stderr)
        return 2

    matches = [item for item in find_similar(args.query, skills_dir) if item["score"] >= args.threshold]

    if args.as_json:
        print(json.dumps({"query": args.query, "skills_dir": str(skills_dir), "matches": matches}, indent=2, ensure_ascii=False))
        return 0

    if not matches:
        print(f"No existing skill scored >= {args.threshold:.2f} in {skills_dir}.")
        print("Next: proceed to create a new skill.")
        return 0

    print(f"Potential matches in {skills_dir} (score >= {args.threshold:.2f}):\n")
    for item in matches:
        desc = item["description"]
        if len(desc) > 140:
            desc = desc[:137] + "..."
        print(f"  [{item['score']:.2f}] {item['name']}  ({item['path']})")
        if desc:
            print(f"         {desc}")

    print(
        "\nGuidance: If a match covers the SAME capability, update it in place and broaden its "
        "description instead of creating a near-duplicate."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
