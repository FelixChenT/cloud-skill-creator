---
name: cloud-skill-creator
description: Create, update, audit, validate, and package Agent Skills built for constrained, offline, server-less cloud or shared sandbox environments. Use when the user asks to "create a skill", "build a cloud skill", "turn this workflow into a skill", "adapt a local skill for a restricted sandbox", "fix a skill upload error", "package a skill zip", or write and improve a SKILL.md with offline scripts and templates. Do NOT use for one-off prompts or skills that intentionally require local servers, persistent ports, or live external API daemons.
license: MIT
---

# Cloud Skill Creator

Build, refine, audit, and package full-strength Agent Skills for **constrained, managed, or shared cloud sandboxes**—ephemeral environments without internet access, exposed ports, persistent daemons, or unrestricted host tooling.

Every skill built with this workflow follows a single-shot execution model: **Input → Process → Output → Exit**. All bundled helper scripts in `scripts/` use only the Python 3 standard library, and every script step has a plain manual fallback if a host disables script execution.

## Hard Constrained-Cloud Invariants

Design around these invariants from the start instead of patching failures at upload or runtime:

1. **No internet access inside scripts.** Constrained cloud sandboxes block or break script egress (`curl`, `wget`, `requests`, `urllib.request`, `pip install`, `npm install`, `uvx`, `npx`, external CLI calls like `claude -p`). Keep scripts strictly offline on local inputs. When a task needs live web data or external workspace data, instruct the **host agent's native search or authorized connectors** in `SKILL.md` prose, then pass retrieved inputs to offline scripts.
2. **No servers, listening ports, or background daemons.** Shared/managed sandboxes do not expose `localhost` ports to the user's browser and reclaim containers after each task. Never launch HTTP servers (`http.server`, Flask, FastAPI, Streamlit, Vite), bind sockets, run background daemons (`nohup ... &`), or call `webbrowser.open()`. Deliver results inline in chat, as downloadable files, or as **self-contained static HTML** (inline CSS/JS, zero external CDNs).
3. **Bundle offline scripts and templates when precision matters.** Exact math, parsing, format conversion, validation, and repetitive boilerplate belong in tested Python 3 stdlib scripts (`scripts/`) and templates (`assets/`) rather than fragile in-head LLM arithmetic.
4. **Stay portable and upload-clean.** Follow the open Agent Skills specification strictly (only allowed YAML keys, single-line inline `description`, clean file types, zero hidden/cache junk, no hardcoded local paths, and clean archive packaging). Read `references/cloud-constraints.md` for exact limits, substitution patterns, and archive layouts.

## Choose Your Mode

Identify where the user is starting and jump straight into the matching track:

- **Create** — Build a new cloud skill from scratch or extract a proven workflow from the current conversation ("turn this into a skill"). Follow steps 1–9 below.
- **Update / Improve** — Edit an existing skill. Preserve its original `name` and directory name (no `-v2` suffix). If the installed skill path is read-only, copy it to `/tmp/<skill-name>/`, edit there, then run steps 6–9.
- **Adapt / Audit** — Convert or audit an existing local skill for a restricted cloud sandbox. Run `scripts/validate_skill.py` first to inventory every network, server, dependency, frontmatter, and file-type blocker, consult `references/cloud-constraints.md` to choose offline/static substitutions, report any capability trade-offs transparently, then refactor and run steps 6–9.

## Creation Workflow

Track progress explicitly for multi-step builds:

```markdown
- [ ] Step 1: Capture intent and verify skill fit
- [ ] Step 2: Check constrained-cloud feasibility and select substitutions
- [ ] Step 3: Discover existing skills (update over create)
- [ ] Step 4: Plan reusable scripts, references, and assets
- [ ] Step 5: Scaffold the skill folder
- [ ] Step 6: Implement resources, smoke-test scripts, and write SKILL.md
- [ ] Step 7: Validate strictly against offline/server-less rules
- [ ] Step 8: Self-reflect, run test cases, and review outputs (no server)
- [ ] Step 9: Package upload-ready ZIP(s) and deliver with test prompts
```

