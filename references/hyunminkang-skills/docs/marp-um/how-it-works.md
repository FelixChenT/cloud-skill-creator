# How it works

The deck `.md` is the only source. The build reads it, never changes it,
and writes every HTML file from it, so a fix always goes into the `.md`
and a rebuild.

## What happens in a build

`build_deck.py <deck>.md` runs these steps and prints a line for each
check ([all scripts](scripts.md)):

1. **Check the deck** (`check_deck.py`): the theme exists, images exist,
   code fences have a language, every `$` closes, which slides probably
   overflow, which outputs are unverified. An error stops here.
2. **Render the slides** from a copy of the deck with **every comment
   removed**, in the best engine tier available
   ([Engine tiers](#engine-tiers), below). In tiers 1-2 the
   accessibility fixes are applied to the HTML right away; a tier-3 page
   applies the same fixes in the browser when opened.
3. **Write the notes** (`make_notes.py`), student and instructor editions,
   from the same `.md`. Math is protected from the Markdown converter, so
   the notes carry exactly the TeX of the slides; code is colored with the
   slides' highlighter and colors.
4. **Write the review page** (`make_review.py`).
5. **Stamp and check** every page (below), and exit with an error if any
   fatal check fails.
6. **Measure** overflow and wrapped bullets and titles in a headless
   browser, when one is found. Tiers 1-2 measure a light copy of the
   rendered slides (only the measuring code added, no engine), which takes
   seconds even in a slow sandbox; tier 3 measures the review page, which
   first draws every slide with the engine. Both run the same measuring
   code, `viewer/measure.js`, and agree slide for slide.

Then, in a chat, `package_deck.py` makes the two downloads and writes the
hand-over reply (`handover.txt`) from the build's facts; in a coding agent,
`build_deck.py --handover` writes it.

## Accessibility fixes and checks

The fixes come from what Canvas's accessibility checker (Ally) flags on
Marp decks. They are always on.

| fix | where |
|---|---|
| every table gets a caption (the slide title, hidden on slides) and `scope` on header cells | slides, notes |
| every formula gets its TeX source as its `aria-label` | slides |
| Marp's on-screen controls get solid colors and readable labels | slides (tiers 1-2) |
| every link opens in a new tab (Canvas shows files in a frame) | slides, notes |
| images become part of the file (data URIs), including background images | every page |

| check | on failure |
|---|---|
| no comment text in the slides, the review page or the student notes | build fails |
| no instructor callouts in the student notes | build fails |
| no math errors in the slides (tiers 1-2) | build fails |
| the notes' TeX equals the deck's, formula by formula | build fails |
| every text color in the theme and the deck's styles at least 4.5:1 on its background | build fails |
| every table has a caption and header scopes | build fails |
| every local image found, and none left as a path | build fails |
| contrast of the viewer controls | warning |
| a page over 15 MB | warning |
| slides estimated to overflow; images without alt text; unverified outputs | warning |

In a tier-3 build, checks that need the rendered slides print
"not run (tier 3)", never "ok"; the review page reports math errors and
overflow when you open it.

## What is inside each file

| file | carries | needs a network? |
|---|---|---|
| slides, tiers 1-2 | slides with math drawn as SVG, images, fonts, Marp's viewer | no |
| slides, tier 3 | the deck, images, theme and the engine (about 3.4 MB), which draws the slides when opened | no |
| student and instructor notes | text, images, fonts, colored code | MathJax loads from the jsDelivr CDN when opened, unless built with `--offline` (about 2.3 MB more per file) |
| review page | the deck, images, theme and the engine; it draws itself when opened | no |

## Sizes

Measured on the 12-slide smoke-test deck with two figures (2026-11-03):

| file | tier 2 | tier 3 |
|---|---|---|
| `smoke.html` | 0.6 MB | 4.0 MB |
| `smoke_notes.html` (each edition) | 0.4 MB | 0.4 MB |
| `smoke_notes.html` with `--offline` | 2.7 MB | 2.7 MB |
| `smoke_review.html` | 4.0 MB | 4.0 MB |
| `smoke.zip` (everything) | 2.5 MB | |

Each HTML file carries its own copy of every image, so a figure-heavy
deck stores each figure four or five times. The agent keeps crops at most
twice their display size and uses JPEG for photographs;
`package_deck.py` warns above 15 MB per HTML file and 50 MB per zip.

## Status

Checked on 2026-11-03 unless noted.

| part | status |
|---|---|
| slides, tier 1 (marp-cli 4.5.1) and tier 2 (bundled engine with Node) | byte-identical HTML, checked on the smoke-test deck |
| slides, tier 3 (no Node) | renders the same slides; differs from tier 2 only by a table caption that is hidden on the slides. Manual check in Safari and Firefox pending |
| notes, review page, accessibility fixes and checks, packaging | covered by the repository's unit tests, which pass |
| PDF and PowerPoint conversion | covered by unit tests; three public lectures converted in Claude Code ([Examples](examples.md)) |
| coding agents | Claude Code runs of the four [examples](examples.md) (a topic prompt and three lecture PDFs) and the smoke-test deck, all in tier 2 with every check passing (macOS); each example checked by an independent review: code re-run, every slide compared with its source page |
| Claude.ai, ChatGPT | the smoke test passed in both ([examples](examples.md)); the other [test prompts](test-prompts.md) are being run, and their outputs will be added to the examples |
| Perplexity, Microsoft 365 Copilot Cowork | untested; they take a zip with `SKILL.md` at its root, which marp-um does not ship |
| Canvas | the checks target what Canvas's accessibility checker flags; not yet confirmed by posting a marp-um deck to Canvas |

## Platform reference

The rest of this page is the skill's own `references/platforms.md`: what
the agent reads to find out where it runs, which tier to expect, and how
to hand files over.

--8<-- "skills/marp-um/references/platforms.md:2:"
