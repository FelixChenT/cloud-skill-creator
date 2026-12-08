# cloud-skill-creator

An Agent Skill creator designed for **constrained, managed, and shared cloud sandboxes**—ephemeral environments where scripts cannot access the internet, cannot start local HTTP servers or bind ports, and cannot assume unrestricted host tooling.

Most existing skill creators assume a local machine: they spin up a `localhost` review server, shell out to external CLI tools, or install packages at runtime. `cloud-skill-creator` takes the opposite approach without dumbing down the workflow. It keeps the full authoring, auditing, testing, and packaging lifecycle, while enforcing a single-shot **Input → Process → Output → Exit** model using only the Python 3 standard library.

## Design Constraints

1. **Offline only:** Neither `cloud-skill-creator` nor the skills it generates make outbound network calls, invoke external APIs from scripts, or run package installers (`pip install`, `npm install`, `uvx`, `npx`).
2. **No servers or listening ports:** No `http.server`, Flask/FastAPI/Streamlit, WebSocket daemons, background processes, or `webbrowser.open()`. Interactive review is handled inline or via a self-contained static HTML file that downloads `feedback.json` in the browser.
3. **Zero third-party dependencies:** Every helper script in `cloud-skill-creator/scripts/` runs on the Python 3 standard library alone (not even PyYAML), and every step has a manual fallback if script execution is restricted.
4. **Vendor-neutral:** Follows the open [Agent Skills specification](https://agentskills.io/specification) and supports both wrapped (`<name>/SKILL.md`) and flat-root (`SKILL.md`) ZIP layouts so the same skill source can be uploaded across different hosted platforms.

## Repository Layout

```text
cloud-skill-creator/              # Standalone, upload-ready skill folder
├── SKILL.md                      # Core workflow, invariants, modes (Create/Update/Adapt), gotchas
├── references/
│   ├── cloud-constraints.md      # Constrained-sandbox rules, substitutions, upload layouts
│   ├── authoring-patterns.md     # Descriptions, body structures, conventions, script ergonomics
│   └── evaluation-guide.md       # 6-lens inline self-reflection, serial tests, static HTML review
├── assets/
│   ├── skill-template.md         # Starter SKILL.md template
│   ├── script-template.py        # Offline Python 3 stdlib CLI starter
│   └── review-template.html      # Zero-CDN, CSP-hardened, server-less static HTML eval viewer
└── scripts/
    ├── discover_skills.py        # Find overlapping existing skills (update over create)
    ├── scaffold_skill.py         # Scaffold new skill folders and starter scripts
    ├── validate_skill.py         # Open-spec + Python AST/regex offline & no-server auditor
    ├── generate_review.py        # Static offline HTML review generator (XSS-safe JSON)
    └── package_skill.py          # Deterministic wrapped & flat-root ZIP packager

docs/
└── reference-analysis.md         # Notes comparing upstream skill creators and design trade-offs

references/                       # Local snapshots of upstream references studied (see SOURCES.md)
tests/
└── test_cloud_skill_creator.py   # Standard-library unittest suite
```

## Usage

### Validate a skill

```bash
python3 cloud-skill-creator/scripts/validate_skill.py cloud-skill-creator --profile strict-extensions --strict
```

Use `--profile standard` for general constrained-sandbox validation, or `--profile strict-extensions` when targeting upload gateways that enforce a strict file-extension allowlist.

### Package a skill into upload-ready ZIPs

```bash
python3 cloud-skill-creator/scripts/package_skill.py cloud-skill-creator \
  --layout both --profile strict-extensions --output dist
```

- `dist/cloud-skill-creator.zip` — **wrapped** layout (`cloud-skill-creator/SKILL.md`), for folder-wrapped uploaders and unzipping into `.agents/skills/`.
- `dist/cloud-skill-creator-flat.zip` — **flat** layout (`SKILL.md` at archive root), for flat-root web uploaders.

### Run tests

```bash
python3 -B -m unittest discover -s tests -v
```

## References & Acknowledgments

This project builds on ideas, specifications, and engineering lessons from the following open-source projects and documentation (snapshots and commit pins are listed in [references/SOURCES.md](references/SOURCES.md)):

- **Anthropic [`anthropics/skills`](https://github.com/anthropics/skills/tree/main/skills/skill-creator) & [`anthropics/claude-plugins-official`](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/skill-creator)** — Core iterative skill-creation loop, evaluation schemas, static HTML review concept, and read-only `/tmp/` update staging.
- **Sentient AGI [`sentient-agi/meta-skill-creator`](https://github.com/sentient-agi/meta-skill-creator)** — Harness-agnostic Python stdlib scripts, duplicate skill discovery (`discover_skills.py`), literal trigger phrasing, explicit convention handling, and 6-lens inline self-reflection.
- **Agent Skills Open Specification [`agentskills/agentskills`](https://github.com/agentskills/agentskills)** — Frontmatter schema, progressive disclosure principles, and agentic script design guidelines (`using-scripts.mdx`).
- **Google [`google-gemini/gemini-cli`](https://github.com/google-gemini/gemini-cli/tree/main/packages/core/src/skills/builtin/skill-creator) & Gemini Apps / Enterprise Docs** — Concise cheat-sheet philosophy, verb-led naming, third-person descriptions, missing-information handling, and real-world cloud upload constraints.
- **OpenAI [`openai/skills`](https://github.com/openai/skills/tree/main/skills/.system/skill-creator)** — Modular resource scaffolding (`--resources`) and quick validation patterns.
- **Hyun Min Kang [`hyunminkang/skills`](https://github.com/hyunminkang/skills)** — Cross-platform cloud ZIP layout differences (`wrapped` vs. `flat`), deterministic ZIP generation, and strict extension hygiene.
- **[`Sagargupta16/skillcheck`](https://github.com/Sagargupta16/skillcheck), [`agent-ecosystem/skill-validator`](https://github.com/agent-ecosystem/skill-validator), [`dmore/universal-skills-manager-ai-openclaw`](https://github.com/dmore/universal-skills-manager-ai-openclaw), [`jezweb/claude-skills`](https://github.com/jezweb/claude-skills), and [`somasays/skill-creator`](https://github.com/somasays/skill-creator)** — Frontmatter strictness rules (block scalars, unquoted colons, flat metadata), broken-link/orphan checks, hidden Unicode detection, and `SKILL_SHAPE.md` authoring patterns.

## License

This project (`cloud-skill-creator/`, `tests/`, `docs/`, `README.md`) is licensed under the [MIT License](LICENSE). Third-party snapshots archived under `references/` remain under their respective upstream licenses.
