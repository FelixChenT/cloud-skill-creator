# Scripts

The agent runs these for you, but they also work by hand. They live in
`skills/marp-um/scripts/` and need only Python 3.9 or newer;
Python-Markdown, PyYAML and the JavaScript engine are bundled in
`scripts/_vendor/`. Node 18+ is used when present. Every Python script
prints its options with `--help`. Paths below are relative to the skill
folder.

Most of the time you need only two: `build_deck.py`, and in a chat
`package_deck.py`.

## Build

| script | what it does |
|---|---|
| `build_deck.py` | the whole build: checks the deck, renders the slides, writes both notes and the review page, applies the accessibility fixes, runs every check, and measures overflow and wrapped bullets in a headless browser when one is found; with `--handover`, writes the coding agent's hand-over reply; exits 1 on a fatal problem |
| `check_deck.py` | checks a deck before building (theme, images, fence labels, `$` balance, math written with `\(` `\)` or `\[` `\]` instead of `$` and `$$`, alt text) and estimates which slides overflow; never changes the deck |
| `engine.py` | renders the slides alone, in tier 1, 2 or 3 (detected, or forced with `--engine`) |
| `measure_slides.py` | opens a page in headless Chrome, Chromium or Edge and reports the slides that overflow and the bullets and slide titles that wrap onto a second line: a tiers 1-2 slides page through a light copy (the rendered slides and only the measuring code, `viewer/measure.js`; seconds), or a review page, which first draws every slide with the engine (tier 3); `build_deck.py` runs it for you |

```bash
python3 scripts/build_deck.py DECK.md [--out DIR] [--theme NAME|THEME.css]
        [--no-notes] [--no-instructor] [--no-review]
        [--pilot] [--offline] [--engine 1|2|3] [--measure | --no-measure]
        [--handover] [--json]
python3 scripts/check_deck.py DECK.md [--theme NAME|THEME.css] [--json]
python3 scripts/engine.py DECK.md --theme themes/umich.css -o OUT.html [--engine 1|2|3]
python3 scripts/measure_slides.py DECK.html|DECK_review.html [--browser PATH] [--json]
```

`build_deck.py` options:

