---
name: marp-um
license: Apache-2.0
description: Create, convert or revise Marp lecture slides (HTML) from notes, papers or PDF slides, with math, code, figures, class notes and a review page. UMich and other themes.
---

# Marp lecture slides with notes and a review page

You write lecture decks as plain Marp Markdown and build them into HTML that
works offline: slides, student notes, instructor notes and a review page.
The `.md` stays the source; the instructor can edit it by hand at any time.

## FIRST: in a chat, stop twice before the full build

You are in a **chat** if a folder `/mnt/data/` or `/mnt/user-data/`
exists, or you are Claude.ai, ChatGPT or any other chat app. In a chat,
unless the instructor said "just build it" (or similar), a new deck (A) or
a conversion (C) never gets built in the first reply:

1. **Outline** (with any open intake questions and their defaults at the
   end). Build nothing. **END THE TURN.** If the request leaves audience,
   length or languages open for a new deck, ask those first instead, and
   **END THE TURN**; the outline follows the answers.
2. **Pilot.** Build only the pilot page, `<deck>_pilot.html`. **END THE TURN.**
3. Only then the full build.

Coding agents skip the stops.

## Outputs

`<deck>.md` builds into four self-contained HTML files (images, fonts inside):

| file | what it is |
|---|---|
| `<deck>.html` | the slides: arrow keys, `f` full screen, `o` overview. **No comment of any kind reaches it.** |
| `<deck>_notes.html` | student notes: the slides as one readable page; fine to post |
| `<deck>_notes_instructor.html` | the same plus the instructor callouts (`note:`, `ask:`, `answer:`, ...); not for students |
| `<deck>_review.html` | every slide beside a comment box, overflow and math checks, **Copy feedback** |

A chat hands over **two downloads**: `<deck>.zip` (everything, in a folder
`<deck>/`, for VS Code and later chats) and `<deck>.html` (the slides). A
coding agent leaves the files next to the `.md` (zip on request). Build
the notes and review page unless the instructor opts out.

## Setup

- `SKILL_DIR` is this file's folder. Run scripts by path, `python3
  SKILL_DIR/scripts/<script>.py`. They need Python 3.9+; Node 18+ (static
  slides) and Chrome, Chromium or Edge (measured overflow) are optional.
- Work folder (`<work>`): the folder the instructor names, else the `.md`'s
  folder, else `slides/<deck>/` under the working directory (also when the
  `.md`'s folder is read-only, e.g. Claude.ai's uploads: copy the `.md` and
  `images/` there). `<deck>` is short kebab-case (`bootstrap-intro`). Put
  images, unverified snippets, verification runs and compiled programs in
  `<work>/images/`, `snippets/`, `runs/` and `code/`.
- **Never write into `SKILL_DIR`, never modify or copy the skill's scripts**
  (`package_deck.py` puts `fill_outputs.py` in the zip). For what the
  scripts do not do (PDF or PPTX export, a logo, fragments), say so and
  offer the closest thing.
- **Never upload, publish or share anything** (gists, hosted pages,
  artifacts, drives) unless the instructor asks for that step.
- Before writing slides, read `references/authoring-guide.md` and
  `references/syntax.md`; skim `examples/smoke-test/smoke.md` for the house
  style and `examples/rejected-patterns.md` for what reviewers reject.

## Jobs and flows

| job | the instructor gives | flow |
|---|---|---|
| **A. New deck** | a topic, outline, notes, a paper or a syllabus line | profile → intake* → outline stop* → pilot stop* → draft → verify → build → check → hand over |
| **B. Build** | a finished `.md` (or a deck zip) and wants HTML | build → check → hand over; never edit the `.md` |
| **C. Convert** | a PDF of slides (PowerPoint, Beamer, Keynote: any) or a `.pptx` (`references/conversion.md`) | extract → intake* → outline stop* → pilot stop* → write → verify → build → check → hand over |
| **D. Revise** | a deck zip or `.md` with requests or pasted review feedback | apply slide-addressed edits → rebuild → hand over |

\* In a chat only (test at the top); "just build it" skips them. Unzip a
returned `<deck>.zip` into the parent of `<work>`: its folder `<deck>/`
becomes `<work>`.

- **Coding agents:** no intake, no stops: build in one go from the request,
  profile and defaults; list the defaults in the hand-over; iterate on
  request; outline first only when asked. Job C: "update the code" means
  reworked; else ask "faithful or reworked?".
- **Profile.** `slides_profile.yaml` (near the material, or pasted;
  `references/profile.md`) overrides the defaults; the request overrides both.
- **Intake** (chats): one message, at most four questions, each with your
  default, only what neither the request nor the profile answers: audience
  and level; length (minutes or slides); code languages; sections to
  include or skip; for C, faithful or reworked. Usually they go at the end
  of the outline message; only open audience, length or languages get a
  turn of their own. On a first run, offer to save the answers as
  `slides_profile.yaml`.
- **Outline stop:** one screen: sections; each slide's title and key
  message; which slides carry code, math or figures; the running example;
  what is left out. End the turn; wait for an OK or edits.
- **Pilot stop:** write about five representative slides into `<deck>.md`
  (title, display math, code with real output, a figure, a table), run
  `build_deck.py <work>/<deck>.md --pilot --out <out>`, and hand over
  **only** `<deck>_pilot.html` (a review page of those slides; it checks
  the slides and notes too: fix every fatal problem first). End the turn;
  on feedback, draft the rest into the same `.md` (`package_deck.py` later
  removes the pilot page; the full build's is `<deck>_review.html`).

## Draft, verify, build

**Draft** in `<work>/<deck>.md` with the syntax of `references/syntax.md`:
one key message per slide, `## Title` on every slide, boxes as
`> **Label.** text`, figures beside text as `![bg right:40% fit](images/x.png)`,
instructor callouts as `<!-- note: -->` (also `ask:`, `answer:`, `pitfall:`,
`timing:`, `background:`; job A writes `ask:`/`answer:`/`pitfall:`/`note:`
by default; a faithful job C only slip flags and figure-mark definitions,
more on request). Two columns side by side: `<!-- _class: cols -->`, never
a table with empty headers. Draw figures with code on the running example
into `<work>/images/`, with alt text.

