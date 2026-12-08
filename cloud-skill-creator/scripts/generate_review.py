#!/usr/bin/env python3
"""Generate a self-contained, offline static HTML eval review report.

Server-less and zero-network by design: discovers eval run directories containing
outputs/, embeds text/image/PDF/binary artifacts using XSS-safe JSON serialization,
and writes a single standalone HTML file that exports feedback.json via browser download.

Uses Python 3 standard library only (no http.server, no webbrowser, no subprocess).

Usage:
    python3 scripts/generate_review.py <workspace-dir> --output <review.html> [--skill-name NAME]
    python3 scripts/generate_review.py <workspace>/iteration-2 --previous-workspace <workspace>/iteration-1 --output review.html

Exit codes:
    0 - Static HTML review written successfully
    1 - Read/write error
    2 - Invalid arguments or missing workspace
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = SKILL_ROOT / "assets" / "review-template.html"

METADATA_FILES = {"transcript.md", "user_notes.md", "metrics.json"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "skill", "inputs"}

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".json", ".csv", ".tsv", ".py", ".js",
    ".yaml", ".yml", ".xml", ".html", ".htm", ".css", ".sh", ".toml",
    ".rst", ".tex", ".log", ".env",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
MIME_OVERRIDES = {
    ".svg": "image/svg+xml",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


def get_mime_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in MIME_OVERRIDES:
        return MIME_OVERRIDES[ext]
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "application/octet-stream"


def escape_json_for_script_tag(payload: object) -> str:
    """Serialize JSON safely for embedding inside an HTML <script> element.

    Escapes <, >, &, U+2028, and U+2029 so eval output containing '</script>'
    cannot break out of the script context (fixes script-context injection).
    """
    raw = json.dumps(payload, ensure_ascii=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def embed_file(path: Path) -> dict:
    ext = path.suffix.lower()
    mime = get_mime_type(path)

    if ext in TEXT_EXTENSIONS:
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {"name": path.name, "type": "error", "content": f"(Error reading file: {exc})"}
        return {"name": path.name, "type": "text", "content": content}

    try:
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError as exc:
        return {"name": path.name, "type": "error", "content": f"(Error reading file: {exc})"}

    data_uri = f"data:{mime};base64,{b64}"
    if ext in IMAGE_EXTENSIONS:
        return {"name": path.name, "type": "image", "mime": mime, "data_uri": data_uri}
    if ext == ".pdf":
        return {"name": path.name, "type": "pdf", "mime": mime, "data_uri": data_uri}
    return {"name": path.name, "type": "binary", "mime": mime, "data_uri": data_uri}


def build_run(root: Path, run_dir: Path) -> dict:
    prompt = ""
    eval_id = None

    for candidate in (run_dir / "eval_metadata.json", run_dir.parent / "eval_metadata.json"):
        if candidate.is_file():
            try:
                metadata = json.loads(candidate.read_text(encoding="utf-8"))
                prompt = str(metadata.get("prompt", "") or "")
                eval_id = metadata.get("eval_id")
            except (json.JSONDecodeError, OSError):
                pass
            if prompt:
                break

    if not prompt:
        for candidate in (run_dir / "transcript.md", run_dir / "outputs" / "transcript.md"):
            if candidate.is_file():
                try:
                    text = candidate.read_text(encoding="utf-8", errors="replace")
                    m = re.search(r"## Eval Prompt\s*\n+([\s\S]*?)(?=\n##\s|$)", text)
                    if m:
                        prompt = m.group(1).strip()
                except OSError:
                    pass
                if prompt:
                    break

    if not prompt:
        prompt = "(No prompt recorded)"

    rel = run_dir.relative_to(root).as_posix()
    run_id = rel.replace("/", "-") if rel != "." else run_dir.name

    outputs_dir = run_dir / "outputs"
    output_files: list[dict] = []
    if outputs_dir.is_dir():
        for file_path in sorted(outputs_dir.rglob("*")):
            if file_path.is_file() and file_path.name not in METADATA_FILES:
                item = embed_file(file_path)
                item["name"] = file_path.relative_to(outputs_dir).as_posix()
                output_files.append(item)

    grading = None
    for candidate in (run_dir / "grading.json", run_dir.parent / "grading.json"):
        if candidate.is_file():
            try:
                grading = json.loads(candidate.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass
            if grading:
                break

    return {
        "id": run_id,
        "prompt": prompt,
        "eval_id": eval_id,
        "outputs": output_files,
        "grading": grading,
    }


def find_runs(workspace: Path) -> list[dict]:
    runs: list[dict] = []

    def walk(current: Path) -> None:
        if not current.is_dir():
            return
        if (current / "outputs").is_dir():
            runs.append(build_run(workspace, current))
            return
        for child in sorted(current.iterdir()):
            if child.is_dir() and child.name not in SKIP_DIRS and not child.name.startswith("."):
                walk(child)

    walk(workspace)
    runs.sort(key=lambda r: (float("inf") if r["eval_id"] is None else r["eval_id"], r["id"]))
    return runs


def load_previous_workspace(previous_dir: Path) -> tuple[dict[str, str], dict[str, list[dict]]]:
    previous_feedback: dict[str, str] = {}
    previous_outputs: dict[str, list[dict]] = {}

    fb_path = previous_dir / "feedback.json"
    if fb_path.is_file():
        try:
            fb_data = json.loads(fb_path.read_text(encoding="utf-8"))
            for item in fb_data.get("reviews", []):
                run_id = item.get("run_id")
                text = str(item.get("feedback", "") or "").strip()
                if run_id and text:
                    previous_feedback[run_id] = text
        except (json.JSONDecodeError, OSError, AttributeError):
            pass

    for run in find_runs(previous_dir):
        if run.get("outputs"):
            previous_outputs[run["id"]] = run["outputs"]

    return previous_feedback, previous_outputs


def generate_html(
    workspace: Path,
    skill_name: str,
    previous_workspace: Path | None = None,
    benchmark_path: Path | None = None,
    template_path: Path = TEMPLATE_PATH,
) -> tuple[str, int]:
    if not template_path.is_file():
        raise FileNotFoundError(f"Review template not found: {template_path}")

    runs = find_runs(workspace)
    previous_feedback: dict[str, str] = {}
    previous_outputs: dict[str, list[dict]] = {}
    if previous_workspace and previous_workspace.is_dir():
        previous_feedback, previous_outputs = load_previous_workspace(previous_workspace)

    benchmark = None
    if benchmark_path and benchmark_path.is_file():
        benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))

    embedded: dict = {
        "skill_name": skill_name,
        "runs": runs,
        "previous_feedback": previous_feedback,
        "previous_outputs": previous_outputs,
    }
    if benchmark is not None:
        embedded["benchmark"] = benchmark

    template = template_path.read_text(encoding="utf-8")
    safe_json = escape_json_for_script_tag(embedded)
    html = template.replace("/*__EMBEDDED_DATA__*/", safe_json, 1)
    return html, len(runs)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a static, offline HTML eval review report (no HTTP server).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/generate_review.py ./my-skill-workspace/iteration-1 --output review.html\n"
            "  python3 scripts/generate_review.py ./ws/iteration-2 --previous-workspace ./ws/iteration-1 --skill-name my-skill -o review.html\n"
        ),
    )
    parser.add_argument("workspace", help="Path to iteration workspace containing eval run folders")
    parser.add_argument("--output", "-o", required=True, help="Output path for standalone review.html")
    parser.add_argument("--skill-name", "-n", default=None, help="Skill name displayed in header")
    parser.add_argument(
        "--previous-workspace",
        default=None,
        help="Optional previous iteration directory (loads prior outputs and feedback.json)",
    )
    parser.add_argument("--benchmark", default=None, help="Optional path to benchmark.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON summary to stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    workspace = Path(args.workspace).resolve()
    if not workspace.is_dir():
        print(f"Error: Workspace directory not found: {workspace}", file=sys.stderr)
        return 2

    prev_ws = Path(args.previous_workspace).resolve() if args.previous_workspace else None
    bench_path = Path(args.benchmark).resolve() if args.benchmark else None
    if bench_path and not bench_path.is_file():
        print(f"Error: Benchmark file not found: {bench_path}", file=sys.stderr)
        return 2

    skill_name = args.skill_name or workspace.name
    output_path = Path(args.output).resolve()

    try:
        html, run_count = generate_html(
            workspace=workspace,
            skill_name=skill_name,
            previous_workspace=prev_ws,
            benchmark_path=bench_path,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"Error: Failed to generate static review HTML: {exc}", file=sys.stderr)
        return 1

    summary = {
        "output": str(output_path),
        "skill_name": skill_name,
        "runs": run_count,
        "bytes": output_path.stat().st_size,
    }
    if args.as_json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"Wrote static offline review ({run_count} run(s), {summary['bytes']} bytes): {output_path}")
        print("Open the HTML file directly in a browser and click 'Download feedback.json' when done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