| option | effect |
|---|---|
| `--out DIR` | write the pages to DIR instead of next to the deck (needed when the deck's folder is read-only) |
| `--theme` | a built-in theme name, a `<name>.css` beside the deck, or a CSS file; default: the deck's `theme:`, else `umich` |
| `--no-notes` / `--no-instructor` / `--no-review` | leave out both notes / the instructor notes / the review page |
| `--pilot` | write only the pilot page, `<deck>_pilot.html`: a review page of about five representative slides (the slides and notes are still built and checked in a temporary folder) |
| `--offline` | embed MathJax in the notes |
| `--engine N` | force engine tier 1, 2 or 3 |
| `--measure` / `--no-measure` | measure overflow and wrapped bullets and titles in a headless browser, or keep `check_deck.py`'s estimate. Default: measure when Chrome, Chromium or Edge is found. Tiers 1-2 measure the rendered slides page, tier 3 the review page. The summary says `measured in <browser> (headless, the slides page)` (or `the review page`), `estimate only` (no browser) or `measuring failed in <browser>: <reason>; estimate only` |
| `--handover` | write the coding agent's hand-over reply to `DIR/handover.txt` and print it after the summary: the file paths, tier and reason, slide count, theme, slide size, overflow and wraps (measured or estimated), the unverified-output line, retyped equations with their source pages, apparent source errors kept as written, and the review steps |
| `--json` | print the summary as JSON |

The summary's last line before `Build OK` lists the unverified output to
copy into the hand-over, e.g. `Unverified output: slides 7, 12
(snippets/slide-07.R, snippets/slide-12.R): run fill_outputs.py, then
rebuild.` A file in `snippets/` that no placeholder names is a warning: it
is not unverified output, and `fill_outputs.py` never runs it. A full
build that passes also leaves a small hidden record, `.<deck>.marp-um.json`,
next to the pages: the facts `package_deck.py` puts into the hand-over.

`measure_slides.py` finds the browser from `--browser`, then the
`CHROME_PATH` environment variable, then the usual install locations on
macOS and the `PATH`. It uses a throw-away profile, so your own browser and
the comments saved in your review pages are never touched. Without a
browser it exits with code 2.

## Notes and accessibility

| script | what it does |
|---|---|
| `make_notes.py` | writes the student or instructor notes from the deck: math protected, code colored, instructor callouts labelled by kind (instructor edition only) |
| `a11y_slides.py` | makes Marp's on-screen controls readable by accessibility checkers (tiers 1-2) |
| `a11y_css.py` | rewrites the viewer's translucent CSS colors as solid ones a static checker can read (tiers 1-2) |
| `a11y_math.py` | gives each formula in the slides its TeX source as an `aria-label` |
| `a11y_tables.py` | adds a caption and header `scope` to every table |
| `check_tables.py` | fails when a table lacks a caption or a header cell lacks a scope; warns, naming the slide, when a table's header row has an empty cell |
| `check_css_a11y.py` | checks every text color against its background (4.5:1) and em/rem font sizes, the way a static checker reads CSS |
| `inline_images.py` | puts local images inside the HTML as data URIs, background images included; a missing image is an error |
| `links_new_tab.py` | makes links open in a new tab |

```bash
python3 scripts/make_notes.py DECK.md --out OUT.html --edition student|instructor \
        --theme themes/umich.css [--offline]
python3 scripts/a11y_slides.py SLIDES.html [...] [--theme THEME.css] [-q]
python3 scripts/a11y_css.py SLIDES.html [...] [--theme THEME.css] [-q]
python3 scripts/a11y_math.py SLIDES.html --deck DECK.md [-q]
python3 scripts/a11y_tables.py FILE.html [...] [--captions hidden|visible] [-q]
python3 scripts/check_tables.py FILE.html [...] [--json]
python3 scripts/check_css_a11y.py FILE.html|THEME.css [...] [--theme THEME.css] [--json]
python3 scripts/inline_images.py FILE.html [...] [--base DIR ...] [-q]
python3 scripts/links_new_tab.py FILE.html [...] [-q]
```

## Review and packaging

| script | what it does |
|---|---|
| `make_review.py` | writes the review page: every slide beside a comment box, overflow and math checks, retyped equations and unverified outputs listed, **Copy feedback** |
| `package_deck.py` | makes the two chat downloads: `<deck>.zip` (a folder with everything, a README and VS Code settings) and `<deck>.html`; warns above 15 MB per HTML file or 50 MB per zip; removes a stale pilot page (`<deck>_pilot.html`) from OUTDIR. Besides the HTML files, the `.md`, its images, the theme and `slides_profile.yaml`, the zip carries the sources that back the slides: the scripts next to the `.md` (`make_figures.R`, `.py`, `.sh`, `.cpp`, ...) and the folders `code/`, `runs/`, `snippets/` and `figures-src/`, without build outputs, compiled programs or caches. It writes the chat's hand-over reply to `handover.txt` in the deck's folder (not OUTDIR, so it never becomes a third download) and prints it: the two downloads with their sizes (`sandbox:` links when OUTDIR is ChatGPT's `/mnt/data`), tier and reason, slide count, theme, slide size, overflow and wraps from the build's record, the unverified-output line, retyped equations with pages, apparent source errors kept as written, and the review steps; the agent pastes it as its reply and adds what no script knows. The same facts open the README's `## Notes from the build`; optional notes (`--notes`) follow them, their headings demoted to nest there and any file list dropped |
| `fill_outputs.py` | runs the snippets of slides marked unverified (R, Python, C++, shell) and pastes their real output over the placeholders; keeps `<deck>.md.bak`. The only script copied into the zip. |

```bash
python3 scripts/make_review.py DECK.md --theme themes/umich.css [-o DECK_review.html] \
        [--slides 3-7 | --pilot] [--stamp "marp-um-build ..."]   # --pilot: DECK_pilot.html
python3 scripts/package_deck.py DECK.md --out OUTDIR [--notes HANDOVER.md] \
        [--html-dir DIR] [--theme NAME_OR_CSS]
python3 fill_outputs.py DECK.md [--timeout SECONDS]     # in the unzipped deck folder
```

## Conversion

| script | what it does |
|---|---|
| `extract_pdf.py` | turns a PDF deck into `outline.md` (text per page, likely equations marked), `frames.json` (overlay pages grouped into frames) and page images |
| `extract_pptx.py` | turns a `.pptx` into `outline.md` (titles, bullets with levels, tables, speaker notes, pictures with alt text), `slides.json` and `media/` |
| `crop_figure.py` | crops a figure from a PDF page (at `--dpi 300`, so vector figures stay sharp) or, failing that, from a page image; scaled to at most twice the slide width; PNG, or JPEG for photographs. With `--native`, takes a raster figure (photo, screenshot, pasted table) from the PDF at its stored resolution (Poppler's `pdfimages`; the image under `--box`), and falls back to the normal crop, saying so, for a vector figure |

```bash
python3 scripts/extract_pdf.py deck.pdf -o WORKDIR [--no-pages-png] [--dpi 144]
python3 scripts/extract_pptx.py deck.pptx -o WORKDIR
python3 scripts/crop_figure.py --pdf deck.pdf --page N --dpi 300 --box x,y,w,h -o out.png
python3 scripts/crop_figure.py --pdf deck.pdf --page N --native --box x,y,w,h -o out.png
python3 scripts/crop_figure.py page.png --box x,y,w,h -o out.png   # [--px] [--max-width 1600] [--jpeg]
```

They use Poppler (`pdftotext`, `pdftoppm`, `pdfimages`), pypdf, pypdfium2
and Pillow when present, and fall back to the standard library where they
can. Rules: [Conversion](conversion.md).

## Themes

| script | what it does |
|---|---|
| `make_theme.py` | writes a theme (one flat CSS file) from a built-in palette, two colors, or a palette file; darkens (or, on a dark theme, lightens) a color too light for text, and refuses to write if any text/background pair is still below 4.5:1 |

```bash
python3 scripts/make_theme.py --palette umich [--out DIR]
python3 scripts/make_theme.py --name osu --primary '#BB0000' --accent '#666666' \
        [--dark] [--title "Ohio State"] [--out DIR]
python3 scripts/make_theme.py --palette-file my_palette.json [--out DIR]
python3 scripts/make_theme.py --all          # rebuild themes/*.css
```

Add `--report` to print every checked pair. Inputs: `theme_template.css`
and `palettes.json`, beside the script. See [Themes](themes.md).

## Engine files

Not run by hand; `engine.py`, `make_notes.py` and `make_review.py` use
them.

| file | what it is |
|---|---|
| `render_node.js` | tier 2: renders a deck with plain `node` and the bundled engine, in marp-cli 4.5.1's page template (`node render_node.js DECK.md THEME.css OUT.html`) |
| `highlight_node.js` | colors the notes' code blocks with the bundled highlight.js when Node is present |
| `viewer/viewer.js`, `viewer/viewer.css` | the tier-3 slide viewer, and the accessibility fixes it applies in the browser |
| `viewer/review.js`, `viewer/review.css` | the review page |
| `viewer/measure.js` | the measuring code (overflow, wrapped bullets and titles, math errors), shared by the review page and `measure_slides.py`'s light copy of a slides page |
| `_vendor/marp-core.bundle.js` | marp-core 4.4.0 and its dependencies in one file, for tiers 2 and 3 and the review page |
| `_vendor/bespoke.js`, `_vendor/bespoke.css` | marp-cli 4.5.1's slide viewer, for tier 2 |
| `_vendor/highlight.min.js` | highlight.js, for the notes |
| `_vendor/mathjax-tex-svg.js` | MathJax 3.2.2, embedded in the notes with `--offline` |
| `_vendor/markdown/`, `_vendor/yaml/` | Python-Markdown and PyYAML |
| `_vendor/fonts/` | Atkinson Hyperlegible and JetBrains Mono, with their licenses |
| `_vendor/THIRD_PARTY_LICENSES.txt` | the license of every bundled JavaScript package |

The JavaScript files are built from pinned npm packages by the
repository's `tools/build_marp_bundles.py`
([Development](../development.md#marp-um-notes)).
