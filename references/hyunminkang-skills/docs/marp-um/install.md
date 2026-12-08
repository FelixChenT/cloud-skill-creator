# Install

The skill is the folder `skills/marp-um/` in the repository. Chat apps
take it as a zip; coding agents read the folder from their skills folder.
[Install a skill](../install.md) has the full steps for every app and
agent, with updating, removing and troubleshooting; this page is the short
version for this skill.

## What it needs

| where | needs |
|---|---|
| Claude.ai | **Settings → Capabilities → Code execution and file creation** turned on |
| ChatGPT | nothing extra; the skill runs in ChatGPT's code sandbox |
| coding agents | Python 3.9 or newer on your computer; the rest is optional (below) |

**No network needed.** The Marp engine, MathJax, the fonts and the Python
libraries the skill uses are all inside the skill folder. This matters
where installs are blocked: Claude.ai Enterprise organizations turn the
sandbox's network off by default, and package installs in ChatGPT's
sandbox have been unreliable since July 2026. Neither affects marp-um.

**Size.** The skill has 85 files (86 in the zip, with the license), about
7.7 MB unpacked and 2.8 MB zipped, within the 10 MB and 100-file limits
some hosts set ([Other chat apps](../install.md#other-chat-apps)).

### Optional, in a coding agent

| install | what it adds |
|---|---|
| [Node.js](https://nodejs.org/) 18 or newer | tier 2: the slides are rendered when they are built, exactly as Marp's own command-line tool renders them, and checked (math, tables). Without Node, the slides render themselves when opened (tier 3); see [How it works](how-it-works.md#engine-tiers). |
| [marp-cli](https://github.com/marp-team/marp-cli) 4.5.x with marp-core 4.4.x (e.g. `npm install -g @marp-team/marp-cli@4.5.1`, the version tested) | tier 1: the same output as tier 2, made by marp-cli itself. Other versions are skipped, and tier 2 is used. |
| Poppler (`pdftotext`, `pdftoppm`, `pdfimages`) | converting a PDF: page text, page images to crop figures from, picture detection. pypdf, pypdfium2 and Pillow are used when Poppler is missing. |
| R, a C++ compiler | running R or C++ code shown on slides; without them the agent leaves a placeholder and `fill_outputs.py` fills it later |
| [Marp for VS Code](https://marketplace.visualstudio.com/items?itemName=marp-team.marp-vscode) | a live preview while you edit the `.md` by hand ([how](writing.md#preview-in-vs-code)) |

On macOS with Homebrew: `brew install node poppler`. On Ubuntu:
`sudo apt install nodejs poppler-utils`.

## Chat apps

| app | zip | where to upload |
|---|---|---|
| Claude.ai | [`zip/claude/marp-um.zip`](https://github.com/hyunminkang/skills/raw/main/zip/claude/marp-um.zip) | **Customize → Skills → + → Create skill → Upload a skill** ([steps](../install.md#chat-apps)) |
| ChatGPT | [`zip/claude/marp-um.zip`](https://github.com/hyunminkang/skills/raw/main/zip/claude/marp-um.zip) | [chatgpt.com/skills](https://chatgpt.com/skills) → **Add** (top right) → **Upload from your computer** ([steps](../install.md#chat-apps)) |

!!! note "Downloads, not previews"
    Expect the slides as files to download and open in your browser, not as
    a preview inside the chat. ChatGPT's Canvas is not available on GPT-5.5
    and later, and its code-block Preview handles only small HTML; whether
    Claude.ai previews an HTML file it made is not yet known.

### Gemini is not supported

marp-um has no Gemini zip, for two reasons (2026-11-03):

- **The upload fails.** Gemini's security scan rejected the skill, and the
  full zip then failed with a generic upload error.
- **School accounts cannot use it.** Gemini runs a skill's code only in
  **Task** mode, which needs a personal Google account; work and school
  accounts don't have it.

Use Claude.ai, ChatGPT or a coding agent instead.

## Coding agents

| agent | all projects | one project |
|---|---|---|
| Codex, GitHub Copilot, Cursor and most others | `~/.agents/skills/marp-um/` | `.agents/skills/marp-um/` |
| Claude Code | `~/.claude/skills/marp-um/` | `.claude/skills/marp-um/` |
| Antigravity CLI | `~/.gemini/config/skills/marp-um/` | `.agents/skills/marp-um/` |

To install for all projects in all three (macOS or Linux):

```bash
git clone https://github.com/hyunminkang/skills.git ~/hyunminkang-skills
mkdir -p ~/.agents/skills ~/.claude/skills ~/.gemini/config/skills
ln -s ~/hyunminkang-skills/skills/marp-um ~/.agents/skills/marp-um
ln -s ~/hyunminkang-skills/skills/marp-um ~/.claude/skills/marp-um
cp -R ~/hyunminkang-skills/skills/marp-um ~/.gemini/config/skills/
```

Or, with Node.js, for Claude Code and Codex (add other agents after `-a`,
or leave out `-a` and it asks which agents):

```bash
npx skills add hyunminkang/skills --skill marp-um -g -a claude-code codex -y
```

Then start a new session. For one project, Windows, unzipping without
git, and the folder each agent reads, see
[Install a skill → Coding agents](../install.md#coding-agents).

## Check the install

Ask the agent:

> Use marp-um to build its smoke-test deck and tell me which engine tier
> ran.

It should copy `examples/smoke-test/smoke.md` and its images into a work
folder (it never writes inside the skill), run `build_deck.py`, and
report:

- 12 slides, theme `umich`, and the engine tier (1, 2 or 3) with what it
  means; with Node installed, tier 2;
- every check `ok` and "Build OK". Without Node (tier 3), the slide math
  and table checks say "not run (tier 3)" instead; that is expected
  ([why](troubleshooting.md#the-slides));
- the files: `smoke.html`, `smoke_notes.html`,
  `smoke_notes_instructor.html` and `smoke_review.html` (in a chat, as the
  two downloads `smoke.html` and `smoke.zip`).

Open `smoke.html` and compare each numbered slide with what its title
promises; [Test prompts](test-prompts.md#1-smoke-test) lists what to look
for.

To call the skill by name, type `/marp-um` (Claude Code, Claude.ai and most
agents), `$marp-um` (Codex), or pick it after typing **@** (ChatGPT).
