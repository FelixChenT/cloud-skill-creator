# Authoring Patterns for Effective Cloud Skills

Proven design patterns synthesized from the Agent Skills specification, Anthropic's `skill-creator`, Google's Gemini Apps authoring guide, OpenAI Codex's `skill-creator`, and `sentient-agi/meta-skill-creator`.

## Table of Contents

1. [Skill Naming & Description Triggering](#1-skill-naming--description-triggering)
2. [Progressive Disclosure & Body Structures](#2-progressive-disclosure--body-structures)
3. [Calibrating Degrees of Freedom & Defaults](#3-calibrating-degrees-of-freedom--defaults)
4. [Missing Information & Gotchas Sections](#4-missing-information--gotchas-sections)
5. [Handling Domain Conventions Explicitly](#5-handling-domain-conventions-explicitly)
6. [Agentic Script Ergonomics (Offline Python Stdlib)](#6-agentic-script-ergonomics-offline-python-stdlib)

---

## 1. Skill Naming & Description Triggering

### Naming Rules
- Use **lowercase ASCII kebab-case** (`a-z`, `0-9`, `-`), 1–64 chars, matching the folder name exactly.
- Prefer short, **verb-led / action-led** names (`extract-invoice-csv`, `plan-meal-from-recipe`, `review-brand-voice`) over vague nouns (`invoice-helper`, `recipe-data`, `my-tools`).
- Avoid reserved vendor words (`claude`, `anthropic`) in `name`.

### Writing High-Recall, High-Precision Descriptions

The `description` is the **only** metadata the model reads before deciding whether to activate a skill. Models systematically **under-trigger** abstract descriptions.

Structure every `description` as a **single-line inline YAML string** with four elements:
1. **Third-person capability summary** (never `"I can help you"` or `"You can use this to"`).
2. **Literal user trigger phrases & file types** (`Use when...` quoting exact phrases users type, plus indirect phrasings that don't name the skill).
3. **Coverage of EVERY capability** in the body (if a skill converts, validates, and summarizes, mention all three—omitted capabilities never trigger).
4. **Short negative boundary** (`Do NOT use for ...`) naming tricky near-misses to prevent false triggers.

```yaml
# Weak — abstract, first-person, misses triggers and exclusions
description: I help you work with CSV files and data analysis tasks.

# Strong — single-line, third-person, literal phrases, full coverage, negative boundary
description: "Cleans messy CSV/TSV files, computes summary statistics, flags anomalies, and exports formatted Markdown or CSV reports. Use when the user asks to 'clean a CSV', 'deduplicate rows', 'summarize tabular data', 'find missing columns', or uploads a .csv/.tsv file for analysis. Do NOT use for Excel formula editing or database SQL migrations."
```

*YAML safety tip:* Wrap `description` in double quotes whenever it contains `: `, quotes, or special YAML characters so lenient and strict cloud parsers both parse it identically. Never use `|` or `>` multi-line block scalars in cloud skills.

---

## 2. Progressive Disclosure & Body Structures

Skills load in three levels:
1. **Metadata (`name` + `description`)** — always in context (~50–100 tokens).
2. **`SKILL.md` body** — loaded when triggered (aim < 500 lines / ~5,000 tokens).
3. **Bundled resources (`scripts/`, `references/`, `assets/`)** — loaded or executed on demand.

**Rules for clean progressive disclosure:**
- **Inline** what the agent needs on *every* run (core workflow, defaults, gotchas, output format).
- **Externalize** variant-specific details, schemas, and long rulebooks to `references/` with **explicit load triggers** (*"Read `references/tax-rules-eu.md` when the invoice currency is EUR"* — never vague *"see references/ for details"*).
- Keep references **one level deep** from `SKILL.md`.
- Add a **Table of Contents** at the top of any reference file over ~100 lines.
- **Single home per fact:** Never duplicate rules across both `SKILL.md` and `references/` (they drift apart).

### Choose the Right Body Shape

| Pattern | Best For | Typical Sections |
| :--- | :--- | :--- |
| **Workflow-based** | Sequential multi-step jobs | Overview → Decision Gate → Step 1..N (with checklist) → Verification → Gotchas |
| **Task-based** | Collection of distinct operations | Overview → Quick Start / Defaults → Task A / Task B / Task C → Gotchas |
| **Reference / Guidelines** | Style guides, review rubrics, specs | Overview → Core Rules → Output Template → Examples → Common Mistakes |
| **Capabilities-based** | Integrated domain toolkit | Overview → Core Capabilities → Bundled Scripts/Assets → Workflow → Gotchas |

---

## 3. Calibrating Degrees of Freedom & Defaults

Match instruction rigidity to task fragility:

- **High freedom (goals & heuristics):** Creative writing, brainstorming, open-ended synthesis. Explain the objective and tone; let the model adapt.
- **Medium freedom (templates & parameterized scripts):** Structured reports, meeting notes, data summaries. Supply a concrete output template and configurable script flags.
- **Low freedom (exact sequence & deterministic script):** Financial calculations, schema transforms, compliance checks, archive packaging. Name the exact command, flags, and validation gate.

**Provide defaults, not menus:**
- *Weak:* "You can format tables as CSV, TSV, Markdown, JSON, or YAML."
- *Strong:* "Output a Markdown table by default. Output RFC-4180 CSV only when the user asks for a downloadable spreadsheet."

**Explain the *why*:** When a constraint matters, state the concrete consequence (*"Use UTF-8 with BOM for Excel CSV exports so non-ASCII characters do not garble when opened in Excel"*) instead of shouting `ALWAYS USE UTF-8-SIG`. Models generalize principled explanations to unseen edge cases.

---

## 4. Missing Information & Gotchas Sections

### Handle Missing Information Explicitly
Silent guessing ruins high-stakes skills. Include a short rule telling the agent what inputs are mandatory and what to do when they are absent:

```markdown
## Missing Information

If the user has not provided the target audience, currency, or reporting period, stop and ask for those fields before generating the report rather than inventing placeholder values.
```

### Write Concrete Gotchas
A `## Gotchas` section is often the highest-leverage part of a skill. Record specific, counter-intuitive pitfalls—never generic platitudes like "handle errors carefully":

```markdown
## Gotchas

- Dates in exported bank CSVs use `DD/MM/YYYY`, not ISO format; pass `--date-format dmy` to `scripts/normalize.py` or month/day values will silently swap.
- Empty numeric cells represent "not reported", not zero—exclude them from averages rather than coercing to `0`.
```

Every time you correct the agent during a test run, distill that correction into `## Gotchas`.

---

## 5. Handling Domain Conventions Explicitly

Many exact operations admit multiple valid conventions (e.g., sample vs. population standard deviation, banker's rounding vs. half-up rounding, inclusive vs. exclusive date ranges, fiscal vs. calendar quarters). Silently hardcoding one convention produces plausible-looking wrong answers.

Follow this three-part pattern whenever conventions exist:
1. **Parameterize the script** (`--rounding half-up|bankers`, `--std sample|population`) with an explicit default.
2. **Catalog variants in `references/`** with clear recognition cues for how user prompts signal each variant.
3. **Instruct `SKILL.md`** to identify the requested convention (or state the default explicitly in the output) and pass the corresponding flag to the script.

---

## 6. Agentic Script Ergonomics (Offline Python Stdlib)

Scripts run inside a non-interactive cloud shell where the agent reads stdout/stderr to decide its next action. Design every script in `scripts/` for agentic reliability:

1. **Python 3 standard library first:** Zero `pip install`, zero external dependencies (avoid PyYAML, `requests`, etc., unless pre-installed and explicitly documented with a fallback).
2. **Never prompt interactively:** No `input()`, no TTY confirmation menus, no `getpass`. Accept all inputs via CLI flags, positional paths, or non-interactive stdin.
3. **Provide crisp `--help`:** Include purpose, options, exit codes, and 2 usage examples.
4. **Separate structured data from diagnostics:** Emit clean JSON (via `--json`) or concise summary text to **stdout**; send warnings, progress, and errors to **stderr**.
5. **Actionable error messages, no traceback dumps:** Catch expected errors (`FileNotFoundError`, `ValueError`, malformed input) and print *what went wrong, what was expected, and how to fix it*.
6. **Meaningful exit codes:** `0` = success, `1` = validation/domain failure, `2` = warnings/strict failure or usage error (document in `--help`).
7. **Bounded output size:** Truncate or summarize huge tables (e.g., top 50 rows + `--output <file>`) so tool output doesn't overflow the agent's context window.
8. **Idempotency & worked-example verification:** Re-running a script with the same arguments should be safe. Always run every script on a worked example with a known ground-truth output before finalizing the skill.