### Step 1: Capture Intent and Verify Fit

If the current conversation already demonstrates a working workflow, extract the steps, user corrections, input/output shapes, and edge cases from conversation history first and confirm with the user.

Otherwise, clarify only what is missing (ask at most 1–2 concise questions at a time; propose concrete examples and let the user refine rather than interrogating):

1. **Goal:** What recurring job should the skill handle? (Skip creating a skill for one-off tasks or things the agent already handles well unguided.)
2. **Triggers:** What concrete user phrases, file types, or contexts should activate it?
3. **Deliverable:** Inline response, structured document, data file (CSV/JSON/PDF/DOCX/XLSX), or self-contained static HTML?
4. **Archive / host constraints (optional):** Does the target host enforce a strict file-extension allowlist or flat-root ZIP layout? (Default: **maximally portable** across standard and strict cloud hosts.)

Calibrate vocabulary to the user: briefly define terms like "frontmatter" or "assertions" if the user is non-technical.

### Step 2: Check Cloud Feasibility and Substitutions

Before designing the folder, check whether any part of the user's request relies on blocked capabilities (servers, live web previews, outbound script APIs, runtime package installs, or heavy native binaries like CAD kernels or browsers).

- If clean, continue to Step 3.
- If a requirement hits a sandbox boundary, read `references/cloud-constraints.md` ("Offline & Server-less Substitution Patterns") and propose the highest-value constrained-cloud alternative (e.g., self-contained static HTML instead of Streamlit; parametric `.scad`/Python source export instead of a local CAD daemon; host-agent native search + offline Python script instead of `requests`). State any functionality loss plainly before writing code.

### Step 3: Discover Existing Skills (Update Over Create)

When a skills directory exists, check for overlapping skills before creating a new one—near-duplicates dilute triggering and drift out of sync:

```bash
python3 scripts/discover_skills.py "<proposed name or one-line intent>" --skills-dir <skills-dir>
```

