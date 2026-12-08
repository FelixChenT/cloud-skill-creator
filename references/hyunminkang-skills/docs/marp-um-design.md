# marp-um: design

## Implementation status (2026-11-03)

**Update 2026-11-03 (after the chat runs):** marp-um supports Claude.ai,
ChatGPT and coding agents; **Gemini was dropped** (its upload fails: a
security scan rejects the browser and code-running scripts, then a generic
error on the full zip; and Gemini Task needs a personal account, so school
accounts cannot use it; `GEMINI_SKIP` in `tools/build_zips.py`). After
ChatGPT built a deck in one turn, SKILL.md opens with a chat gate: the
outline (with open questions) and the pilot each end the turn. The review
page also measures wrapped slide titles.

A maintainer's record of the decisions behind marp-um. Read this section,
then §2 (decisions) and §16 (order). The design is approved and
implemented; do not reopen decided items without the instructor.

- **Steps 1-5 of §16 are done:**
  1. theme template, `palettes.json`, `make_theme.py`, the flat themes
     `umich`, `classic`, `chalk` (fonts embedded), the smoke-test deck;
  2. vendored engine (marp-core 4.4.0 bundle, `bespoke.js`), tiers 1-3,
     `engine.py`, `render_node.js`, the tier-3 viewer; dev-time bundle build
     in `tools/build_marp_bundles.py`;
  3. `build_deck.py`, `check_deck.py`, `make_notes.py` (math protection,
     highlighting, alt-text fixes), the accessibility scripts,
     `inline_images.py`, `make_review.py`, `measure_slides.py`,
     `package_deck.py`, `fill_outputs.py`, vendored Python-Markdown and
     PyYAML, `SKILL.md` and `references/`;
  4. `extract_pdf.py`, `extract_pptx.py`, `crop_figure.py`; Claude Code runs
     of the four examples in `samples/marp-um/`;
  5. MkDocs pages under `docs/marp-um/`, unit tests
     (`tests/test_marp_um.py`, `tests/test_marp_um_convert.py`), the chat
     zips in `zip/`.
- **Pending:** the instructor's chat-app runs (Claude.ai, ChatGPT, Gemini
  Task) of the §12 prompts, and a manual check of tier 3 in Safari and
  Firefox.
- **Known, accepted:** inline `<!-->` follows CommonMark, not Marpit;
  indented-code detection is a heuristic; `node file.js.txt` checked on
  Node 25 only.
- **Decisions:** Q1-Q16 (§2), plus the later decisions listed under the
  table there.

## 1. Goal

An Agent Skill, `marp-um`, that writes and builds Marp lecture decks for
STEM courses (BIOSTAT 602, 607, 615, 666, 815, 866; EECS 280):

- works in Claude.ai, ChatGPT and Gemini (uploaded zip) and in coding
  agents (Claude Code, Codex, Copilot, Antigravity);
- builds slides HTML, student notes HTML and instructor notes HTML from one
  Marp `.md`, with math and code rendered correctly in all three;
- ships a UM-style default theme plus neutral themes, and a generator for
  other schools' colors;
- lives in the `hyunminkang/skills` repository next to `canvas-quizbank`,
  with the same packaging, tests and MkDocs documentation.

## 2. Decision log

