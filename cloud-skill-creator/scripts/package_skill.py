#!/usr/bin/env python3
"""Validate and package a constrained-cloud skill into deterministic upload-ready ZIP(s).

Validates the skill using validate_skill.py before writing any archive. Supports
both standard folder-wrapped ZIPs (<skill-name>/SKILL.md) and flat-root ZIPs
(SKILL.md at archive root), with deterministic entry ordering and fixed timestamps.

Uses Python 3 standard library only (no network, no server, no external deps).

Usage:
    python3 scripts/package_skill.py <skill-dir> [--layout wrapped|flat|both] [--profile standard|strict-extensions] [--output <dir>]

Exit codes:
    0 - Packaged successfully
    1 - Validation failed or packaging error
    2 - Invalid CLI arguments or missing skill directory
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path

# Allow importing sibling validate_skill whether invoked via path or module
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import validate_skill as validator  # noqa: E402

FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
EXCLUDE_DIRS = validator.IGNORED_DIRS | validator.JUNK_DIRS
EXCLUDE_FILES = validator.JUNK_FILES
EXCLUDE_SUFFIXES = validator.JUNK_SUFFIXES


def collect_skill_files(skill_dir: Path) -> list[Path]:
    """Return sorted list of clean files to include in the skill ZIP."""
    collected: list[Path] = []
    for root, dirs, files in os.walk(skill_dir):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS)
        root_path = Path(root)
        for fname in sorted(files):
            fpath = root_path / fname
            if fname in EXCLUDE_FILES or fpath.suffix.lower() in EXCLUDE_SUFFIXES:
                continue
            collected.append(fpath)
    collected.sort(key=lambda p: p.relative_to(skill_dir).as_posix())
    return collected


def write_deterministic_zip(skill_dir: Path, out_zip: Path, wrap_in_folder: bool) -> dict:
    """Write a byte-reproducible ZIP archive of skill_dir."""
    files = collect_skill_files(skill_dir)
    prefix = f"{skill_dir.name}/" if wrap_in_folder else ""

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    uncompressed_bytes = 0
    seen_names: set[str] = set()

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in files:
            rel_posix = fpath.relative_to(skill_dir).as_posix()
            arcname = prefix + rel_posix
            if arcname in seen_names:
                raise ValueError(f"Duplicate archive path detected: {arcname}")
            seen_names.add(arcname)

            data = fpath.read_bytes()
            uncompressed_bytes += len(data)
            mode = 0o755 if fpath.suffix.lower() in (".py", ".sh") else 0o644

            info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100000 | mode) << 16
            zf.writestr(info, data)

    compressed_bytes = out_zip.stat().st_size
    if compressed_bytes > validator.MAX_TOTAL_BYTES:
        out_zip.unlink(missing_ok=True)
        raise ValueError(
            f"Compressed archive exceeds 100 MB ({compressed_bytes / (1024 * 1024):.2f} MB)."
        )

    return {
        "path": str(out_zip),
        "layout": "wrapped" if wrap_in_folder else "flat",
        "file_count": len(files),
        "uncompressed_bytes": uncompressed_bytes,
        "compressed_bytes": compressed_bytes,
    }


def package_skill(
    skill_dir: Path,
    output_dir: Path,
    layout: str = "both",
    profile: str = "standard",
    strict: bool = False,
) -> tuple[bool, dict]:
    skill_dir = skill_dir.resolve()
    validation = validator.validate_skill(skill_dir, profile=profile)
    if not validation["valid"] or (strict and validation["warning_count"] > 0):
        return False, {"validation": validation, "packages": []}

    output_dir = output_dir.resolve()
    skill_name = skill_dir.name
    packages: list[dict] = []

    if layout == "wrapped":
        packages.append(write_deterministic_zip(skill_dir, output_dir / f"{skill_name}.zip", wrap_in_folder=True))
    elif layout == "flat":
        packages.append(write_deterministic_zip(skill_dir, output_dir / f"{skill_name}.zip", wrap_in_folder=False))
    elif layout == "both":
        packages.append(write_deterministic_zip(skill_dir, output_dir / f"{skill_name}.zip", wrap_in_folder=True))
        packages.append(write_deterministic_zip(skill_dir, output_dir / f"{skill_name}-flat.zip", wrap_in_folder=False))
    else:
        raise ValueError(f"Unsupported layout: {layout}")

    return True, {"validation": validation, "packages": packages}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and package a skill folder into deterministic upload-ready ZIP archive(s).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/package_skill.py ./my-skill --output ./dist\n"
            "  python3 scripts/package_skill.py ./my-skill --layout flat --profile strict-extensions -o ./dist\n"
            "  python3 scripts/package_skill.py ./my-skill --layout both --json\n"
        ),
    )
    parser.add_argument("skill_directory", help="Path to the skill folder containing SKILL.md")
    parser.add_argument(
        "--layout",
        choices=("wrapped", "flat", "both"),
        default="both",
        help="ZIP layout: 'wrapped' (<name>/SKILL.md), 'flat' (SKILL.md at root), or 'both' (default)",
    )
    parser.add_argument(
        "--profile",
        choices=("standard", "strict-extensions"),
        default="standard",
        help="Validation profile run before packaging (default: standard)",
    )
    parser.add_argument("--output", "-o", default=".", help="Output directory for generated ZIP(s)")
    parser.add_argument("--strict", action="store_true", help="Fail packaging if validation reports any warnings")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    skill_dir = Path(args.skill_directory)
    if not skill_dir.is_dir():
        print(f"Error: Skill directory not found: {skill_dir}", file=sys.stderr)
        return 2

    try:
        ok, payload = package_skill(
            skill_dir=skill_dir,
            output_dir=Path(args.output),
            layout=args.layout,
            profile=args.profile,
            strict=args.strict,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error: Packaging failed: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps({"ok": ok, **payload}, indent=2, ensure_ascii=False))
        return 0 if ok else 1

    validation = payload["validation"]
    if not ok:
        print(
            f"Validation failed ({validation['error_count']} error(s), "
            f"{validation['warning_count']} warning(s)); no ZIP written.",
            file=sys.stderr,
        )
        for item in validation["findings"]:
            tag = "ERR " if item["severity"] == "error" else "WARN"
            loc = f" ({item['file']})" if item.get("file") else ""
            print(f"  {tag} [{item['code']}]{loc}: {item['message']}", file=sys.stderr)
        return 1

    print(
        f"Validation passed ({validation['error_count']} error(s), "
        f"{validation['warning_count']} warning(s))."
    )
    for pkg in payload["packages"]:
        kb = pkg["compressed_bytes"] / 1024
        print(f"  Wrote [{pkg['layout']}] {pkg['path']} ({pkg['file_count']} files, {kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
