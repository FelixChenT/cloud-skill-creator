# Cloud Skill Creator

A **vendor-neutral, full-strength Agent Skill Creator** built for **constrained, managed, or shared cloud sandboxes**—ephemeral environments without internet access, exposed ports, persistent daemons, or unrestricted host tooling.

This project is **not** a stripped-down "lite" template and is **not** tied to any single vendor (Gemini Apps, Claude.ai, ChatGPT, or internal hosted sandboxes are all supported through standard open-spec formats and generic packaging layouts).

## Core Design Invariants

1. **Zero network access (不能联网):** Neither `cloud-skill-creator` nor generated skills make outbound network calls, invoke external APIs from scripts, run `pip install`/`npm install`/`uvx`/`npx`, or depend on external CLI LLM loops (`claude -p`).
2. **Zero servers or listening ports (不能起服务):** Neither `cloud-skill-creator` nor generated skills start HTTP servers, bind sockets, spawn background daemons, or call `webbrowser.open()`. Every execution follows **Input → Process → Output → Exit**.
3. **Offline stdlib scripts & templates included:** All helper scripts under `cloud-skill-creator/scripts/` use **Python 3 standard library only** (zero third-party packages, not even PyYAML), follow agentic CLI ergonomics, and document plain manual fallbacks.

## Repository Layout

```text
cloud-skill-creator/              # The standalone, upload-ready Agent Skill folder
├── SKILL.md                      # Core workflow, invariants, modes (Create/Update/Adapt), gotchas
├── references/
│   ├── cloud-constraints.md      # Universal constrained-sandbox rules, substitutions, upload layouts
│   ├── authoring-patterns.md     # Trigger descriptions, body patterns, conventions, script ergonomics
│   └── evaluation-guide.md       # 6-lens inline self-reflection, serial testing, offline static review
├── assets/
│   ├── skill-template.md         # Starter SKILL.md template
│   ├── script-template.py        # Offline Python 3 stdlib CLI script starter
│   └── review-template.html      # Zero-CDN, CSP-hardened, server-less static HTML eval viewer
└── scripts/
    ├── discover_skills.py        # Find overlapping existing skills (update over create)
    ├── scaffold_skill.py         # Scaffold new skill folders and starter scripts
    ├── validate_skill.py         # Open-spec + Python AST/regex offline & no-server compliance auditor
    ├── generate_review.py        # Static offline HTML review generator (XSS-safe JSON, zero server)
    └── package_skill.py          # Deterministic wrapped (`<name>/SKILL.md`) & flat (`SKILL.md`) ZIP packager

docs/
└── reference-analysis.md         # Comparative design synthesis across all studied references

references/                       # Downloaded open-source skill creators, validators, specs & official docs
├── SOURCES.md                    # Exact repos, commit SHAs, and official doc URLs
├── gemini-apps-docs/             # Browser-verified Gemini Apps & Enterprise official documentation notes
├── anthropic-skills-skill-creator/
├── anthropic-plugins-skill-creator/
├── google-gemini-cli-skill-creator/
├── openai-codex-skill-creator/
├── sentient-meta-skill-creator/
├── hyunminkang-skills/
├── agentskills-spec/
├── skillcheck/
├── skill-validator/
├── universal-skills-manager/
├── involvex-gemini-cli-skill-creator/
├── jezweb-claude-skills/
├── somasays-skill-creator/
├── inbharatai-skill-creator/
└── gists/

tests/
└── test_cloud_skill_creator.py   # Stdlib unittest suite validating all scripts and self-checking the skill
```

## Quick Start

### Self-validate `cloud-skill-creator`

```bash
python3 cloud-skill-creator/scripts/validate_skill.py cloud-skill-creator --profile strict-extensions --strict
```

### Package `cloud-skill-creator` for upload

```bash
python3 cloud-skill-creator/scripts/package_skill.py cloud-skill-creator \
  --layout both --profile strict-extensions --output dist
```

This produces:
- `dist/cloud-skill-creator.zip` — **wrapped** layout (`cloud-skill-creator/SKILL.md`), for folder-wrapped skill uploaders (Claude.ai, ChatGPT, Manus, unzipping into `.agents/skills/`).
- `dist/cloud-skill-creator-flat.zip` — **flat** layout (`SKILL.md` at archive root), for flat-root web uploaders (Gemini Apps, Gemini Enterprise, Perplexity, M365 Copilot Cowork).

### Run the test suite

```bash
python3 -B -m unittest discover -s tests -v
```