| # | question | decision |
|---|---|---|
| Q1 | jobs | **A. new deck from material or a topic** is primary; **C. convert** and **D. revise** are core; **B. build a hand-written `.md`** comes along as a bonus. |
| Q2 | themes | **`umich`** (default), **`classic`**, **`chalk`**, plus `make_theme.py` for any two colors. **No logo or wordmark, ever.** All themes share umich's density (27px base, tight padding); only the palette differs. |
| Q3 | rules | Universal authoring rules in `references/authoring-guide.md`. Course specifics in an optional `slides_profile.yaml`, which **the skill drafts from intake answers** and offers to save; users rarely edit it by hand. Ships `umich.yaml` (a generic University of Michigan course with placeholder details) + a blank template only. |
| Q4 | outputs | **Three HTML files by default**: slides, student notes, instructor notes. The user opts out by asking. Job A writes `ask:`/`answer:`/`pitfall:`/`note:` callouts by default. |
| Q5 | gating | **Coding agents:** no intake, no stops; build in one shot from the request, profile and defaults (listed in the hand-over), then iterate by request. **Chats:** intake → outline stop → **5-slide pilot stop** → full build. "Just build it" skips stops. A **review page** with per-slide comment boxes and **Copy feedback** is built in both. |
| Q6 | code truth | Run every code block that shows output and paste the real output. Code that can't run in the sandbox gets a visible placeholder, an `<!-- unverified: ... -->` marker, a file in `snippets/`, and `fill_outputs.py` to fill it locally. Never translate R to Python to fake output. **No notebooks**; code snippets only. |
| Q7 | self-contained | Images, fonts and slide math live inside every HTML file. Notes load MathJax from the CDN at view time (readers are assumed online); `--offline` bundles it. |
| Q8 | conversion | **PDF is the main input**, whatever made it (PowerPoint, Beamer, Keynote). `.pptx` is a cheap secondary input. Beamer `.tex` source is not an input. Faithful vs. reworked is the **user's call in the request**; asked once if unclear. |
| Q9 | PDF content | Figures are **cropped** from page renders with AI-written alt text (redrawn only on request). Equations are **retyped as LaTeX** and listed next to their source page in the hand-over and review page. With no PDF renderer, the AI reads the uploaded PDF and figures become placeholders. |
| Q10 | engine | Three tiers (§6). Tier 3 (no Node) uses a simpler viewer. Vendored bundles accepted. The user will judge the look from real output. |
| Q11 | syntax | **Standard Marp, editable by hand.** The build renders any valid Marp and never rewrites the `.md`. `>` blockquote = in-flow **box** (bold lead phrase = title). Code fences use standard labels. **No chip, no `<div>` layouts**, no fragments. Figure beside text = `![bg right:40% fit](...)`. |
| Q12 | chat downloads | **`<deck>.zip`** (everything, in a folder `<deck>/`) + **`<deck>.html`** (slides, opens with one click). Pilot stop: `<deck>_review.html` only. Coding agents: loose files, zip on request. |
| Q13 | tests | Seven prompts (§12) on four inputs: a topic prompt (**bootstrap**), and three public PDFs (602 wi13 lec02, 615 fa12 lec03, 666 2017 lec02). |
| Q14 | docs | Make the existing site multi-skill; add a `marp-um` section; touch canvas-quizbank pages only where shared facts changed (§11). |
| Q15 | export | **HTML only.** No PDF, no PPTX, no print stylesheet. |
| Q16 | presenter notes | **`<deck>.html` carries no comments at all.** Every comment is stripped before rendering, and there is no presenter edition. The instructor notes HTML is the instructor's companion. A build check fails if any comment text appears in the slides. |

Later decisions (2026-11-03):

- **Faithful conversions keep source errors.** Apparent errors in the
  source (math typos, wrong subscripts, wrong conditioning, missing
  factorials, wrong totals) stay exactly as written on the slide. Each is
  flagged in that slide's instructor note and in a hand-over list (slide,
  source page, what looks wrong, suggested correction); nothing on the
  slide changes unless the instructor asks. A faithful conversion also adds
  no section dividers, explanatory bullets or captions; additions go to
  instructor notes, and "(cont.)" titles are the only new slide text. A
  reworked conversion may correct errors and lists each correction.
- **`title_order` profile field:** `title-first` (default: `#` lecture
  title, `##` course line) or `course-first` for a new deck's title slide.
  A converted deck keeps the source's title hierarchy.
- **Measured overflow:** with Chrome, Chromium or Edge the build measures
  every slide headless (`measure_slides.py`) and reports overflow and
  wrapped bullets; without a browser the check is an estimate.