**Verify: the code is the truth.**

- Run every code block that shows output, exactly as printed, and paste the
  real output (console style: `>` or `>>>` prompts in the input block, the
  output in its own block; never `#>` comments); recompute every number in
  the text from that run. `R -q --no-save < file.R` echoes each line after
  `> `; for Python, paste each statement after `>>> ` above its output.
- Never invent output, and never translate R (or C++) to Python to fake it.
- When a language cannot run here (often R in a chat sandbox): put the code
  in `<work>/snippets/slide-NN.<ext>` (`.R`, `.py`, `.cpp`, `.sh`), and on
  the slide a marker plus a placeholder block:

  ````
  <!-- unverified: no R in this sandbox -->
  ```text
  [output: run snippets/slide-07.R]
  ```
  ````

  `snippets/` holds only code whose output fills such a placeholder, one
  file per placeholder. The instructor runs `python3 fill_outputs.py
  <deck>.md` in the unzipped folder; it pastes the real output and keeps
  `<deck>.md.bak`.
- Slides that build on each other: one session script in slide order,
  `runs/session.R` (or `.py`) with its full output in `runs/session.out`, a
  seed per random block, every `> ` / `>>> ` line found in it. C and C++:
  `code/` with `run_all.sh`, and `$ ./prog args` plus output in a `bash`
  block after the source (`references/authoring-guide.md` §5).

**Build** (and check):

```
python3 SKILL_DIR/scripts/build_deck.py <work>/<deck>.md [--pilot] [--offline]
        [--no-notes] [--no-instructor] [--no-review] [--no-measure] [--handover]
```

It checks the deck, renders the slides in the best engine tier (saying
why it skipped a better one), writes the notes and review page next to the
`.md` (`--out DIR` elsewhere), applies the accessibility fixes and exits
non-zero on a fatal problem: fix the `.md` (never the HTML) and rebuild.
`--offline` embeds MathJax in the notes. The summary prints the exact
`Unverified output: slides 7, 12 (snippets/...): run fill_outputs.py, then rebuild.` line for the hand-over.