*(Manual fallback: list the skills directory and skim each `SKILL.md`'s `name` and `description`.)*

- **Same capability, broader scope:** Update the existing skill in place and broaden its `description` so it retains all previous triggers plus the new ones.
- **Adjacent but distinct job:** Proceed to create a new skill.

### Step 4: Plan Reusable Contents

Read `references/authoring-patterns.md` before drafting complex skills or bundled scripts. Analyze 2–3 concrete examples and decide what belongs in each directory:

- **`scripts/`** — Pure Python 3 standard library (or portable POSIX shell where appropriate) for exact calculations, parsing, conversions, validation, or anything repeated identically across runs. Never hardcode a single domain convention (formula variant, rounding rule, date boundary) when multiple exist—expose it as a CLI parameter and catalog the variants in `references/`.
- **`references/`** — Domain rules, schemas, variant guides, and convention catalogs loaded on demand. Keep references one level deep from `SKILL.md` with explicit load triggers ("Read `references/<topic>.md` when...").
- **`assets/`** — Output templates, boilerplate, static HTML shells, or static data files copied/filled into deliverables.

Do **not** pre-create empty folders or add human-facing repo files (`README.md`, `CHANGELOG.md`, `INSTALLATION.md`) inside the skill directory.

### Step 5: Scaffold the Skill Folder (New Skills Only)

Run the scaffolder to create a spec-clean directory seeded from `assets/skill-template.md` (and optionally `assets/script-template.py`):

```bash
python3 scripts/scaffold_skill.py <skill-name> --path <output-dir> [--resources scripts,references,assets] [--with-script <script_name>]
```

*(Manual fallback: create `<output-dir>/<skill-name>/SKILL.md` using `assets/skill-template.md` as the starting shape.)*

Name rules: short, verb-led ASCII kebab-case (`a-z`, `0-9`, `-`), 1–64 chars, matching the folder name; avoid vague words like `helper`, `tools`, or `data`.

### Step 6: Implement Resources and Write `SKILL.md`

Build bundled resources **first**, then write `SKILL.md` to orchestrate them:

1. **Implement and test every script:** Follow the agentic CLI conventions in `references/authoring-patterns.md` (use `assets/script-template.py` as a base: non-interactive flags, `--help`, structured stdout, diagnostics on stderr, clear exit codes, zero raw traceback spam). **Actually run each script on a worked example with a known answer** before shipping.
2. **Write the YAML frontmatter:**
   - Include only open-spec keys: `name`, `description` (required); optional `license`, `compatibility`, `metadata` (flat string-to-string map), `allowed-tools` (space-delimited string).
   - Write `description` as a **single-line inline string** (never `|` or `>` block scalars), third-person ("Extracts... Use when..."), ≤ 1,024 chars (front-load the core trigger in the first ~200 chars for hosts with tighter index previews), quoting literal phrases users actually type, covering **every** capability in the body, and ending with a brief `"Do NOT use for ..."` boundary.
3. **Write a lean, imperative `SKILL.md` body (< 500 lines):**
   - Think **cheat sheet, not manual**—omit universal knowledge the model already has.
   - Explain *why* behind non-obvious constraints rather than shouting all-caps `MUST`/`NEVER`.
   - Calibrate degrees of freedom (loose heuristics for creative work; exact commands/templates for fragile work) and give defaults instead of open menus.
   - Instruct the agent explicitly to **stop and ask** when required user inputs are missing rather than guessing.
   - Include a concise **`## Gotchas`** section capturing counter-intuitive traps and edge cases.
   - Link every bundled file using relative paths from the skill root (`scripts/<name>.py`, `references/<topic>.md`, `assets/<file>`) with explicit load/run triggers.

### Step 7: Validate Strictly Against Constrained-Cloud Rules

Run the offline validator (Python AST + regex network/server audit, frontmatter spec parity, file-type hygiene, size/count/depth bounds, broken links, orphans, hidden Unicode, unresolved `TODO:`s):

```bash
python3 scripts/validate_skill.py <path/to/skill-folder> --profile standard
```

*(Add `--profile strict-extensions` when the target host enforces a strict upload extension allowlist, `--strict` to fail on warnings, or `--json` for structured output. Manual fallback: verify the checklist in `references/cloud-constraints.md`.)*

Fix every **error** and resolve or consciously justify every **warning** before moving on.

### Step 8: Self-Reflect, Test, and Review (Zero Servers)

Read `references/evaluation-guide.md` for the complete offline testing protocol:

1. **Run the 6-lens inline self-reflection** (fresh-eyes trigger audit with 3 should-trigger + 2 tricky near-misses, cloud self-containment, concision, progressive disclosure, missing-info/gotchas, and worked-example execution).
2. **Run 2–3 realistic test prompts:** Unless the user asks to skip testing (e.g., purely stylistic skill), draft 2–3 concrete user prompts (optionally saved in `evals/evals.json`, which `package_skill.py` excludes from the upload ZIP). Execute them serially using the skill's `SKILL.md` (or in parallel if the host supports subagents), verify objective assertions programmatically where possible, and capture any helper logic you repeatedly wrote across runs into `scripts/`.
3. **Review with the user (never start a server):**
   - **Default (chat review):** Show each test prompt, key outputs/files, and assertion results inline and ask what to adjust.
   - **Multi-case / multi-iteration static review:** Generate a single downloadable, offline HTML report:
     ```bash
     python3 scripts/generate_review.py <workspace>/iteration-N --skill-name <skill-name> --output <workspace>/iteration-N/review.html
     ```
     The user opens `review.html` locally in their browser and clicks **Download feedback.json** (zero server, zero ports). Read the returned `feedback.json`, generalize the improvements, re-validate, and repeat until satisfied.

### Step 9: Package and Deliver

Run the deterministic packager, which re-runs `validate_skill.py` first, strips junk files (`.DS_Store`, `__pycache__`, `*.pyc`, `evals/`), and builds clean ZIP archive(s):

```bash
python3 scripts/package_skill.py <path/to/skill-folder> --layout both --output <dist-dir>
```

- `--layout wrapped` places files inside `<skill-name>/SKILL.md` (`<skill-name>.zip`) — standard folder-wrapped archive used by most cloud skill platforms and unzipping into local/shared skill directories.
- `--layout flat` places `SKILL.md` directly at the ZIP root (`<skill-name>-flat.zip` or `<skill-name>.zip`) — required by flat-root web uploaders.
- `--layout both` emits both archives cleanly; add `--profile strict-extensions` to enforce strict host extension allowlists during packaging.

Deliver the ZIP path(s), note any capability boundaries, and include **1–2 realistic test prompts** so the user can verify triggering right away.

## Bundled Resources

Load or run these on demand (relative to this skill's root directory):

- **`references/cloud-constraints.md`** — Read in Step 2, Step 7, Step 9, or Audit/Adapt mode for universal constrained-sandbox boundaries, offline/server-less substitution patterns, strict extension allowlists, and archive layout differences across common hosted platforms.
- **`references/authoring-patterns.md`** — Read in Step 4 or Step 6 for trigger description psychology, body structures, degrees of freedom, convention parameterization, and agentic script ergonomics.
- **`references/evaluation-guide.md`** — Read in Step 8 for the 6-lens inline self-reflection checklist, `evals/evals.json` format, serial testing, objective assertions, and static HTML review workflow.
- **`assets/skill-template.md`** — Starter template used by `scripts/scaffold_skill.py` (or copied manually in Step 5).
- **`assets/script-template.py`** — Offline Python 3 stdlib CLI template copied by `scripts/scaffold_skill.py --with-script` (or copied manually in Step 6).
- **`assets/review-template.html`** — Offline HTML template embedded by `scripts/generate_review.py` in Step 8.
- **`scripts/discover_skills.py`** — Find similar existing skills before creating a new one (Step 3).
- **`scripts/scaffold_skill.py`** — Initialize a new skill directory and optional resource templates (Step 5).
- **`scripts/validate_skill.py`** — Run static offline/no-server AST audit, frontmatter spec parity, extension checks, and link/structure checks (Step 7 & Audit mode).
- **`scripts/generate_review.py`** — Generate a self-contained static HTML eval review report with zero HTTP server (Step 8).
- **`scripts/package_skill.py`** — Validate and build deterministic wrapped and/or flat-root upload ZIPs (Step 9).

## Gotchas

- **Archive layout divergence breaks uploads:** Some hosted platforms expect `<skill-name>/SKILL.md` inside the ZIP (`--layout wrapped`), while flat-root uploaders require `SKILL.md` directly at the ZIP root (`--layout flat`) and reject `.skill` extensions. Always package with `scripts/package_skill.py` rather than OS right-click compression (macOS Finder injects `__MACOSX/` and `.DS_Store`, which trigger upload rejections).
- **YAML block scalars and unquoted colons fail strict parsers:** Multi-line `description: |` (especially with blank lines) or unquoted `: ` inside `description` breaks hosted frontmatter parsers. Always keep `description` as a single-line inline string and quote it if it contains `:`.
- **Non-spec top-level YAML keys get rejected:** Putting `version:`, `author:`, `tags:`, or `category:` at the top level fails strict validators. Place custom flat string key-value pairs under `metadata:` instead.
- **Hidden artifacts, nested archives, and restricted extensions fail security scans:** Never bundle `.DS_Store`, `__pycache__/`, `.pyc`, nested `.zip` archives, or unsupported binary/code formats when targeting strict upload gateways.
- **Python 3 standard library is the safest script runtime:** Restricted sandboxes frequently lack Node.js, third-party pip wheels, or network package managers. Prefer stdlib `.py` (or minimal POSIX `.sh`) scripts and verify whether any non-stdlib import is truly required.
- **Never block on interactive stdin:** Hosted sandboxes execute scripts non-interactively; `input()` or `read -p` hangs until timeout. Require CLI flags and return clear usage errors.
- **Read-only installed skill directories:** When updating an already-installed skill inside a sandbox, copy it to `/tmp/<skill-name>/` before editing and packaging.
