#!/usr/bin/env python3
"""Scaffold a new offline, server-less cloud skill folder from templates.

Uses Python 3 standard library only. Seeds SKILL.md from assets/skill-template.md
and optionally creates scripts/, references/, assets/, plus a starter stdlib
Python script from assets/script-template.py.

Usage:
    python3 scripts/scaffold_skill.py <skill-name> --path <dir> [--resources scripts,references,assets] [--with-script <name>]

Exit codes:
    0 - Skill folder created successfully
    1 - Directory already exists or I/O error
    2 - Invalid arguments or invalid skill name
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MAX_SKILL_NAME_LENGTH = 64
ALLOWED_RESOURCES = {"scripts", "references", "assets"}
SKILL_ROOT = Path(__file__).resolve().parent.parent

FALLBACK_SKILL_TEMPLATE = """---
name: {{SKILL_NAME}}
description: "{{DESCRIPTION_PLACEHOLDER}}"
---

# {{SKILL_TITLE}}

{{OVERVIEW_PLACEHOLDER}}

## Missing Information

If the user has not provided required inputs ({{REQUIRED_INPUTS_PLACEHOLDER}}), stop and ask concisely before proceeding rather than guessing values.

## Workflow

```markdown
- [ ] Step 1: {{STEP_1_PLACEHOLDER}}
- [ ] Step 2: {{STEP_2_PLACEHOLDER}}
- [ ] Step 3: Verify outputs and deliver result
```

### Step 1: {{STEP_1_PLACEHOLDER}}

{{BODY_PLACEHOLDER}}

## Output Format

{{OUTPUT_FORMAT_PLACEHOLDER}}

## Gotchas