- **Generic example profile:** the shipped example is `umich.yaml`, a
  University of Michigan course with placeholder details (R and Python side
  by side, console output, `title_order: course-first`), not a real course.

## 3. Jobs and flows

| job | input | flow in a chat | flow in a coding agent |
|---|---|---|---|
| A. new deck | topic, outline, notes, paper, syllabus line, old slides | profile → intake → outline stop → pilot stop → draft → verify → build → check → hand over | profile → draft → verify → build → check → hand over |
| B. build | a `.md` (or the deck zip) | build → check → hand over; never edits the `.md` | same |
| C. convert | PDF (main), `.pptx` | extract → intake → outline stop → pilot stop → write → verify → build → check → hand over | extract → write → verify → build → check → hand over |
| D. revise | the deck zip or `.md` + requests or pasted review feedback | apply slide-addressed edits (exact-string edits) → rebuild → hand over; never restyle untouched slides | same |

Stops are skipped on "just build it". In a coding agent, the outline stop
happens only when asked, and job C asks "faithful or reworked?" only when
the request is silent on it.

**Intake** (chats; one message, at most four questions, each with a
default; only what neither the request nor the profile answers): audience
and level; length (minutes or slides); code languages; sections to include
or skip; for C, faithful or reworked. On a first run it also offers to save
the answers as `slides_profile.yaml`.

**Outline stop:** one screen with sections, each slide's title and key
message, which slides carry code/math/figures, the running example, and what
is left out.

**Pilot stop:** about five representative slides built for real (title, math,
code with output, figure, table), delivered as `<deck>_review.html`.

## 4. Deck format (what the `.md` looks like)

Plain Marp; a person can edit it in any editor and see it in the VS Code
Marp preview (the zip ships `.vscode/settings.json` registering the theme;
the README says to open the deck folder with **File → Open Folder** and trust
it, since VS Code reads the setting only from a trusted workspace folder).

```markdown
---
marp: true
theme: umich
paginate: true
math: mathjax
title: "Lecture 2: Factorization Theorem"
footer: "BIOSTAT 602: Statistical Inference"
---
<!-- _class: lead -->
# BIOSTAT 602
## Lecture 2: Factorization Theorem

---

## Sufficient statistics

> **Theorem (Factorization).** $T(X)$ is sufficient for $\theta$ iff
> $f(x \mid \theta) = g(T(x) \mid \theta)\, h(x)$.

- One key message per slide

<!-- ask: Is the sample median sufficient for a normal mean? -->
<!-- answer: No; ... -->
```

| element | syntax |
|---|---|
| slide break | `---` |
| slide title | `## Title` |
| title / section divider | `<!-- _class: lead -->` |
| box (definition, theorem, key idea) | `> **Label.** text`: in place, accent bar, bold lead phrase as title |
| code | fenced with a standard label: `r`, `py`/`python`, `cpp`, `c`, `java`, `bash`, `make`, `sql`, `text` |
| console output | `> ` / `>>> ` prompts inside the fence, never `#>` comments |
| figure beside text | `![bg right:40% fit](images/x.png)`: `fit` keeps a whole plot (the default `cover` crops it) |
| figure size | `![w:600](images/x.png)` |
| dialogue slide | `<!-- _class: chat -->`: blockquotes become in-flow conversation turns (no bold-lead title, chip-blue background) |
| screenshot to capture later | `<!-- _class: slot -->`: the slide's box is drawn as a dashed placeholder (a section class; no HTML) |
| one-off tweak | `<style scoped>` |
| instructor callouts | `<!-- note: / instructor: / ask: / answer: / pitfall: / timing: / background: ... -->`: instructor notes only |
| author-only comment | `<!-- ... -->` with no kind: stays in the `.md`, reaches no output |
| unverified output | `<!-- unverified: reason -->` + placeholder |

No comment of any kind reaches `<deck>.html` (Q16). Code lines stay at most
~100 characters; longer lines make Marp shrink the whole block.

## 5. Themes