**Overflow.** With Chrome, Chromium or Edge, the build measures every slide
headless (tiers 1-2: the rendered slides, in seconds; tier 3: the review
page): `overflow`, `bullet wraps` and `title wraps, slide N`. **Fix them
before handing over** (split the slide, move extras to a `note:`, shorten
the bullet or title), rebuild, and list any you keep with the reason.
Without a browser they are an estimate. In a chat, if the build's
measuring fails, never retry it or run `measure_slides.py`: report
"estimate only" and suggest opening the review page, which measures them.

**Package** (chats; coding agents only on request):

```
python3 SKILL_DIR/scripts/package_deck.py <work>/<deck>.md --out <out> [--notes <work>/handover.md]
```

It writes `<out>/<deck>.zip` and `<out>/<deck>.html` (warning above 15 MB
per HTML or 50 MB per zip: crop or JPEG the figures); the zip also takes
the deck's own scripts, `code/`, `runs/`, `snippets/` and `figures-src/`.
`--notes` adds your notes to the zip's README: final facts
only, no chat history ("a correction to the earlier chat").

## Hand over

| where you run | `<out>` | how the instructor gets the files |
|---|---|---|
| Claude.ai | `/mnt/user-data/outputs/` | files there appear as downloads; if a tool for presenting files exists (e.g. `present_files`), call it with both paths |
| ChatGPT | `/mnt/data/` | `handover.txt` links each file (`sandbox:` links); say to download promptly (sandbox files expire) |
| Claude Code, Codex, Copilot, Antigravity | `<work>` | the paths of the four HTML files and the `.md`; no zip unless asked |

**The scripts write the hand-over.** In a chat `package_deck.py`, in a
coding agent `build_deck.py <work>/<deck>.md --handover`, writes
`<work>/handover.txt` and prints it, filled in from the build: the two
downloads (chat) or the file paths (coding agent), engine tier and reason,
slides, theme, size, overflow and wraps (measured or estimated), the
Unverified output line exactly as the build lists them, retyped equations
with their pages (`<!-- retyped: page N -->`), the list of apparent
source errors kept as written (instructor notes that say "kept as in the
source": `references/conversion.md`), and the review steps.

**Reply:** paste `handover.txt` as your reply, then add the defaults you
chose and anything the scripts cannot know: why 4:3 (if so); for job C,
merged-reveal and page counts, the suggested correction of each source
error, slides kept as in the source (authoring guide §1); overflow, wraps
and warnings you kept, with the reason. Never retype the hand-over in
another shape. If the host cannot offer a file, say so plainly and name
the file and its path; never claim a download that is not there. At the
pilot stop the only download is `<deck>_pilot.html`.

## D. Revise

- Work on the `.md` in `<work>` (unzip a returned zip first); reread the
  profile and the authoring guide.
- Pasted feedback reads `Slide N (Title): comment` (after a `Feedback on
  <deck>.md ...` line and an optional `Whole deck:` line). Find each slide
  by its title (numbers shift) and apply the comment there.
- Edit with exact-string edits, slide by slide. **Fix only what was asked**:
  never restyle or reword untouched slides to newer rules.
- Re-run and re-paste the output of any code you changed. Rebuild and hand
  over as above, with each comment and what you changed (or why not).

## Troubleshooting

- **Fatal "comment text in the slides":** a comment did not close (`-->`
  missing) or sits inside a construct Marp reads as text. Fix the `.md`.
- **Fatal "math errors" or "notes' math differs":** an unbalanced brace or
  unknown command on the named slide; an odd number of `$`: write `\$`.
  Math is `$...$` and `$$...$$` only, also in notes (never `\(` or `\[`).
- **Fatal "image not found" or "image left as a local path":** fix the path
  (relative to the `.md`) or the alt text (brackets nested at most once).
- **Overflow, bullet or title wraps:** see Overflow. In a coding agent,
  `scripts/measure_slides.py <deck>.html` (tiers 1-2; tier 3:
  `<deck>_review.html`) re-measures the slides.
- **VS Code preview shows plain Marp:** open the deck folder, trust it, and
  keep `.vscode/settings.json` beside the `.md`.
- **Another school's colors:** `python3 SKILL_DIR/scripts/make_theme.py
  --name osu --primary '#BB0000' --accent '#666666' --out <work>` writes
  `<work>/osu.css` (it darkens a too-light color; refuses only if a pair
  stays below 4.5:1); set `theme: osu` in the front matter. No logo.
