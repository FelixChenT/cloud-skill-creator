# Platforms and engine tiers

## Where am I running?

| sign | you are in |
|---|---|
| `/mnt/user-data/` exists | a chat: Claude.ai |
| `/mnt/data/` exists | a chat: ChatGPT |
| you are Claude.ai, ChatGPT or another chat app | a chat |
| a terminal in the instructor's own project | a coding agent (Claude Code, Codex, Copilot, Antigravity) |

In a chat, a new deck or a conversion stops three times (intake, outline,
pilot), each stop ending the turn, unless the instructor said "just build
it" (`SKILL.md`, top).

**Gemini is not supported** (2026-11-03): uploading the skill fails
(Gemini's security scan rejected it, then the full zip failed with a
generic upload error), and Gemini's Task mode, which runs a skill's code,
needs a personal Google account, so school accounts cannot use it.

## Engine tiers

`build_deck.py` picks the tier and prints it; `--engine 1|2|3` forces one.
All tiers render with the same options (MathJax, no emoji images,
`lang: en`, no transitions) and the same marp-core version (4.4.0).

| tier | when | how | slides viewer |
|---|---|---|---|
| 1 | `marp` on PATH and `marp --version` reports marp-cli 4.5.x with marp-core 4.4.x | marp-cli | Marp's: keys, swipe, full screen, overview, presenter |
| 2 | `node` 18 or newer (any other marp version is ignored) | the bundled marp-core with plain `node`, in marp-cli's page template | same as tier 1, byte-identical HTML |
| 3 | no Node | a page that holds the deck and the engine and renders itself when opened, offline | the skill's viewer: keys, click, swipe, full screen, `#12` links, overview, **Save rendered copy** |

- Tiers 1-2 do math, tables, captions, links and images at build time and
  check them (`data-mjx-error`, `check_tables.py`).
- Tier 3 does the same fixes in the browser. Checks that need the rendered
  slides print **"not run (tier 3)"**, never "ok". The review page reports
  math errors and overflow when it is opened.
- Canvas (and its accessibility checker) reads files without running them,
  so a tier-3 page looks almost empty there. Post a tier-1/2 rebuild, or
  the file the tier-3 **Save rendered copy** button saves.
- The notes are the same in every tier. Code is colored at build time when
  `node` is present, else when the page is opened. MathJax loads from the
  jsDelivr CDN when the notes are opened (`--offline` embeds it, about
  2.3 MB per notes file).

## Platform facts (checked 2026-11-03)

| | Node | network installs | in-chat HTML preview | files out |
|---|---|---|---|---|
| Claude.ai | very likely (Anthropic's own pptx skill uses it) | npm/PyPI on by default on personal plans; **off by default on Enterprise**; CDNs never | unknown for output files | `/mnt/user-data/outputs/` |
| ChatGPT | Node 22 (unofficial reports) | broken since July 2026; offline wheels advised | Canvas gone since GPT-5.5; code-block Preview only for small inline HTML | `/mnt/data/` |

- The skill needs no network: every engine, font and library it uses is
  inside the skill folder. Do not try to `npm install` anything.
- Python-Markdown is not preinstalled anywhere checked; it is bundled.
- The scripts still find a bundled `.js` file under `<name>.js.txt` if a
  host renames it. A copy of the skill without `measure_slides.py` reports
  overflow as "estimate only"; one without `fill_outputs.py` still zips
  `snippets/`, with a README that says where to get it.
- If the build's measuring fails in a chat, never retry it and never run
  `measure_slides.py` by hand: report "estimate only" and tell the
  instructor to open `<deck>_review.html`, which measures every slide in
  their browser.

## Downloads per platform

| where | `<out>` | delivered |
|---|---|---|
| Claude.ai | `/mnt/user-data/outputs/` | `<deck>.zip` + `<deck>.html`; call a file-presenting tool (e.g. `present_files`) with both paths if one exists |
| ChatGPT | `/mnt/data/` | the same two, linked as `sandbox:/mnt/data/<deck>.zip`; tell the instructor to download them promptly |
| coding agents | next to the `.md` | the loose files; a zip only on request |

At the pilot stop the only download is the pilot page, `<deck>_pilot.html`
(never named like the full build's `<deck>_review.html`).

## Size

Each HTML file carries its own copy of every image, so a figure-heavy deck
stores each figure four or five times. Keep crops at most twice their
display size, use JPEG for photographs, and heed `package_deck.py`'s
warnings above 15 MB per HTML file and 50 MB per zip.