- **One flat CSS file per theme.** `make_theme.py` fills a template
  (`themes/_template.css` + a palette) and writes `umich.css`,
  `classic.css`, `chalk.css`. Each file has literal hex colors only: no
  `var()`, no `light-dark()`, no `@import` (not even Marp's `default`). It
  declares its own size (`@size 16:9 1280px 720px`, plus `4:3` for
  converted 4:3 decks), header, footer and page number. The template is a
  dev-time file; only the flat files ship and register.
  - This removes the CSS flattening step for the theme, makes the
    accessibility checker exact, and lets VS Code and every tier register
    one file.
- Palettes:
  - `umich`: blue `#00274C`, maize `#FFCB05`, as in a University of
    Michigan course theme.
  - `classic`: white paper, slate ink, teal accent.
  - `chalk`: dark slate paper, light ink, amber accent; every rule states
    its background next to its color.
- **Code colors per palette.** `umich` and `classic` use the code colors
  of a University of Michigan course theme (≥4.5:1 on `#f6f8fa`); `chalk`
  gets a dark set
  checked to 4.5:1 on its code background.
- Each theme starts with `/* @paper #… @ink #… */` metadata; the
  accessibility scripts read paper and ink from it instead of hard-coded
  constants.
- Fonts: Atkinson Hyperlegible + JetBrains Mono (both SIL OFL), embedded
  once, as base64 `@font-face` inside each theme file (Gemini rejects
  `.woff2` files). The notes reuse the same `@font-face` block, so no
  Google Fonts link anywhere.
- `make_theme.py --name osu --primary '#BB0000' --accent '#666666'` writes
  a new theme the same way and fails if any text/background pair is below
  4.5:1.
- A course that already has its own theme keeps it; `umich` is the general
  successor of a University of Michigan course theme (no bottom chip).

## 6. Rendering engine

Pins: **marp-core 4.4.0** (marp-cli 4.5.1 depends on it). Avoid v5, a
release candidate in which Shiki replaces highlight.js.

| tier | when | how | viewer |
|---|---|---|---|
| 1 | `marp` on PATH **and** `marp --version` reports marp-cli 4.5.x / marp-core 4.4.x | marp-cli `--no-stdin` | Marp bespoke: keys, swipe, fullscreen, overview |
| 2 | `node` ≥ 18 (ChatGPT; probably Claude.ai; any laptop with Node but another marp version) | the vendored **marp-core 4.4.0** bundle run with plain `node`, wrapped in marp-cli's bespoke template (`bespoke.js`, vendored, MIT) | same as tier 1 |
| 3 | no Node (Gemini; locked sandboxes) | stdlib Python writes HTML holding the deck Markdown + the same marp-core bundle; renders itself on open, offline | own viewer (below) |

- **One engine file** (`marp-core.bundle.js`, ~3.9 MB) serves tiers 2 and
  3. The earlier plan of a separate single-file marp-cli bundle (~8.8 MB,
  needs `bespoke.js` beside it, drags in puppeteer and friends) is dropped.
  Implementation step 2 must prove that marp-core + `bespoke.js` gives the
  same HTML as marp-cli 4.5.1; if not, tier 2 falls back to tier 3.
- Tier 1 with any other marp version is not used: the build drops to tier
  2 when Node exists, because the accessibility fixes match one marp-cli
  version's CSS.
- `build_deck.py` picks the tier automatically and reports it; `--engine
  1|2|3` forces one.
- Math: MathJax to inline SVG (tiers 1-2 at build time, tier 3 at view
  time). No CDN.

### Tier 3 viewer

- Deck Markdown embedded as base64 (no `</script>` breakage).
- After rendering: marp-core's `browser()` observer (auto-scaling of long
  code and headings), the SVG polyfill for Safari, and a post-render hook
  that applies what the build applies in tiers 1-2: table captions and
  `scope`, links in a new tab, `aria-label` on math.
- Viewer: arrow keys, click, swipe, fullscreen, slide counter, `#12` deep
  links, overview grid, accessible controls; a progress indicator while
  math renders.
