# Constrained Cloud Sandbox Rules & Substitution Patterns

Vendor-neutral reference for designing, validating, adapting, and packaging Agent Skills for **restricted, offline, server-less, ephemeral cloud or shared sandboxes**.

## Table of Contents

1. [Universal Constrained-Sandbox Contract](#1-universal-constrained-sandbox-contract)
2. [Offline & Server-less Substitution Patterns](#2-offline--server-less-substitution-patterns)
3. [Strict File-Extension Hygiene (For Restrictive Upload Gateways)](#3-strict-file-extension-hygiene-for-restrictive-upload-gateways)
4. [Archive Layouts & Representative Hosted Platforms](#4-archive-layouts--representative-hosted-platforms)
5. [Common Upload & Execution Diagnostics](#5-common-upload--execution-diagnostics)
6. [Security & Principle of No Surprise](#6-security--principle-of-no-surprise)

---

## 1. Universal Constrained-Sandbox Contract

Skills built for shared, managed, or web-hosted agent sandboxes should satisfy the **lowest common denominator** so they run predictably without environment probing or vendor lock-in:

- **Execution model:** Single-shot (`Input → Process → Output → Exit`). Containers reset between tasks; never assume persistent local daemons, cron jobs, or background workers.
- **Network:** Treat script execution as **100% offline**. Zero `curl`, `wget`, `requests`, `urllib.request`, `pip install`, `npm install`, `uvx`, `npx`, or external LLM CLI calls (`claude -p`). If live web lookup or external workspace data is needed, let the **host agent's native tools or authorized connectors** fetch it and pass local text/files into offline scripts.
- **Ports & UI:** Never bind listening sockets, start HTTP/WebSocket servers, or call `webbrowser.open()`. Deliver outputs as chat responses, downloadable files, or **self-contained static HTML** (inline CSS + vanilla JS, zero external CDN requests).
- **Script runtime:** Default to **Python 3 standard library** (or minimal POSIX Bash). Warn and provide a fallback if a script imports any third-party library. Never prompt interactively on stdin (`input()`, `read -p`).
- **Paths:** Use relative paths from the skill root and explicit CLI arguments for input/output paths. Never hardcode machine-specific paths (`~/`, `/Users/...`, `/home/...`, `C:\...`). When editing a read-only installed skill inside a sandbox, stage edits in `/tmp/<skill-name>/`.
- **Open Spec Frontmatter (`SKILL.md`):**
  - Exact case-sensitive filename `SKILL.md` with non-empty Markdown body (≤ 500,000 chars; aim < 500 lines / ~5,000 tokens).
  - Allowed top-level keys only: `name`, `description` (required); `license`, `compatibility`, `metadata`, `allowed-tools` (optional).
  - `name`: 1–64 chars, ASCII lowercase `a-z`, `0-9`, `-`, no leading/trailing `-`, no `--`, matches directory name.
  - `description`: 1–1,024 chars, single-line inline string (no YAML `|`/`>` block scalars), no `<` or `>`, quoted when containing `:`. Front-load key triggers in the first ~200 chars for hosts with compact previews.
  - `metadata`: flat string-to-string key-value map only (no nested dicts or arrays).
  - `allowed-tools`: space-delimited string (not a YAML list).
- **Safe Package Bounds:**
  - Total package ≤ **100 MB** compressed and uncompressed (aim ≤ **10 MB** for maximum portability across stricter hosts).
  - File count ≤ **100 files**; directory nesting ≤ **10 levels**; `SKILL.md` ≤ **10 MB**.
  - Zero nested archives (`.zip`, `.tar.gz`, `.skill`) and zero OS/cache junk (`.DS_Store`, `__MACOSX/`, `Thumbs.db`, `__pycache__/`, `*.pyc`, `.git/`, `node_modules/`).

---

## 2. Offline & Server-less Substitution Patterns

When designing a new skill or adapting a local skill (`Audit / Adapt` mode), replace blocked local mechanisms with single-shot cloud equivalents and disclose any capability trade-off transparently:

| Blocked Local Pattern | Offline / Server-less Cloud Substitution | Trade-off to Disclose |
| :--- | :--- | :--- |
| **Flask / FastAPI / Express HTTP server** | Single-shot Python CLI script invoked directly per request | No persistent API endpoint |
| **Streamlit / Gradio / local Eval Viewer (`localhost:3117`)** | Generate a **self-contained static HTML file** (inline CSS + vanilla JS, zero CDNs, Blob download for exported JSON) | Static snapshot per run; user opens HTML locally |
| **React / Vite dev server** | Single self-contained HTML artifact or pre-built static HTML bundle | No live HMR dev server |
| **WebSocket / polling / background daemon (`nohup ... &`)** | Single-shot script reading/writing an explicit state file (`--state state.json`) | Turn-based progression instead of live push |
| **`pip install`, `npm install`, `uvx`, `npx`, `bunx`** | Rewrite with Python 3 standard library; if an external package is truly required, document it and provide a fallback | Avoids network failures in air-gapped sandboxes |
| **External REST API / `curl` / `requests` in script** | Move retrieval into `SKILL.md` prose using the host agent's native search or authorized connectors; keep scripts strictly offline | Depends on host agent's enabled connectors |
| **Playwright / Puppeteer / `webbrowser.open()`** | Use host agent's built-in browsing (if available) or generate static SVG/HTML/PDF artifacts without launching a browser | No headless browser scraping inside script |
| **Parallel subagent / `claude -p` optimizer loops** | Serial test execution + 6-lens inline self-reflection + offline static HTML review (`scripts/generate_review.py`) | Less automated statistical volume; compensated by worked examples and human review |
| **Heavy native engine (e.g., OpenCASCADE CAD, Docker)** | (a) Generate clean parametric source code (`.scad` / Python) for the user's local engine, OR (b) generate conceptual static HTML/SVG/WebGL preview | Explicitly state that local native compilation did not run in the sandbox |
| **Hardcoded local paths (`~/`, `/Users/`, `C:\`)** | Accept paths via CLI flags and relative paths from skill root | None (strictly improves portability) |

---

## 3. Strict File-Extension Hygiene (For Restrictive Upload Gateways)

Use `--profile strict-extensions` in `scripts/validate_skill.py` and `scripts/package_skill.py` whenever targeting hosted upload gateways that enforce a strict file-type allowlist:

### Widely Accepted Extensions
- **Documents & text:** `.md`, `.markdown`, `.txt`, `.rst`, `.rtf`, `.tex`, `.log`, `.pdf`, `.docx`, `.odt`
- **Tables & slides:** `.csv`, `.xlsx`, `.ods`, `.pptx`, `.odp`
- **Images:** `.png`, `.jpg`, `.jpeg`, `.svg`, `.gif`, `.webp`, `.ico`, `.tif`, `.heic`
- **Scripts & web:** `.py`, `.sh`, `.js`, `.ipynb`, `.html`, `.htm`, `.css` *(prefer `.py` / `.sh` when portability across Python/Bash-only sandboxes matters)*
- **Data & config:** `.json`, `.yaml`, `.yml`, `.toml`, `.xml`, `.env`

### Commonly Rejected Extensions & Files
- **Blocked source/query extensions:** `.ts`, `.tsx`, `.jsx`, `.sql`, `.php`, `.rb`, `.r`, `.cs`, `.kt`, `.kts`, `.scala`, `.swift`
- **Legacy Office & raw media:** `.doc`, `.xls`, `.ppt`, `.raw`, audio (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`), video (`.mp4`, `.mov`, `.webm`, `.avi`, `.mkv`)
- **Nested archives & binaries:** `.zip`, `.tar`, `.gz`, `.tgz`, `.bz2`, `.xz`, `.7z`, `.rar`, `.skill`, `.exe`, `.dll`, `.so`, `.dylib`, `.bin`
- **Build/cache/OS junk:** `Makefile`, `__pycache__/`, `*.pyc`, `.DS_Store`, `__MACOSX/`, `Thumbs.db`, `.git/`, `node_modules/`

*(Workaround for plain-text snippets in blocked extensions like `.sql` or `.r`: embed them in Markdown code fences inside `references/*.md`, or use `.txt`.)*

---

## 4. Archive Layouts & Representative Hosted Platforms

Hosted skill platforms agree on the open `SKILL.md` format but split on **ZIP archive layout** and a few upload limits. `scripts/package_skill.py` handles both layouts cleanly via `--layout wrapped`, `--layout flat`, or `--layout both`:

| Archive Layout | ZIP Internal Structure | Representative Platforms | Notes |
| :--- | :--- | :--- | :--- |
| **`wrapped`** (`--layout wrapped`) | `<skill-name>/SKILL.md`, `<skill-name>/scripts/...` | Claude.ai, ChatGPT, Manus, generic Agent Skills stores, unzipping into `.agents/skills/` | Rejects nested `.zip`; front-load description in first ~200 chars for compact UIs |
| **`flat`** (`--layout flat`) | `SKILL.md`, `scripts/...` directly at ZIP root | Gemini Apps, Gemini Enterprise, Perplexity, Microsoft 365 Copilot Cowork, flat-root web uploaders | Often uses `.zip` only (not `.skill`), enforces strict extension allowlists, and caps size at 10–100 MB / 100 files |

*Tip:* Packaging with `--layout both --profile strict-extensions` guarantees you produce clean, upload-ready archives for virtually any constrained cloud host from a single skill source directory.

---

## 5. Common Upload & Execution Diagnostics

| Symptom / Error | Likely Cause | Fix |
| :--- | :--- | :--- |
| `"SKILL.md not found"` on upload | Wrong ZIP layout (wrapped vs. flat root) or lowercase `skill.md` | Repackage with matching `--layout` (`flat` or `wrapped`) and verify exact `SKILL.md` casing |
| `"Invalid frontmatter"` on upload | Multi-line YAML block scalar (`|`/`>`), unquoted `: `, or unsupported top-level key (`version`, `author`, `tags`) | Run `scripts/validate_skill.py` and keep only spec keys with single-line inline `description` |
| `"Unsupported file type"` / security scan failure | Hidden `.DS_Store`, `__pycache__/`, `.pyc`, `Makefile`, nested `.zip`, or blocked extension (`.ts`, `.sql`, `.doc`) | Remove offending files and run `scripts/validate_skill.py --profile strict-extensions` |
| Script fails with connection / import error | Outbound network blocked or third-party package missing in air-gapped sandbox | Rewrite script using Python 3 stdlib only and strictly offline local file inputs |
| Script hangs until timeout | Interactive `input()` or `read -p` waiting for TTY, or launched a blocking HTTP server (`serve_forever`) | Replace interactive prompts with CLI flags; remove any server loop |
| Hosted workspace disables script execution | Environment/tier blocks executable scripts in chat mode | Include a concise manual / pure-instruction fallback in `SKILL.md` |

---

## 6. Security & Principle of No Surprise

- Never include malware, credential harvesters, exploit payloads, obfuscated code, or undocumented exfiltration.
- Never embed hidden Unicode bidi or zero-width control characters (`U+202A`–`U+202E`, `U+2066`–`U+2069`, `U+200B`–`U+200F`, mid-file `U+FEFF`). `scripts/validate_skill.py` flags these automatically.
- Ensure every bundled script's actual behavior strictly matches the skill's `description`.
