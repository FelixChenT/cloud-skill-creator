#!/usr/bin/env python3
"""Offline, zero-dependency validator for constrained cloud Agent Skills.

Checks:
  1. Agent Skills open spec frontmatter parity (case-sensitive SKILL.md,
     allowed keys, ASCII kebab-case name matching dir, single-line description,
     flat string metadata, space-delimited allowed-tools, no duplicate keys).
  2. Constrained-cloud hard invariants via Python AST + shell/JS static scan:
     - Zero outbound network calls or online package installs.
     - Zero HTTP servers, listening ports, background daemons, or browser launches.
     - Warnings for non-stdlib Python imports, interactive stdin prompts, and
       hardcoded local machine paths.
  3. Package & file hygiene:
     - Size limits (<=100 MB total, <=10 MB SKILL.md, warn >10 MB total),
       <=100 files, <=10 nesting depth, non-empty body <=500,000 chars.
     - Junk/hidden files (.DS_Store, __pycache__, *.pyc, nested archives, README.md).
     - Optional strict upload extension allowlist (--profile strict-extensions).
  4. Content & structure hygiene:
     - Unclosed Markdown code fences, broken relative references, orphan bundled
       files, hidden Unicode / Trojan-Source bidi chars, unresolved TODOs,
       body length (>500 lines / ~5,000 tokens advisory).

Uses Python 3 standard library only (no PyYAML, no network, no server).

Usage:
    python3 scripts/validate_skill.py <skill-dir> [--profile standard|strict-extensions] [--strict] [--json]

Exit codes:
    0 - Valid (no errors; warnings allowed unless --strict is set)
    1 - Validation errors found
    2 - Warnings found with --strict enabled
    3 - CLI usage error or missing skill directory
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Specification & Constrained-Cloud Constants
# ---------------------------------------------------------------------------

ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
MAX_COMPATIBILITY_LENGTH = 500
MAX_LICENSE_LENGTH = 1024
MAX_BODY_CHARS = 500_000
MAX_TOTAL_BYTES = 100 * 1024 * 1024
WARN_TOTAL_BYTES = 10 * 1024 * 1024
MAX_SKILL_MD_BYTES = 10 * 1024 * 1024
MAX_FILE_COUNT = 100
MAX_NESTING_DEPTH = 10
WARN_BODY_LINES = 500
WARN_BODY_TOKENS = 5000

NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
RESERVED_NAME_TOKENS = {"claude", "anthropic"}

IGNORED_DIRS = {".git", "evals"}
JUNK_DIRS = {"__pycache__", "node_modules", ".ipynb_checkpoints", "__MACOSX"}
JUNK_FILES = {".DS_Store", "Thumbs.db", ".Rhistory"}
JUNK_SUFFIXES = {".pyc", ".pyo", ".bak"}
EXTRANEOUS_DOCS = {
    "README.md",
    "INSTALLATION.md",
    "INSTALLATION_GUIDE.md",
    "QUICK_REFERENCE.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
}

NESTED_ARCHIVE_SUFFIXES = {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".skill"}
BINARY_EXECUTABLE_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".bin", ".o", ".a"}

STRICT_ALLOWED_EXTENSIONS = {
    # Documents & text
    ".md", ".markdown", ".txt", ".rst", ".rtf", ".tex", ".log", ".pdf", ".docx", ".odt",
    # Tables & slides
    ".csv", ".xlsx", ".ods", ".pptx", ".odp",
    # Images
    ".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".ico", ".tif", ".heic",
    # Code & scripts
    ".py", ".sh", ".js", ".ipynb",
    # Web & UI
    ".html", ".htm", ".css",
    # Data & config
    ".json", ".yaml", ".yml", ".toml", ".xml", ".env",
}
STRICT_BLOCKED_EXTENSIONS = {
    ".ts", ".tsx", ".jsx", ".sql", ".php", ".rb", ".r", ".cs", ".kt", ".kts",
    ".scala", ".swift", ".doc", ".xls", ".ppt", ".raw",
    ".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac",
    ".mp4", ".mov", ".webm", ".avi", ".mkv",
}
STRICT_BLOCKED_FILENAMES = {"Makefile", "makefile", "GNUmakefile"}

# Forbidden Python modules (root or dotted prefix)
FORBIDDEN_NETWORK_MODULES = {
    "urllib.request",
    "urllib.error",
    "http.client",
    "ftplib",
    "poplib",
    "imaplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "xmlrpc.client",
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
    "websockets",
    "websocket",
    "paramiko",
    "fabric",
    "grpc",
    "boto3",
    "botocore",
    "openai",
    "anthropic",
    "google.genai",
    "google.generativeai",
    "pycurl",
    "curl_cffi",
    "playwright",
    "selenium",
    "puppeteer",
    "pyppeteer",
}

FORBIDDEN_SERVER_MODULES = {
    "http.server",
    "socketserver",
    "wsgiref.simple_server",
    "xmlrpc.server",
    "flask",
    "fastapi",
    "uvicorn",
    "gunicorn",
    "starlette",
    "tornado",
    "streamlit",
    "gradio",
    "dash",
    "sanic",
    "quart",
    "bottle",
    "django",
    "cherrypy",
    "werkzeug.serving",
    "webbrowser",
}

FORBIDDEN_CLI_COMMANDS = {
    "curl", "wget", "pip", "pip3", "pipx", "uvx", "npm", "npx", "pnpm", "yarn",
    "bun", "bunx", "deno", "apt", "apt-get", "brew", "yum", "apk", "docker",
    "podman", "kubectl", "ssh", "scp", "rsync", "nc", "netcat", "telnet",
    "uvicorn", "gunicorn", "flask", "streamlit", "gradio", "claude", "gemini",
    "codex", "nohup",
}

HIDDEN_UNICODE_CODEPOINTS = {
    0x200B, 0x200C, 0x200D, 0x200E, 0x200F,
    0x202A, 0x202B, 0x202C, 0x202D, 0x202E,
    0x2060, 0x2066, 0x2067, 0x2068, 0x2069,
}

# Fallback stdlib set for Python 3.9 (3.10+ provides sys.stdlib_module_names)
_STDLIB_MODULES: set[str] = set(getattr(sys, "stdlib_module_names", set())) | {
    "__future__", "abc", "argparse", "array", "ast", "asyncio", "base64", "bisect",
    "builtins", "calendar", "cmath", "collections", "colorsys", "concurrent",
    "configparser", "contextlib", "copy", "csv", "ctypes", "dataclasses", "datetime",
    "decimal", "difflib", "dis", "email", "enum", "errno", "fnmatch", "fractions",
    "functools", "gc", "getopt", "glob", "gzip", "hashlib", "heapq", "hmac", "html",
    "http", "importlib", "inspect", "io", "ipaddress", "itertools", "json", "keyword",
    "linecache", "locale", "logging", "lzma", "math", "mimetypes", "numbers",
    "operator", "os", "pathlib", "pickle", "pkgutil", "platform", "plistlib", "pprint",
    "queue", "random", "re", "reprlib", "runpy", "secrets", "select", "selectors",
    "shlex", "shutil", "signal", "site", "socket", "sqlite3", "ssl", "stat",
    "statistics", "string", "struct", "subprocess", "sys", "sysconfig", "tarfile",
    "tempfile", "textwrap", "threading", "time", "timeit", "tokenize", "tomllib",
    "traceback", "types", "typing", "unicodedata", "unittest", "urllib", "uuid",
    "warnings", "weakref", "xml", "zipfile", "zipimport", "zlib", "zoneinfo",
}


# ---------------------------------------------------------------------------
# Finding Model
# ---------------------------------------------------------------------------

def make_finding(severity: str, code: str, message: str, file: str = "", line: int | None = None) -> dict:
    item: dict = {"severity": severity, "code": code, "message": message}
    if file:
        item["file"] = file
    if line is not None:
        item["line"] = line
    return item


# ---------------------------------------------------------------------------
# Zero-Dependency Strict YAML Frontmatter Parser
# ---------------------------------------------------------------------------

def parse_frontmatter(content: str) -> tuple[dict | None, str, str, list[dict]]:
    """Parse YAML frontmatter strictly without PyYAML.

    Returns (data_or_None, body, raw_frontmatter, findings).
    """
    findings: list[dict] = []
    if content.startswith("\ufeff"):
        content = content[1:]

    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        findings.append(make_finding("error", "FM001", "SKILL.md must begin with a '---' YAML frontmatter delimiter.", "SKILL.md", 1))
        return None, content, "", findings

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        findings.append(make_finding("error", "FM002", "YAML frontmatter is missing its closing '---' delimiter.", "SKILL.md", 1))
        return None, content, "", findings

    fm_lines = lines[1:end_idx]
    raw_fm = "\n".join(fm_lines)
    body = "\n".join(lines[end_idx + 1 :])

    data: dict = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        lineno = i + 2  # 1-based file line number
        i += 1

        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if line[0].isspace():
            findings.append(make_finding("error", "FM003", f"Unexpected indented line in frontmatter: {stripped!r}", "SKILL.md", lineno))
            continue

        m = re.match(r"^([A-Za-z0-9_-]+)\s*:(.*)$", line)
        if not m:
            findings.append(make_finding("error", "FM004", f"Malformed YAML line in frontmatter: {stripped!r}", "SKILL.md", lineno))
            continue

        key = m.group(1)
        rest = m.group(2).strip()

        if key in data:
            findings.append(make_finding("error", "FM005", f"Duplicate frontmatter key '{key}'.", "SKILL.md", lineno))

        # Block scalar detection (| or >)
        if re.match(r"^[|>][+-]?\d*$", rest):
            scalar_kind = rest[0]
            block_lines: list[str] = []
            has_blank = False
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    has_blank = True
                    block_lines.append("")
                    i += 1
                elif nxt[0].isspace():
                    block_lines.append(nxt.strip())
                    i += 1
                else:
                    break
            val = ("\n" if scalar_kind == "|" else " ").join(b for b in block_lines if b).strip()
            data[key] = val
            if key == "description":
                sev = "error" if (scalar_kind == "|" and has_blank) else "warning"
                findings.append(
                    make_finding(
                        sev,
                        "FM010",
                        f"Field 'description' uses YAML block scalar ({rest}); use a single-line inline string for cloud parser compatibility.",
                        "SKILL.md",
                        lineno,
                    )
                )
            else:
                findings.append(
                    make_finding(
                        "warning",
                        "FM010",
                        f"Field '{key}' uses YAML block scalar ({rest}); single-line inline strings are safest across hosted parsers.",
                        "SKILL.md",
                        lineno,
                    )
                )
            continue

        # Nested mapping or list (empty rest)
        if rest == "":
            nested_lines: list[tuple[int, str]] = []
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    i += 1
                    continue
                if nxt[0].isspace():
                    nested_lines.append((i + 2, nxt))
                    i += 1
                else:
                    break

            if not nested_lines:
                data[key] = ""
                continue

            first_text = nested_lines[0][1].lstrip()
            if first_text.startswith("- "):
                items = [re.sub(r"^\s*-\s*", "", nl).strip().strip("\"'") for _, nl in nested_lines]
                data[key] = items
            else:
                mapping: dict = {}
                base_indent = len(nested_lines[0][1]) - len(nested_lines[0][1].lstrip())
                for n_lineno, n_line in nested_lines:
                    n_indent = len(n_line) - len(n_line.lstrip())
                    n_strip = n_line.strip()
                    if not n_strip or n_strip.startswith("#"):
                        continue
                    if n_indent > base_indent:
                        mapping["__nested__"] = True
                        findings.append(
                            make_finding(
                                "error",
                                "FM012",
                                f"Nested structure inside '{key}' is not supported; use flat string key-value pairs.",
                                "SKILL.md",
                                n_lineno,
                            )
                        )
                        continue
                    nm = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", n_strip)
                    if not nm:
                        findings.append(make_finding("error", "FM004", f"Malformed nested YAML entry under '{key}': {n_strip!r}", "SKILL.md", n_lineno))
                        continue
                    mk, mv = nm.group(1), nm.group(2).strip()
                    if mv == "" or (mv.startswith("[") and mv.endswith("]")) or (mv.startswith("{") and mv.endswith("}")):
                        mapping[mk] = mv
                        findings.append(
                            make_finding(
                                "error",
                                "FM012",
                                f"'{key}.{mk}' must be a flat scalar string, not a list/object.",
                                "SKILL.md",
                                n_lineno,
                            )
                        )
                    else:
                        mapping[mk] = _unquote_scalar(mv)
                data[key] = mapping
            continue

        # Inline scalar
        is_quoted = (rest.startswith('"') and rest.endswith('"') and len(rest) >= 2) or (
            rest.startswith("'") and rest.endswith("'") and len(rest) >= 2
        )
        if not is_quoted:
            if (rest.startswith("[") and rest.endswith("]")) or (rest.startswith("{") and rest.endswith("}")):
                data[key] = [x.strip().strip("\"'") for x in rest[1:-1].split(",") if x.strip()]
                continue
            if ": " in rest and key in ("name", "description", "compatibility", "license"):
                findings.append(
                    make_finding(
                        "warning",
                        "FM011",
                        f"Unquoted ': ' in '{key}' can break YAML parsers; wrap the value in double quotes.",
                        "SKILL.md",
                        lineno,
                    )
                )
        data[key] = _unquote_scalar(rest)

    return data, body, raw_fm, findings


def _unquote_scalar(raw: str) -> str:
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        return raw[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        return raw[1:-1].replace("''", "'")
    return raw


# ---------------------------------------------------------------------------
# Frontmatter Validation
# ---------------------------------------------------------------------------

def validate_frontmatter(data: dict, skill_dir: Path) -> list[dict]:
    findings: list[dict] = []

    unknown = sorted(set(data.keys()) - ALLOWED_FRONTMATTER_KEYS)
    if unknown:
        findings.append(
            make_finding(
                "error",
                "FM006",
                f"Unsupported top-level frontmatter key(s): {', '.join(unknown)}. "
                f"Allowed: {', '.join(sorted(ALLOWED_FRONTMATTER_KEYS))}. Move custom fields under 'metadata:'.",
                "SKILL.md",
            )
        )

    # name
    if "name" not in data:
        findings.append(make_finding("error", "FM007", "Required frontmatter field 'name' is missing.", "SKILL.md"))
    else:
        name = data["name"]
        if not isinstance(name, str) or not name.strip():
            findings.append(make_finding("error", "FM008", "'name' must be a non-empty string.", "SKILL.md"))
        else:
            name = name.strip()
            if len(name) > MAX_NAME_LENGTH:
                findings.append(make_finding("error", "FM009", f"'name' exceeds {MAX_NAME_LENGTH} chars ({len(name)}).", "SKILL.md"))
            if not NAME_RE.match(name) or "--" in name:
                findings.append(
                    make_finding(
                        "error",
                        "FM009",
                        f"'name' ({name!r}) must be ASCII lowercase kebab-case (a-z, 0-9, single hyphens; no leading/trailing hyphen).",
                        "SKILL.md",
                    )
                )
            if name != skill_dir.name:
                findings.append(
                    make_finding(
                        "error",
                        "FM013",
                        f"Frontmatter name '{name}' must match parent directory name '{skill_dir.name}'.",
                        "SKILL.md",
                    )
                )
            parts = set(name.split("-"))
            reserved_hit = sorted(parts & RESERVED_NAME_TOKENS)
            if reserved_hit:
                findings.append(
                    make_finding(
                        "warning",
                        "FM014",
                        f"Skill name contains reserved vendor token(s): {', '.join(reserved_hit)}.",
                        "SKILL.md",
                    )
                )

    # description
    if "description" not in data:
        findings.append(make_finding("error", "FM007", "Required frontmatter field 'description' is missing.", "SKILL.md"))
    else:
        desc = data["description"]
        if not isinstance(desc, str) or not desc.strip():
            findings.append(make_finding("error", "FM008", "'description' must be a non-empty string.", "SKILL.md"))
        else:
            desc = desc.strip()
            if "\n" in desc:
                findings.append(make_finding("error", "FM010", "'description' must be a single line (no embedded newlines).", "SKILL.md"))
            if "<" in desc or ">" in desc:
                findings.append(make_finding("error", "FM015", "'description' cannot contain angle brackets ('<' or '>').", "SKILL.md"))
            if len(desc) > MAX_DESCRIPTION_LENGTH:
                findings.append(
                    make_finding("error", "FM016", f"'description' exceeds {MAX_DESCRIPTION_LENGTH} chars ({len(desc)}).", "SKILL.md")
                )
            if re.match(r"^(I |We |You )", desc):
                findings.append(
                    make_finding("warning", "FM017", "Write 'description' in third person rather than first/second person ('I'/'You').", "SKILL.md")
                )

    # compatibility
    if "compatibility" in data:
        compat = data["compatibility"]
        if not isinstance(compat, str) or not compat.strip():
            findings.append(make_finding("error", "FM018", "'compatibility' must be a non-empty string.", "SKILL.md"))
        elif len(compat) > MAX_COMPATIBILITY_LENGTH:
            findings.append(
                make_finding("error", "FM018", f"'compatibility' exceeds {MAX_COMPATIBILITY_LENGTH} chars ({len(compat)}).", "SKILL.md")
            )

    # license
    if "license" in data:
        lic = data["license"]
        if not isinstance(lic, str) or not lic.strip():
            findings.append(make_finding("error", "FM019", "'license' must be a non-empty string when specified.", "SKILL.md"))
        elif len(lic) > MAX_LICENSE_LENGTH:
            findings.append(make_finding("error", "FM019", f"'license' exceeds {MAX_LICENSE_LENGTH} chars ({len(lic)}).", "SKILL.md"))

    # allowed-tools
    if "allowed-tools" in data and not isinstance(data["allowed-tools"], str):
        findings.append(
            make_finding("error", "FM020", "'allowed-tools' must be a space-delimited string, not a YAML list.", "SKILL.md")
        )

    # metadata
    if "metadata" in data and not isinstance(data["metadata"], dict):
        findings.append(make_finding("error", "FM012", "'metadata' must be a flat string-to-string YAML mapping.", "SKILL.md"))

    return findings


# ---------------------------------------------------------------------------
# Static Code Audit: Constrained-Cloud Invariants (Offline + No Server)
# ---------------------------------------------------------------------------

def _module_matches(mod_name: str, forbidden_set: set[str]) -> str | None:
    if mod_name in forbidden_set:
        return mod_name
    for forbidden in forbidden_set:
        if mod_name.startswith(forbidden + "."):
            return forbidden
    return None


def _extract_command_tokens(node: ast.AST) -> list[str]:
    """Extract constant command strings from subprocess/os.system arguments."""
    tokens: list[str] = []
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        # Split simple shell command strings
        for piece in re.split(r"[;&|\n]+", node.value):
            parts = piece.strip().split()
            if parts:
                tokens.append(Path(parts[0]).name)
                if len(parts) >= 3 and parts[0] in ("python", "python3") and parts[1] == "-m":
                    tokens.append(parts[2])
    elif isinstance(node, (ast.List, ast.Tuple)) and node.elts:
        first = node.elts[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            tokens.append(Path(first.value).name)
        if (
            len(node.elts) >= 3
            and isinstance(node.elts[1], ast.Constant)
            and node.elts[1].value == "-m"
            and isinstance(node.elts[2], ast.Constant)
            and isinstance(node.elts[2].value, str)
        ):
            tokens.append(node.elts[2].value)
    return tokens


def audit_python_file(path: Path, rel_path: str, local_modules: set[str]) -> list[dict]:
    findings: list[dict] = []
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [make_finding("error", "PY000", "Python script is not valid UTF-8.", rel_path)]

    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        return [make_finding("error", "PY001", f"Python syntax error: {exc.msg}", rel_path, exc.lineno)]

    socket_imported = False
    imported_third_party: set[str] = set()
    assigned_cmds: dict[str, list[str]] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            toks = _extract_command_tokens(node.value)
            if toks:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        assigned_cmds[tgt.id] = toks
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            toks = _extract_command_tokens(node.value)
            if toks:
                assigned_cmds[node.target.id] = toks

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name
                root = mod.split(".")[0]
                if root == "socket":
                    socket_imported = True
                net_hit = _module_matches(mod, FORBIDDEN_NETWORK_MODULES)
                srv_hit = _module_matches(mod, FORBIDDEN_SERVER_MODULES)
                if net_hit:
                    findings.append(
                        make_finding("error", "CL001", f"Forbidden network/online import '{mod}' (scripts must run strictly offline).", rel_path, node.lineno)
                    )
                elif srv_hit:
                    findings.append(
                        make_finding("error", "CL002", f"Forbidden server/browser import '{mod}' (cloud skills cannot start servers or open browsers).", rel_path, node.lineno)
                    )
                elif root not in _STDLIB_MODULES and root not in local_modules:
                    imported_third_party.add(root)

        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                continue  # relative local import
            base = node.module or ""
            root = base.split(".")[0] if base else ""
            if root == "socket":
                socket_imported = True
            targets = [base] + [f"{base}.{alias.name}" if base else alias.name for alias in node.names]
            matched_forbidden = False
            for target in targets:
                net_hit = _module_matches(target, FORBIDDEN_NETWORK_MODULES)
                srv_hit = _module_matches(target, FORBIDDEN_SERVER_MODULES)
                if net_hit:
                    findings.append(
                        make_finding("error", "CL001", f"Forbidden network/online import '{target}' (scripts must run strictly offline).", rel_path, node.lineno)
                    )
                    matched_forbidden = True
                    break
                if srv_hit:
                    findings.append(
                        make_finding("error", "CL002", f"Forbidden server/browser import '{target}' (cloud skills cannot start servers or open browsers).", rel_path, node.lineno)
                    )
                    matched_forbidden = True
                    break
            if not matched_forbidden and root and root not in _STDLIB_MODULES and root not in local_modules:
                imported_third_party.add(root)

        elif isinstance(node, ast.Call):
            func_name = _dotted_call_name(node.func)

            # Dynamic import check
            if func_name in ("__import__", "importlib.import_module") and node.args:
                arg0 = node.args[0]
                if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                    mod = arg0.value
                    if _module_matches(mod, FORBIDDEN_NETWORK_MODULES):
                        findings.append(make_finding("error", "CL001", f"Forbidden dynamic network import '{mod}'.", rel_path, node.lineno))
                    elif _module_matches(mod, FORBIDDEN_SERVER_MODULES):
                        findings.append(make_finding("error", "CL002", f"Forbidden dynamic server/browser import '{mod}'.", rel_path, node.lineno))

            # Interactive input() warning
            if func_name == "input":
                findings.append(
                    make_finding("warning", "CL004", "Interactive input() call will hang in non-interactive cloud sandboxes; accept CLI flags instead.", rel_path, node.lineno)
                )

            # Server / socket binding calls
            if isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr == "serve_forever":
                    findings.append(make_finding("error", "CL002", "Blocking server loop '.serve_forever()' is forbidden in server-less cloud skills.", rel_path, node.lineno))
                elif socket_imported and attr in ("bind", "listen", "create_server"):
                    findings.append(make_finding("error", "CL002", f"Socket listening call '.{attr}()' is forbidden in server-less cloud skills.", rel_path, node.lineno))
                elif socket_imported and attr in ("connect", "connect_ex", "create_connection"):
                    findings.append(make_finding("error", "CL001", f"Outbound socket call '.{attr}()' is forbidden in offline cloud skills.", rel_path, node.lineno))

            # Subprocess / os.system invoking forbidden network or server CLI tools
            if func_name in (
                "os.system",
                "os.popen",
                "subprocess.run",
                "subprocess.Popen",
                "subprocess.call",
                "subprocess.check_call",
                "subprocess.check_output",
            ) and node.args:
                arg0 = node.args[0]
                cmd_tokens = _extract_command_tokens(arg0)
                if not cmd_tokens and isinstance(arg0, ast.Name):
                    cmd_tokens = assigned_cmds.get(arg0.id, [])
                for cmd_tok in cmd_tokens:
                    if cmd_tok in FORBIDDEN_CLI_COMMANDS or _module_matches(cmd_tok, FORBIDDEN_SERVER_MODULES):
                        code = "CL002" if cmd_tok in {"uvicorn", "gunicorn", "flask", "streamlit", "gradio", "nohup", "http.server"} else "CL001"
                        findings.append(
                            make_finding(
                                "error",
                                code,
                                f"Subprocess invokes forbidden online/server command '{cmd_tok}'.",
                                rel_path,
                                node.lineno,
                            )
                        )

    for pkg in sorted(imported_third_party):
        findings.append(
            make_finding(
                "warning",
                "CL003",
                f"Non-stdlib Python import '{pkg}' detected; verify it is pre-installed or replace with Python 3 standard library for maximum portability.",
                rel_path,
            )
        )

    return findings


def _dotted_call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


SHELL_NET_RE = re.compile(
    r"(?:^|[;&|(\s])(?:curl|wget|pip3?\s+install|npm\s+(?:i|install)|npx|uvx|bunx|deno\s+run|apt-get\s+install|brew\s+install|claude\s+-p)\b"
)
SHELL_SERVER_RE = re.compile(
    r"(?:^|[;&|(\s])(?:python3?\s+-m\s+http\.server|uvicorn|gunicorn|flask\s+run|streamlit\s+run|nohup\b.*&\s*$|nc\s+-l)"
)
SHELL_INTERACTIVE_RE = re.compile(r"(?:^|[;&|\s])read\s+-[a-zA-Z]*p\b")

JS_NET_RE = re.compile(r"\b(?:fetch\s*\(|axios\b|http\.request\s*\(|https\.request\s*\(|https\.get\s*\(|WebSocket\b)")
JS_SERVER_RE = re.compile(r"\b(?:http\.createServer|https\.createServer|net\.createServer|express\s*\(|\.listen\s*\()")


def audit_shell_or_js_file(path: Path, rel_path: str) -> list[dict]:
    findings: list[dict] = []
    ext = path.suffix.lower()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return [make_finding("error", "SC000", "Script is not valid UTF-8.", rel_path)]

    for lineno, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if ext in (".sh", ".bash"):
            if stripped.startswith("#"):
                continue
            code_line = stripped.split(" #", 1)[0]
            if SHELL_NET_RE.search(code_line):
                findings.append(make_finding("error", "CL001", "Shell script contains forbidden network/online package command.", rel_path, lineno))
            if SHELL_SERVER_RE.search(code_line):
                findings.append(make_finding("error", "CL002", "Shell script starts a forbidden server or background daemon.", rel_path, lineno))
            if SHELL_INTERACTIVE_RE.search(code_line):
                findings.append(make_finding("warning", "CL004", "Interactive 'read -p' will hang in non-interactive cloud sandboxes.", rel_path, lineno))
        elif ext in (".js", ".mjs", ".cjs"):
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if JS_NET_RE.search(stripped):
                findings.append(make_finding("error", "CL001", "JavaScript file contains forbidden outbound network call.", rel_path, lineno))
            if JS_SERVER_RE.search(stripped):
                findings.append(make_finding("error", "CL002", "JavaScript file starts a forbidden HTTP/network server.", rel_path, lineno))

    return findings


# ---------------------------------------------------------------------------
# Markdown Content, Reference, Unicode & Hygiene Checks
# ---------------------------------------------------------------------------

def strip_fenced_code_blocks(text: str) -> tuple[str, bool]:
    """Return text with fenced code block lines blanked out, and whether any fence was left unclosed."""
    out_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in text.splitlines():
        m = re.match(r"^\s*(`{3,}|~{3,})", line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                out_lines.append("")
                continue
            elif marker[0] == fence_char and len(marker) >= fence_len and line.strip() == marker:
                in_fence = False
                out_lines.append("")
                continue
        out_lines.append("" if in_fence else line)

    return "\n".join(out_lines), in_fence


def extract_relative_refs(body_no_fences: str) -> list[tuple[int, str]]:
    """Find relative references to bundled files (markdown links + inline code paths)."""
    refs: list[tuple[int, str]] = []
    link_re = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)")
    code_ref_re = re.compile(r"`((?:\./)?(?:scripts|references|assets)/[A-Za-z0-9_./-]+)`")

    for lineno, line in enumerate(body_no_fences.splitlines(), start=1):
        for m in link_re.finditer(line):
            target = m.group(1).strip().strip("<>")
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if clean and "..." not in clean and not any(ch in clean for ch in ("*", "{", "}", "<", ">")):
                refs.append((lineno, clean))
        for m in code_ref_re.finditer(line):
            target = m.group(1).strip()
            if not target.endswith("/") and "..." not in target and not any(ch in target for ch in ("*", "{", "}", "<", ">")):
                refs.append((lineno, target))

    return refs


def check_hidden_unicode(text: str, rel_path: str) -> list[dict]:
    findings: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for col, ch in enumerate(line):
            cp = ord(ch)
            if cp in HIDDEN_UNICODE_CODEPOINTS or (cp == 0xFEFF and (lineno > 1 or col > 0)):
                findings.append(
                    make_finding("error", "SEC001", f"Hidden/bidi Unicode control character U+{cp:04X} detected.", rel_path, lineno)
                )
                break
    return findings


# ---------------------------------------------------------------------------
# Main Skill Validator
# ---------------------------------------------------------------------------

def validate_skill(
    skill_dir: Path,
    profile: str = "standard",
    skip_orphans: bool = False,
) -> dict:
    """Validate a skill directory and return a structured result dict."""
    skill_dir = skill_dir.resolve()
    findings: list[dict] = []

    if not skill_dir.exists() or not skill_dir.is_dir():
        findings.append(make_finding("error", "ST001", f"Skill directory does not exist: {skill_dir}"))
        return _build_result(skill_dir, profile, findings, {})

    # Case-sensitive check for SKILL.md (prevents macOS/Windows skill.md false passes)
    root_entries = {entry.name for entry in skill_dir.iterdir()}
    if "SKILL.md" not in root_entries:
        lower_matches = [e for e in root_entries if e.lower() == "skill.md"]
        if lower_matches:
            findings.append(
                make_finding("error", "ST002", f"Found '{lower_matches[0]}', but filename must be exact uppercase 'SKILL.md'.")
            )
        else:
            findings.append(make_finding("error", "ST002", "Required file 'SKILL.md' not found in skill root."))
        return _build_result(skill_dir, profile, findings, {})

    skill_md_path = skill_dir / "SKILL.md"
    skill_md_bytes = skill_md_path.stat().st_size
    if skill_md_bytes > MAX_SKILL_MD_BYTES:
        findings.append(
            make_finding("error", "PK001", f"SKILL.md exceeds 10 MB limit ({skill_md_bytes / (1024 * 1024):.2f} MB).", "SKILL.md")
        )

    try:
        raw_content = skill_md_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        findings.append(make_finding("error", "ST003", "SKILL.md is not valid UTF-8.", "SKILL.md"))
        return _build_result(skill_dir, profile, findings, {})

    findings.extend(check_hidden_unicode(raw_content, "SKILL.md"))

    fm_data, body, _, fm_parse_findings = parse_frontmatter(raw_content)
    findings.extend(fm_parse_findings)
    if fm_data is not None:
        findings.extend(validate_frontmatter(fm_data, skill_dir))

    # Body checks
    body_stripped = body.strip()
    body_lines = body.splitlines()
    est_tokens = max(1, len(body) // 4) if body_stripped else 0
    if not body_stripped:
        findings.append(make_finding("error", "BD001", "SKILL.md Markdown body must not be empty.", "SKILL.md"))
    else:
        if len(body) > MAX_BODY_CHARS:
            findings.append(
                make_finding("error", "BD002", f"SKILL.md body exceeds {MAX_BODY_CHARS:,} characters ({len(body):,}).", "SKILL.md")
            )
        if len(body_lines) > WARN_BODY_LINES:
            findings.append(
                make_finding("warning", "BD003", f"SKILL.md body is {len(body_lines)} lines (recommended <= {WARN_BODY_LINES}); move details to references/.", "SKILL.md")
            )
        if est_tokens > WARN_BODY_TOKENS:
            findings.append(
                make_finding("warning", "BD004", f"SKILL.md body is ~{est_tokens:,} tokens (recommended <= {WARN_BODY_TOKENS:,}).", "SKILL.md")
            )

    body_no_fences, unclosed_fence = strip_fenced_code_blocks(body)
    if unclosed_fence:
        findings.append(make_finding("error", "BD005", "Unclosed Markdown code fence detected in SKILL.md.", "SKILL.md"))

    # Hardcoded local path warning in SKILL.md (outside fenced examples)
    if re.search(r"(?:/Users/[A-Za-z0-9._-]+|C:\\Users\\|/home/[A-Za-z0-9._-]+)", body_no_fences):
        findings.append(
            make_finding("warning", "CL005", "Hardcoded local user path detected in SKILL.md; use relative paths or CLI arguments.", "SKILL.md")
        )

    # Walk skill directory for package hygiene, scripts, references, and assets
    packaged_files: list[Path] = []
    local_py_modules: set[str] = set()
    total_bytes = 0
    max_depth = 0

    for root, dirs, files in os.walk(skill_dir):
        root_path = Path(root)
        rel_root = root_path.relative_to(skill_dir)

        # Skip ignored dirs completely (.git, evals)
        pruned_dirs: list[str] = []
        for d in sorted(dirs):
            if d in IGNORED_DIRS:
                continue
            if d in JUNK_DIRS:
                rel_d = (rel_root / d).as_posix() if rel_root != Path(".") else d
                findings.append(make_finding("error", "PK004", f"Junk/build directory '{rel_d}/' must be removed before packaging.", rel_d))
                continue
            pruned_dirs.append(d)
        dirs[:] = pruned_dirs

        for fname in sorted(files):
            fpath = root_path / fname
            rel = fpath.relative_to(skill_dir)
            rel_posix = rel.as_posix()
            depth = len(rel.parts) - 1
            if depth > max_depth:
                max_depth = depth

            if fname in JUNK_FILES or fpath.suffix.lower() in JUNK_SUFFIXES:
                findings.append(make_finding("error", "PK004", f"Hidden/cache file '{rel_posix}' must be removed.", rel_posix))
                continue

            if rel.parent == Path(".") and fname in EXTRANEOUS_DOCS:
                findings.append(
                    make_finding("warning", "ST004", f"Extraneous human-facing file '{fname}' inside skill folder; keep docs outside the skill.", rel_posix)
                )

            packaged_files.append(fpath)
            total_bytes += fpath.stat().st_size

            if fpath.suffix.lower() == ".py":
                local_py_modules.add(fpath.stem)
                if len(rel.parts) > 1:
                    local_py_modules.add(rel.parts[0])

    if len(packaged_files) > MAX_FILE_COUNT:
        findings.append(
            make_finding("error", "PK002", f"Skill has {len(packaged_files)} files, exceeding the {MAX_FILE_COUNT}-file limit.")
        )
    if total_bytes > MAX_TOTAL_BYTES:
        findings.append(
            make_finding("error", "PK003", f"Total package size is {total_bytes / (1024 * 1024):.2f} MB (max 100 MB).")
        )
    elif total_bytes > WARN_TOTAL_BYTES:
        findings.append(
            make_finding("warning", "PK003", f"Total package size is {total_bytes / (1024 * 1024):.2f} MB (some stricter cloud hosts cap at 10 MB).")
        )
    if max_depth > MAX_NESTING_DEPTH:
        findings.append(
            make_finding("error", "PK005", f"Directory nesting depth is {max_depth} (max {MAX_NESTING_DEPTH} levels).")
        )

    # Per-file checks (extensions, archives, code audit, unresolved TODOs, hidden unicode)
    for fpath in packaged_files:
        rel_posix = fpath.relative_to(skill_dir).as_posix()
        ext = fpath.suffix.lower()

        if ext in NESTED_ARCHIVE_SUFFIXES:
            findings.append(
                make_finding("error", "PK006", f"Nested archive '{rel_posix}' is rejected by cloud skill uploaders.", rel_posix)
            )
        elif ext in BINARY_EXECUTABLE_SUFFIXES:
            findings.append(
                make_finding("error", "PK007", f"Compiled binary '{rel_posix}' is not portable or allowed in cloud sandboxes.", rel_posix)
            )
        elif profile == "strict-extensions":
            if fpath.name in STRICT_BLOCKED_FILENAMES or ext in STRICT_BLOCKED_EXTENSIONS or (ext and ext not in STRICT_ALLOWED_EXTENSIONS):
                findings.append(
                    make_finding(
                        "error",
                        "PK008",
                        f"File '{rel_posix}' uses an extension/name blocked under strict-extensions profile.",
                        rel_posix,
                    )
                )
        else:
            if fpath.name in STRICT_BLOCKED_FILENAMES or ext in STRICT_BLOCKED_EXTENSIONS:
                findings.append(
                    make_finding(
                        "warning",
                        "PK008",
                        f"File '{rel_posix}' is rejected by strict cloud upload gateways (e.g. .ts/.sql/legacy Office/media/Makefile).",
                        rel_posix,
                    )
                )

        # Static offline & no-server audit on scripts
        if ext == ".py":
            findings.extend(audit_python_file(fpath, rel_posix, local_py_modules))
        elif ext in (".sh", ".bash", ".js", ".mjs", ".cjs"):
            findings.extend(audit_shell_or_js_file(fpath, rel_posix))

        # Text hygiene (TODOs + hidden unicode)
        if ext in (".md", ".markdown", ".txt", ".py", ".sh", ".js", ".json", ".yaml", ".yml", ".html"):
            try:
                text = fpath.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if rel_posix != "SKILL.md":
                findings.extend(check_hidden_unicode(text, rel_posix))
            # Check for unresolved TODO placeholders in non-asset-template files
            if not rel_posix.startswith("assets/"):
                for lineno, line in enumerate(text.splitlines(), start=1):
                    if re.search(r"\bTODO:\s", line) or "[TODO" in line:
                        # Avoid flagging prose mentioning the literal check itself in quotes/backticks
                        stripped_quotes = re.sub(r"`[^`]*`|\"[^\"]*\"|'[^']*'", "", line)
                        if re.search(r"\bTODO:\s", stripped_quotes) or "[TODO" in stripped_quotes:
                            findings.append(
                                make_finding("warning", "HY001", f"Unresolved TODO placeholder in '{rel_posix}'.", rel_posix, lineno)
                            )
                            break

    # Relative reference resolution & orphan detection
    referenced_rel_paths: set[str] = set()
    fm_line_offset = len(raw_content.splitlines()) - len(body_lines)
    for rel_lineno, ref in extract_relative_refs(body_no_fences):
        if ref.startswith("/"):
            findings.append(
                make_finding("warning", "REF002", f"Absolute path '{ref}' in SKILL.md; use skill-relative paths.", "SKILL.md", fm_line_offset + rel_lineno)
            )
            continue
        target = (skill_dir / ref).resolve()
        try:
            rel_target = target.relative_to(skill_dir).as_posix()
        except ValueError:
            findings.append(
                make_finding("error", "REF003", f"Path traversal reference '{ref}' escapes the skill directory.", "SKILL.md", fm_line_offset + rel_lineno)
            )
            continue
        if not target.exists():
            findings.append(
                make_finding("error", "REF001", f"Broken relative reference '{ref}' does not exist in skill directory.", "SKILL.md", fm_line_offset + rel_lineno)
            )
        else:
            referenced_rel_paths.add(rel_target)

    if not skip_orphans:
        for fpath in packaged_files:
            rel_posix = fpath.relative_to(skill_dir).as_posix()
            if rel_posix == "SKILL.md":
                continue
            if rel_posix.startswith(("scripts/", "references/", "assets/")) and fpath.name != "__init__.py":
                # Accept direct reference OR mention of filename/subpath anywhere in SKILL.md
                if rel_posix not in referenced_rel_paths and rel_posix not in body:
                    findings.append(
                        make_finding("warning", "REF004", f"Bundled file '{rel_posix}' is never referenced from SKILL.md.", rel_posix)
                    )

    stats = {
        "file_count": len(packaged_files),
        "total_bytes": total_bytes,
        "skill_md_lines": len(body_lines),
        "estimated_body_tokens": est_tokens,
        "max_depth": max_depth,
    }
    return _build_result(skill_dir, profile, findings, stats)


def _build_result(skill_dir: Path, profile: str, findings: list[dict], stats: dict) -> dict:
    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    return {
        "skill_dir": str(skill_dir),
        "profile": profile,
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "stats": stats,
        "findings": findings,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate an Agent Skill against open-spec and constrained-cloud (offline, server-less) rules.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 scripts/validate_skill.py ./my-skill\n"
            "  python3 scripts/validate_skill.py ./my-skill --profile strict-extensions --strict\n"
            "  python3 scripts/validate_skill.py ./my-skill --json\n"
        ),
    )
    parser.add_argument("skill_directory", help="Path to the skill folder containing SKILL.md")
    parser.add_argument(
        "--profile",
        choices=("standard", "strict-extensions"),
        default="standard",
        help="Validation profile: 'standard' (default) or 'strict-extensions' (restrictive host allowlist)",
    )
    parser.add_argument("--strict", action="store_true", help="Exit with code 2 if any warnings are present")
    parser.add_argument("--skip-orphans", action="store_true", help="Do not warn on unreferenced files in scripts/references/assets")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    skill_dir = Path(args.skill_directory)
    if not skill_dir.exists():
        print(f"Error: Skill directory not found: {skill_dir}", file=sys.stderr)
        return 3

    result = validate_skill(skill_dir, profile=args.profile, skip_orphans=args.skip_orphans)

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        stats = result["stats"]
        status = "PASS" if result["valid"] else "FAIL"
        print(f"[{status}] {skill_dir} (profile={args.profile})")
        if stats:
            kb = stats["total_bytes"] / 1024
            print(
                f"  Files: {stats['file_count']} | Size: {kb:.1f} KB | "
                f"Body: {stats['skill_md_lines']} lines (~{stats['estimated_body_tokens']} tokens) | "
                f"Max depth: {stats['max_depth']}"
            )
        for item in result["findings"]:
            tag = "ERR " if item["severity"] == "error" else "WARN"
            loc = item.get("file", "")
            if item.get("line") is not None:
                loc = f"{loc}:{item['line']}"
            loc_str = f" ({loc})" if loc else ""
            print(f"  {tag} [{item['code']}]{loc_str}: {item['message']}")
        print(f"Summary: {result['error_count']} error(s), {result['warning_count']} warning(s).")

    if result["error_count"] > 0:
        return 1
    if args.strict and result["warning_count"] > 0:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