- **Save rendered copy** button: writes the rendered DOM as a static HTML
  file. Canvas/Ally reads files statically and would otherwise see an
  almost empty page, so the hand-over says to post either a tier-1/2
  rebuild or this saved copy.
- Images are data URIs inside the embedded Markdown before embedding.
- Build-time checks that need rendered HTML are reported as **"not run
  (tier 3)"**, never as passed; the review page reports math errors at view
  time.
- Step 2 of §16 times tier-3 opening on a large real course deck (about
  540 formulas).

## 7. Build pipeline and scripts

`build_deck.py deck.md [--out DIR] [--theme NAME] [--no-notes] [--no-instructor] [--offline] [--engine 1|2|3]`
replaces `build_deck.sh`. Every script normalizes CRLF first and treats a
missing front matter as empty. Steps:

1. `check_deck.py`: front matter, theme name, images present, fences
   labeled, unbalanced `$`, overflow estimate (report only; `![bg` lines take
   no height and narrow the text column; a box or `$$` block counts once
   plus its lines), `unverified` list.
2. **Strip all comments** into a temporary copy of the `.md` (the source is
   never edited), then render slides (tier 1/2/3).
3. `make_notes.py`: student + instructor notes.
   - **Math protected**: every `$…$` / `$$…$$` span outside code is
     swapped for a token before Markdown and restored, HTML-escaped,
     afterwards. Fixes the damage found in notes built by an existing
     course's deck pipeline (`\\` losing a backslash, `_{…}` pairs
     becoming `<em>`).
   - **Code highlighted** with highlight.js and the theme's code colors.
     In tiers 1-2 that's at build time with the bundle's copy, so there's no
     script in the page. In tier 3 it's inline at view time.
   - Marp image keywords (`bg`, `right:40%`, `fit`, `w:`, filters, …)
     stripped from alt text; background images sized for reading.
   - Python-Markdown **3.9.x** vendored (pure Python, works on 3.9+),
     extensions passed by dotted path, `_vendor` first on `sys.path`.
4. Accessibility, tiers 1-2: `a11y_slides.py` (controller chrome),
   `a11y_css.py` (marp-cli chrome CSS only; reports patterns it could not
   match), `a11y_tables.py` (captions, `scope`), `aria-label` with the TeX
   source on each slide-math SVG.
5. `inline_images.py`: data URIs for `src=` **and** `url(&quot;…&quot;)` /
   `url(&#39;…&#39;)` (Marp background images). A missing local image fails
   the build. `links_new_tab.py`.
6. `make_review.py`: `<deck>_review.html`, the slides plus comment boxes
   and **Copy feedback**. Comments are kept in the browser's local storage.
   The page measures each slide in the browser and flags overflow, and it
   lists retyped equations and unverified outputs.
7. Build stamp, then checks:
   - **fatal**: comment text in `<deck>.html` = 0; instructor callouts in
     student notes = 0; math errors = 0 (tiers 1-2); notes TeX equals the
     `.md` TeX byte for byte; theme-content contrast; tables.
   - **warning**: marp chrome contrast; file size over the budget (§9).

Script map (every script that an existing course's deck pipeline,
`build_deck.sh`, calls):

| existing pipeline script | in marp-um |
|---|---|
| `build_deck.sh` | `build_deck.py` |
| `flag_overflow.py` | inside `check_deck.py` (heuristic fixed as above) |
| `make_notes.py` | `make_notes.py` (math protection, highlighting, alt-text fix) |
| `a11y_slides.py`, `a11y_css.py`, `a11y_tables.py` | same names; paper/ink from theme metadata |
| `inline_html_images.py` | `inline_images.py` (background images) |
| `links_new_tab.py` | same |
| `check_tables.py`, `check_css_a11y.py` | same (contrast reads the flat theme) |
| `beamer2marp.py`, `lint_consistency.py`, notebook and homework scripts | left out (course-specific) |

