#!/usr/bin/env python3
"""Offline deterministic helper script for {{SKILL_NAME}}.

Uses Python 3 standard library only (no network access, no listening ports,
no interactive prompts). Designed for non-interactive cloud sandboxes.

Usage:
    python3 scripts/{{SCRIPT_NAME}} --input <path> [--output <path>] [--json]

Exit codes:
    0 - Success
    1 - Processing or validation error
    2 - Invalid CLI arguments or missing input file
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def process_input(input_path: Path) -> dict:
    """Read and transform local input data deterministically."""
    text = input_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    return {
        "input": str(input_path),
        "line_count": len(lines),
        "char_count": len(text),
        "status": "ok",
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline helper script for {{SKILL_NAME}}.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/{{SCRIPT_NAME}} --input data.txt\n"
            "  python3 scripts/{{SCRIPT_NAME}} --input data.txt --output result.json --json\n"
        ),
    )
    parser.add_argument("--input", "-i", required=True, help="Path to local input file")
    parser.add_argument("--output", "-o", help="Optional path to write output instead of stdout")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Error: Input file not found: {input_path}", file=sys.stderr)
        return 2

    try:
        result = process_input(input_path)
    except UnicodeDecodeError as exc:
        print(f"Error: Input file is not valid UTF-8 ({exc}).", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"Error: Processing failed: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    else:
        rendered = (
            f"Input: {result['input']}\n"
            f"Lines: {result['line_count']}\n"
            f"Chars: {result['char_count']}\n"
        )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote output to {out_path}", file=sys.stderr)
    else:
        sys.stdout.write(rendered)

    return 0


if __name__ == "__main__":
    sys.exit(main())