- {{GOTCHA_PLACEHOLDER}}
"""

FALLBACK_SCRIPT_TEMPLATE = '''#!/usr/bin/env python3
"""Offline deterministic helper script for {{SKILL_NAME}}."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline helper script for {{SKILL_NAME}}.")
    parser.add_argument("--input", "-i", required=True, help="Path to local input file")
    args = parser.parse_args(argv)
    print(f"Processed {args.input}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def normalize_skill_name(raw_name: str) -> str:
    """Normalize a proposed name to ASCII lowercase kebab-case."""
    normalized = raw_name.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = normalized.strip("-")
    normalized = re.sub(r"-{2,}", "-", normalized)
    return normalized


def title_case_skill_name(skill_name: str) -> str:
    return " ".join(part.capitalize() for part in skill_name.split("-") if part)


def load_template(rel_path: str, fallback: str) -> str:
    template_path = SKILL_ROOT / rel_path
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return fallback


def render_skill_md(skill_name: str, description: str | None = None) -> str:
    template = load_template("assets/skill-template.md", FALLBACK_SKILL_TEMPLATE)
    desc_value = (
        description.strip().replace('"', '\\"')
        if description and description.strip()
        else (
            "TODO: Third-person summary of what this skill does. Use when the user asks for "
            "'literal trigger phrase 1', 'literal trigger phrase 2', or uploads relevant files. "
            "Do NOT use for unrelated near-miss tasks."
        )
    )
    replacements = {
        "{{SKILL_NAME}}": skill_name,
        "{{SKILL_TITLE}}": title_case_skill_name(skill_name),
        "{{DESCRIPTION_PLACEHOLDER}}": desc_value,
        "{{OVERVIEW_PLACEHOLDER}}": "TODO: 1-2 sentences summarizing the single recurring job this cloud skill automates.",
        "{{REQUIRED_INPUTS_PLACEHOLDER}}": "TODO: list mandatory inputs or parameters",
        "{{STEP_1_PLACEHOLDER}}": "TODO: Inspect input and validate requirements",
        "{{STEP_2_PLACEHOLDER}}": "TODO: Run deterministic script or apply domain rules",
        "{{BODY_PLACEHOLDER}}": "TODO: Write concise, imperative instructions. Explain why non-obvious constraints matter and point to any bundled scripts/references/assets.",
        "{{OUTPUT_FORMAT_PLACEHOLDER}}": "TODO: Provide an exact output template or deliverable file format.",
        "{{GOTCHA_PLACEHOLDER}}": "TODO: Document a concrete edge case or common mistake to avoid.",
    }
    rendered = template
    for marker, value in replacements.items():
        rendered = rendered.replace(marker, value)
    return rendered


def render_script_py(skill_name: str, script_filename: str) -> str:
    template = load_template("assets/script-template.py", FALLBACK_SCRIPT_TEMPLATE)
    return template.replace("{{SKILL_NAME}}", skill_name).replace("{{SCRIPT_NAME}}", script_filename)


def parse_resources(raw: str) -> list[str]:
    if not raw.strip():
        return []
    items = [item.strip() for item in raw.split(",") if item.strip()]
    invalid = sorted({item for item in items if item not in ALLOWED_RESOURCES})
    if invalid:
        raise ValueError(
            f"Unknown resource dir(s): {', '.join(invalid)}. Allowed: {', '.join(sorted(ALLOWED_RESOURCES))}"
        )
    deduped: list[str] = []
    for item in items:
        if item not in deduped:
            deduped.append(item)
    return deduped


def normalize_script_name(raw_script: str) -> str:
    stem = Path(raw_script.strip()).stem
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", stem).strip("_").lower()
    if not cleaned:
        raise ValueError("Script name must contain at least one letter or digit.")
    return f"{cleaned}.py"


def scaffold_skill(
    skill_name: str,
    output_root: Path,
    resources: list[str],
    with_script: str | None = None,
    description: str | None = None,
) -> dict:
    skill_dir = output_root.resolve() / skill_name
    if skill_dir.exists():
        raise FileExistsError(
            f"Skill directory already exists: {skill_dir}. Edit it in place instead of re-scaffolding."
        )

    created: list[str] = []
    skill_dir.mkdir(parents=True, exist_ok=False)

    skill_md_path = skill_dir / "SKILL.md"
    skill_md_path.write_text(render_skill_md(skill_name, description), encoding="utf-8")
    created.append("SKILL.md")

    requested_resources = list(resources)
    if with_script and "scripts" not in requested_resources:
        requested_resources.append("scripts")

    for res in requested_resources:
        res_dir = skill_dir / res
        res_dir.mkdir(exist_ok=True)
        created.append(f"{res}/")

    if with_script:
        script_filename = normalize_script_name(with_script)
        script_path = skill_dir / "scripts" / script_filename
        script_path.write_text(render_script_py(skill_name, script_filename), encoding="utf-8")
        script_path.chmod(0o755)
        created.append(f"scripts/{script_filename}")

    return {"skill_name": skill_name, "path": str(skill_dir), "created": created}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scaffold a new offline, server-less cloud skill folder.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/scaffold_skill.py extract-invoice-csv --path ./skills\n"
            "  python3 scripts/scaffold_skill.py extract-invoice-csv --path ./skills --resources scripts,references --with-script parse_invoice\n"
        ),
    )
    parser.add_argument("skill_name", help="Skill name (normalized to ASCII lowercase kebab-case)")
    parser.add_argument("--path", required=True, help="Parent directory where the skill folder will be created")
    parser.add_argument(
        "--resources",
        default="",
        help="Comma-separated optional directories to create: scripts,references,assets",
    )
    parser.add_argument(
        "--with-script",
        default=None,
        help="Create a starter offline Python stdlib script in scripts/<name>.py",
    )
    parser.add_argument("--description", default=None, help="Optional initial single-line description")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    skill_name = normalize_skill_name(args.skill_name)
    if not skill_name:
        print("Error: skill_name must contain at least one ASCII letter or digit.", file=sys.stderr)
        return 2
    if len(skill_name) > MAX_SKILL_NAME_LENGTH:
        print(
            f"Error: skill_name '{skill_name}' is {len(skill_name)} chars (max {MAX_SKILL_NAME_LENGTH}).",
            file=sys.stderr,
        )
        return 2

    try:
        resources = parse_resources(args.resources)
        if args.with_script:
            normalize_script_name(args.with_script)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if skill_name != args.skill_name and not args.as_json:
        print(f"Note: normalized skill name '{args.skill_name}' -> '{skill_name}'.", file=sys.stderr)

    try:
        result = scaffold_skill(
            skill_name=skill_name,
            output_root=Path(args.path),
            resources=resources,
            with_script=args.with_script,
            description=args.description,
        )
    except FileExistsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Error: Failed to create skill directory: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Scaffolded skill '{result['skill_name']}' at {result['path']}")
        for item in result["created"]:
            print(f"  + {item}")
        print("\nNext: replace all TODO placeholders, smoke-test any scripts, then run scripts/validate_skill.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