Other scripts:

| script | job |
|---|---|
| `extract_pdf.py` | uses whatever is present: text from `pdftotext` or pypdf; page PNGs from `pdftoppm` or pypdfium2; frame grouping (§8); writes `outline.md`. Shares its PDF code with canvas-quizbank's `extract_material.py` (copied; a test checks that the shared functions match) |
| `crop_figure.py` | crops a region of a page render: `pdftoppm -x -y -W -H` or Pillow; sized to at most 2× display width; JPEG for photographic pages |
| `extract_pptx.py` | stdlib: slide text, notes, images |
| `make_theme.py` | flat theme from a palette, with contrast check |
| `fill_outputs.py` | runs `snippets/` locally (R, Python, C++), replaces placeholders |
| `package_deck.py` | the zip and the standalone slides HTML; README with the hand-over notes; size budget |

Python 3.9+, standard library + vendored code (Python-Markdown, PyYAML)
only; PDF tools are used when present. Scripts are referenced as
`scripts/...` relative to `SKILL.md` (claude.ai copies the whole folder;
`${CLAUDE_SKILL_DIR}` is Claude Code only).

## 8. Conversion details

- Any PDF is handled the same way, Beamer-made or not.
- **Frame grouping** (overlay pages of one frame), in order of trust:
  1. PDF `/PageLabels`, read with pypdf when present or a stdlib parser,
     *only if plausible*: the xdvipdfmx TeX driver writes frame indices
     instead of page labels (both sample Beamer PDFs), and such trees are
     rejected;
  2. Beamer's `k / N` footer counter;
  3. text continuation: page N+1 starts with page N's text, or keeps its
     title and contains all its words (pdftotext reorders equation pieces).

  If none applies: one slide per page, and the hand-over says so. Page
  renders are on by default (`--no-pages-png` turns them off), because
  identical-text pages are told apart by their images.
- **Text reveals merge into one slide in the final state**; **figure
  builds become one slide per page**. The hand-over says "102 pages → 27
  slides; merged reveals on …".
- Too long for one slide → "(cont.)" slides; nothing rewritten unless the
  user asked for a reworked deck. A faithful conversion keeps apparent
  source errors as written and flags them (§2, later decisions).
- Equations retyped from the page image; every slide with a retyped
  equation is listed with its source page in the hand-over and review page.
- Figures cropped with `crop_figure.py`, with alt text. No renderer and no
  Pillow: placeholders, listed in the hand-over.

## 9. Deliverables

| where | `<out>` | delivered |
|---|---|---|
| Claude.ai | `/mnt/user-data/outputs/` | `<deck>.zip` + `<deck>.html` (present with a file tool if one exists) |
| ChatGPT | `/mnt/data/` | the same two, linked as `sandbox:/mnt/data/...`; download promptly |
| Gemini Task | working directory | the same two as download links (a loose `.md` would open in Gemini Canvas, so it stays inside the zip) |
| coding agents | next to the `.md` | loose files; zip on request |

Zip contents (`<deck>/`):

- `<deck>.md`, `<deck>.html`, `<deck>_notes.html`,
  `<deck>_notes_instructor.html`, `<deck>_review.html`
- `images/`, plus `snippets/` and `fill_outputs.py` if any output is
  unverified
- `slides_profile.yaml`, `.vscode/settings.json`, the theme's one CSS file,
  `README.md`

Uploading the zip in a later chat restores everything for job D.

**Size budget.** Each image is stored once per HTML file, so a figure-heavy
deck repeats it four or five times; real course decks' slide files are
already 15-19 MB. Mitigations:

- crops at most 2× display size;
- JPEG for photographic pages;
- `package_deck.py` warns above 15 MB per HTML and 50 MB per zip.

## 10. Skill folder

