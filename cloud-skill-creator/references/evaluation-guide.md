# Offline, Server-less Evaluation & Iteration Guide

How to verify triggering, script correctness, and output quality rigorously inside a cloud sandbox **without** launching HTTP servers, calling external CLIs (`claude -p`), or requiring parallel subagent harnesses.

## Table of Contents

1. [6-Lens Inline Self-Reflection](#1-6-lens-inline-self-reflection)
2. [Designing Realistic Test Cases (`evals/evals.json`)](#2-designing-realistic-test-cases-evalsevalsjson)
3. [Running Tests & Objective Assertions](#3-running-tests--objective-assertions)
4. [Reviewing Results Without a Server](#4-reviewing-results-without-a-server)
5. [Iterating & Generalizing Improvements](#5-iterating--generalizing-improvements)

---

## 1. 6-Lens Inline Self-Reflection

Run this structured critique **immediately after drafting** (and before asking the user to test). Read your own skill as a skeptical fresh agent with zero prior context:

1. **Triggering (Fresh Eyes) — Highest Leverage:**
   - Read *only* the YAML `description`.
   - Write down **3 realistic should-trigger prompts** (mix casual, detailed, and indirect phrasing without naming the skill) and **2 tricky near-misses** that share keywords but should *not* trigger.
   - Verify: (a) does `description` contain the literal concepts/phrases the 3 should-trigger prompts use? (b) does every major capability in the `SKILL.md` body have a matching trigger cue in `description`? (c) does the `"Do NOT use for..."` clause cleanly reject the 2 near-misses? Revise `description` if any gap appears.
2. **Cloud Compliance & Self-Containment:**
   - Run `python3 scripts/validate_skill.py <skill-dir> --profile standard` (add `--profile strict-extensions` when targeting hosts with strict upload extension allowlists).
   - Confirm zero network assumptions, zero servers/ports, zero hardcoded local paths, zero broken relative links, and zero instructions where a fresh agent would stall.
3. **Concision & Altitude:**
   - Cut any paragraph the model would get right without being told.
   - Replace all-caps `ALWAYS` / `NEVER` rules with brief explanations of *why* the rule matters.
   - Remove narrow patches tailored only to one sample input.
4. **Progressive Disclosure & Degrees of Freedom:**
   - Check body length (< 500 lines ideal). Push variant-specific reference material into `references/` with explicit load triggers.
   - Verify fragile operations (math, parsing, formatting) have tight guardrails/scripts while creative steps keep high freedom.
5. **Missing Info & Gotchas:**
   - Confirm the skill tells the agent when to stop and ask for missing inputs instead of guessing.
   - Confirm counter-intuitive edge cases live in `## Gotchas`.
6. **Worked-Example Dry Run & Actual Execution:**
   - Walk through one realistic end-to-end request step by step.
   - For **every** bundled script in `scripts/`, actually execute it on a worked example with known inputs and verify the exact output (exit code, stdout, generated files). Never eyeball math or parsing logic in prose.

---

## 2. Designing Realistic Test Cases (`evals/evals.json`)

For skills with objectively verifiable outputs (data transforms, file generation, extraction, code/template output, multi-step formatting), draft **2–3 realistic test prompts** and confirm them with the user. (For purely subjective style/brainstorming skills, 1–2 quick chat sanity checks may suffice.)

Optionally save test cases in `<skill-dir>/evals/evals.json` (automatically excluded from packaged ZIPs by `scripts/package_skill.py`):

```json
{
  "skill_name": "csv-cleaner",
  "evals": [
    {
      "id": 1,
      "name": "dedupe-sales-export",
      "prompt": "My manager sent me q4_sales_raw.csv with duplicate order IDs and messy dates like 03/12/2026. Clean it up, report how many duplicates were removed, and output a clean UTF-8 CSV.",
      "expected_output": "Clean deduplicated CSV plus a concise summary table of removed rows and normalized date count.",
      "files": [],
      "assertions": [
        "Output CSV contains zero duplicate order_id values",
        "All dates are normalized to YYYY-MM-DD",
        "Summary explicitly states the count of removed duplicate rows"
      ]
    }
  ]
}
```

**Good test prompts** include realistic backstory, messy file names, casual phrasing, and at least one boundary/edge case (e.g., missing required input to verify the stop-and-ask rule).

**Good assertions** are objectively verifiable (valid JSON/CSV, exact row count, required sections present, specific error caught). Reserve subjective qualities (tone, visual polish) for human review.

---

## 3. Running Tests & Objective Assertions

### Single-Agent Cloud Sandbox (Default — No Subagents Required)
1. Create an iteration workspace alongside (outside) the skill folder: `<skill-name>-workspace/iteration-1/eval-<name>/outputs/`.
2. For each test case, read `<skill-dir>/SKILL.md`, follow its instructions strictly (including running its bundled scripts), and save deliverables to `outputs/`.
3. Grade each objective assertion with concrete evidence—prefer a tiny verification script for mechanical checks (row counts, valid JSON/HTML, required headings) rather than eyeballing. Save results in `grading.json`:
   ```json
   {
     "expectations": [
       {
         "text": "All dates are normalized to YYYY-MM-DD",
         "passed": true,
         "evidence": "Verified 42/42 rows match ^\\d{4}-\\d{2}-\\d{2}$"
       }
     ],
     "summary": { "passed": 1, "failed": 0, "total": 1, "pass_rate": 1.0 }
   }
   ```
   *(Use exact keys `text`, `passed`, `evidence` inside `expectations` so `scripts/generate_review.py` renders grades cleanly.)*

### Multi-Agent / Subagent Host (Optional)
If the current host supports clean-context subagents, you may run each test case in a fresh subagent (and optionally a baseline without the skill) to catch implicit assumptions more rigorously—still without starting any servers or external CLI loops.

---

## 4. Reviewing Results Without a Server

Choose the lighter option that fits the number of test cases:

- **Option A — Inline Chat Review (best for 1–3 lightweight cases):**
  Present each test prompt, the output (or downloadable file path), and any assertion pass/fail results directly in chat. Ask: *"How do these outputs look? What would you change?"*
- **Option B — Self-Contained Static HTML Review (best for multi-case outputs, images/HTML/PDFs, or multi-iteration comparisons):**
  Generate one standalone offline HTML file using `scripts/generate_review.py` (zero HTTP server, zero ports, XSS-safe embedded JSON):
  ```bash
  python3 scripts/generate_review.py <workspace>/iteration-1 \
    --skill-name <skill-name> \
    --output <workspace>/iteration-1/review.html
  ```
  For iteration 2+, pass `--previous-workspace <workspace>/iteration-<N-1>` so the user can compare outputs and see prior comments side-by-side. Deliver `review.html` for the user to open locally in any browser. When finished, the user clicks **Download feedback.json** and shares it back (or replies inline).

---

## 5. Iterating & Generalizing Improvements

Turn user feedback and execution observations into durable skill improvements:

1. **Generalize, don't overfit:** Address the underlying cause (unclear trigger, missing default, ambiguous convention) rather than patching for one test prompt.
2. **Bundle repeated helper logic:** If you wrote similar ad-hoc Python/Bash glue across multiple test runs, turn it into a tested script in `scripts/` so future runs don't reinvent it.
3. **Prune bloat:** If the trace shows wasted steps or ignored rules, cut unhelpful prose instead of piling on more constraints.
4. **Update `## Gotchas`:** Convert every surprising failure or user correction into a crisp gotcha entry.
5. **Re-validate after every edit:** Run `python3 scripts/validate_skill.py <skill-dir> --profile standard` before re-testing or packaging.

Stop iterating when the user is satisfied, feedback is empty, or successive passes yield diminishing gains.