```
skills/marp-um/
├── SKILL.md                      short: setup, entry points, flows, hand-over
├── references/
│   ├── authoring-guide.md        universal slide rules (from instructor reviews)
│   ├── syntax.md                 the deck format of §4
│   ├── conversion.md             PDF/PPTX rules of §8
│   ├── profile.md                profile fields and the intake questions
│   └── platforms.md              tiers, sandbox facts, download paths
├── themes/  umich.css classic.css chalk.css          (flat, fonts inside)
├── scripts/ build_deck.py check_deck.py make_notes.py
│            a11y_slides.py a11y_css.py a11y_tables.py
│            check_tables.py check_css_a11y.py
│            inline_images.py links_new_tab.py make_review.py
│            extract_pdf.py crop_figure.py extract_pptx.py
│            make_theme.py fill_outputs.py package_deck.py
│            viewer/   tier-3 viewer and review page JS/CSS
│            _vendor/  marp-core.bundle.js  bespoke.js  highlight.js
│                      mathjax-tex-svg.js (for --offline)  markdown/  yaml/
│                      LICENSES
└── examples/
    ├── smoke-test/smoke.md       every feature on ~12 slides, incl. bg images
    ├── profiles/ umich.yaml template.yaml
    └── rejected-patterns.md
```

Packaging (`tools/build_zips.py`):

- Add `.js` to the Gemini extension list. Gemini's help page lists `.js`
  under accepted code files, checked 2026-11-03; that source and date go in
  a comment beside the list. Loaders also accept `<name>.js.txt`.
- `load_yaml` looks for a `_vendor` folder that actually has `yaml/`.
- Warn when a skill exceeds 10 MB or 100 files: Perplexity and Microsoft
  365 Copilot Cowork cap uploads there. Target: marp-um under 10 MB (about
  3.9 MB engine, 0.5 MB fonts, 2 MB MathJax).
- Description ≤ 200 characters (claude.ai limit).

## 11. Documentation (MkDocs)

- `index.md`, `README.md`: skills table with both skills; marp-um thumbnails.
- `install.md`: made skill-neutral. **Gemini Spark → Gemini Task**
  everywhere:
  - `README.md` line 39, `docs/index.md`, `docs/install.md` (eligibility
    list, "Switch to Spark", troubleshooting line 469) and
    `docs/canvas-quizbank/install.md`;
  - upload at **Customize → Skills → Create → Upload** (web or Mac app);
    use with the **Chat / Task** toggle and `@`;
  - eligibility rechecked and dated;
  - historical sample labels ("Spark, Flash 3.8") stay as recorded.
- A per-skill note that marp-um needs a host accepting 10 MB if it ends up
  larger.
- `marp-um/` pages:
  - Overview · Install · Using the skill · Writing slides by hand
  - Themes (screenshots, `make_theme.py`) · Course profiles (an intake
    sketch for each target course: 602 math, 280 C++/bash, …)
  - Examples (bootstrap, 602, 615, 666) · Test prompts
  - Authoring guide (included from the skill) · How it works (tiers, dated
    platform facts) · Scripts · Troubleshooting (e.g. "VS Code preview shows
    plain Marp") · Rejected patterns
- `development.md`: generalized; bundle builds, size check.
- This design document stays in `docs/` for maintainers and is listed in
  `exclude_docs` in `mkdocs.yml`, so it is never built or published.

## 12. Test plan and examples

Each example lives in `samples/marp-um/<example>/`:

- `input/`: the material and a paste-ready `prompt.txt`
- `output/<platform>/`: what each platform handed back

**Outputs:** Claude Code outputs are generated in the implementation session
and double as the first end-to-end test. Claude.ai, ChatGPT and Gemini Task
outputs come from the instructor's runs of the same `prompt.txt`.

| # | prompt (draft wording) | input | checks |
|---|---|---|---|
| 0 | "Use marp-um to build its smoke-test deck and tell me which engine tier ran." | shipped `smoke.md` | tier and Node version reported; 10 named things to check |
| 1 | "Use marp-um to make a 20-minute lecture on the bootstrap for first-year PhD biostatistics students, with R code." | none | intake → outline → pilot → build |
| 2 | "Convert the attached lecture into marp-um slides. Keep the content faithful." | `Bios602-wi13-lec02-presentation.pdf` (102 pages / 27 frames) | equations, boxes, reveal merging |
| 3 | "Convert the attached lecture into marp-um slides, update the C++ to modern C++17, and run every snippet." | `Bios615-fa12-lec03-presentation.pdf` | C++ highlighting, run-and-paste, placeholders without a compiler |
| 4 | "Convert the attached lecture into marp-um slides. Keep the content faithful." | `666.2017.02_-_Hardy_Weinberg_Equilibrium.pdf` | figure crops, alt text |
| 5 | "Here is my deck zip and my review feedback; apply it." + pasted feedback | zip from #1 | round trip |
| 6 | "Make a marp-um theme in Ohio State colors and rebuild the smoke test with it." | none | `make_theme.py`, contrast check |

The 666 file is a different file from canvas-quizbank's `666.02.pdf`. Both
lectures are public, by the instructor.

Unit tests (`tests/test_marp_um.py`, stdlib):

- no comment text in the slides; no callouts in the student notes;
- notes TeX identical to the `.md` (cases `\{ \}`, `\\`, `x^*`,
  `a_{i} b_{i}`, `a<b`);
- background images inlined; Marp keywords stripped from alt text;
- theme contrast for all three themes;
- frame grouping on a synthetic PDF with page labels;
- CRLF and no-front-matter decks; packaging contents;
- the `.md` is never modified;
- the tier-3 page renders (headless Chrome when available, skipped
  otherwise).

## 13. Platform facts (checked 2026-11-03)

| | Node | network installs | in-chat HTML preview | files out |
|---|---|---|---|---|
| Claude.ai | very likely (Anthropic's pptx skill uses it) | npm/PyPI by default on personal plans; **Enterprise defaults to off**; CDNs never | unknown for output files | `/mnt/user-data/outputs` |
| ChatGPT | Node 22 (unofficial reports) | broken since July 2026; offline wheels advised | Canvas gone since GPT-5.5; code-block Preview only for small inline HTML | `/mnt/data` |
| Gemini | unknown; scripts documented only in **Task** (formerly Spark) | none | none: skills don't work with Gemini Canvas | download link |

Python-Markdown is not preinstalled anywhere checked; it is vendored.

## 14. Defaults chosen without a question

- Notes file names `<deck>_notes.html` / `<deck>_notes_instructor.html`;
  build stamp `marp-um-build <time>`.
- Accessibility fixes and checks always on; math gets `aria-label`s with
  its TeX source.
- MathJax for slides and notes. KaTeX is not used: marp-core renders
  MathJax to SVG without fonts, and using MathJax in the notes too keeps the
  TeX subset the same everywhere.
- Theme names `umich`, `classic`, `chalk`.
- `instructor:` stays an alias of `note:`.

## 15. Open risks

1. Tier 3 look, opening time on large decks, and the saved-copy path for
   Canvas: unproven until you see real output.
2. Tier 2 depends on marp-core + `bespoke.js` matching marp-cli's output
   (§6); fallback is tier 3.
3. Claude.ai: whether output HTML previews in chat; Node version.
4. Gemini: whether scripts run outside Task; output size limits.
5. UM Claude.ai (likely Enterprise): egress may be off. The design needs no
   network, so this only rules out the npm fast path.
6. Deck size for figure-heavy conversions (§9).

## 16. Implementation order (after approval)

1. Theme template, `make_theme.py`, the three flat themes; smoke deck in
   tier 1; **you review screenshots**.
2. Vendored engine; tiers 2 and 3 on the smoke deck, plus a large real
   course deck for opening time; **you compare tiers**.
3. Notes (math protection, highlighting), accessibility steps, review page,
   checks, packaging; `SKILL.md` + references.
4. Conversion scripts; Claude Code runs of examples 1-4 into `samples/`.
5. Docs, tests, zips; then your chat-platform runs with the §12 prompts.
