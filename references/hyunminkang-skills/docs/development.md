# Development

## Repository layout

```
skills/<name>/             one folder per skill: SKILL.md + scripts/ references/ examples/
zip/claude/<name>.zip      generated: skill folder inside the zip (Claude.ai, ChatGPT)
zip/gemini/<name>.zip      generated: SKILL.md at the zip root (Gemini); not for GEMINI_SKIP skills
samples/<name>/            ready-made outputs (e.g. Canvas QTI packages) for people to try
samples/<name>/<example>/  end-to-end runs: input material, prompt, and each platform's downloads
docs/                      this site; reference pages include the skills' own files
tests/                     standard-library unittest suites
tools/build_zips.py        checks, tests and zips every skill
tools/build_marp_bundles.py  rebuilds marp-um's bundled engine (dev time, Node)
tools/marp_bundles/        its pinned npm inputs; not shipped
mkdocs.yml                 site configuration
LICENSE, NOTICE            Apache 2.0 and third-party attributions
```

## After changing a skill

```bash
python3 -m unittest discover -s tests     # the tests alone
python3 tools/build_zips.py               # checks + tests, then rewrites zip/
```

`build_zips.py` refuses to write zips when a check or test fails. It checks
that:

- `SKILL.md` has frontmatter with a `name` equal to the folder name
  (lowercase letters, digits and hyphens, at most 64 characters);
- the `description` has 1–200 characters (Claude.ai's upload limit; the
  open Agent Skills spec allows 1,024, but every host must accept the zip);
- no skill folder contains a `.zip` (Claude.ai rejects a skill zip that
  contains another zip, so built packages go to `samples/`);
- every file is a type Gemini accepts, or text that can be renamed with a
  `.txt` suffix in the Gemini zip (Gemini rejects other types, and the
  build stops on an unsupported binary); skills in `GEMINI_SKIP` get no
  Gemini zip and skip this check;
- the tests in `tests/` pass.

It also warns (without stopping) when a skill has more than 100 files or
more than 10 MB: Perplexity and Microsoft 365 Copilot Cowork reject larger
skill uploads.

The zips are deterministic (sorted entries, fixed timestamps), so they
change in git only when the skill does. Commit them with the change.

## Adding a skill

1. Create `skills/<name>/SKILL.md` with `name`, `description` (what it does
   and when to use it, in the user's words, at most 200 characters) and
   `license: Apache-2.0`.
   - Keep `SKILL.md` short; put details in `references/`.
   - Put scripts in `scripts/`, standard library only where possible:
     chat sandboxes cannot install packages.
   - Put worked examples in `examples/`.
2. Add `tests/test_<name>.py`.
3. Add a row to the skills table in `README.md` and `docs/index.md`, a
   section `docs/<name>/` and its nav entries in `mkdocs.yml`, and the
   skill's zips to the tables in `docs/install.md`.
4. Run `python3 tools/build_zips.py`.

## Documentation

```bash
pip install -r requirements-docs.txt
mkdocs serve          # preview at http://127.0.0.1:8000
mkdocs build --strict # what a deploy would run
```

Reference pages include the skill files with
`--8<-- "skills/<name>/references/<file>.md"` (pymdownx.snippets). Edit the
skill file, not the page, so the documentation and the agent's instructions
stay identical. To leave out an included file's own title, give a start
line: `--8<-- "skills/marp-um/references/conversion.md:2:"`.
`check_paths: true` makes a missing file an error, so `mkdocs build
--strict` catches a renamed reference.

## canvas-quizbank notes

- `scripts/mdrender.py` replaces Pandoc. Before it shipped, it was compared
  with Pandoc on 3,408 text fields from about 570 real items: the visible
  text, math and structure matched everywhere except choices that start
  with "(ii)" or "(a)". Pandoc turns those into one-item numbered lists;
  this renderer keeps the text as written.
- `references/canvas.md` has a "Verified in Canvas" table. Update it when an
  import confirms or breaks a feature.

## marp-um notes

- **The bundled engine.** `scripts/_vendor/` holds JavaScript built from
  pinned npm packages by `tools/build_marp_bundles.py`, a dev-time tool
  that needs Node and npm (users never need either):

    ```bash
    python3 tools/build_marp_bundles.py      # npm ci when needed, then esbuild
    ```

    - Pins, in `tools/marp_bundles/package.json` and its lock file:
      marp-core 4.4.0, marp-cli 4.5.1 (for its page template and viewer),
      esbuild 0.25.12. KaTeX is replaced by a stub; the skill uses MathJax
      only. Avoid marp-core 5, in which Shiki replaces highlight.js.
    - It rewrites `marp-core.bundle.js`, `bespoke.js`, `bespoke.css`,
      `highlight.min.js`, `mathjax-tex-svg.js` and
      `THIRD_PARTY_LICENSES.txt` (one file listing every bundled package's
      license, to stay under the 100-file cap). The same pins give the same
      files; it prints each file's size and sha256.
    - Tier 2 must stay byte-identical to marp-cli 4.5.1's output (checked
      when the bundle was built). After rebuilding the bundle, build the
      smoke-test deck with `--engine 1` (marp-cli 4.5.1 installed) and
      `--engine 2` into two folders and compare the slides HTML; no test
      does this automatically.
- **Themes.** Never edit `themes/*.css` by hand. Change
  `scripts/theme_template.css` or `scripts/palettes.json`, then run
  `python3 skills/marp-um/scripts/make_theme.py --all`, which rewrites the
  three themes and checks every text/background pair for 4.5:1.
- **Tests.** `tests/test_marp_um.py` (build, notes, accessibility, review
  page, packaging, themes) and `tests/test_marp_um_convert.py` (PDF and
  PowerPoint extraction, frame grouping, cropping; also that the PDF
  helpers copied from canvas-quizbank still match). Tests that need Node,
  Poppler or Chrome skip when the tool is missing, so run them once on a
  machine that has all three before a release.
- **Size budget.** marp-um is the large skill: 86 files and about 7.4 MB
  unpacked, of which the engine is 3.4 MB and MathJax 2.3 MB. Keep it under
  100 files and 10 MB; `build_zips.py` prints a `WARNING` line when either
  is exceeded. Third-party licenses go into one file for that reason.
- **No Gemini zip.** marp-um is in `GEMINI_SKIP` in
  `tools/build_zips.py`, so `zip/gemini/marp-um.zip` is not written (the
  reasons are in that file and on [Install](marp-um/install.md#gemini-is-not-supported)).
  The scripts still find a bundled file under `<name>.js.txt` in case a
  host renames it, and `build_deck.py` and `package_deck.py` work in a copy
  of the skill without `measure_slides.py` or `fill_outputs.py`; a test
  builds and packages a deck in such a copy.
- **Samples.** End-to-end runs go in `samples/marp-um/<example>/`
  (`input/` with the PDF and `prompt.txt`, `output/<platform>/`, e.g.
  `output/claude-code/`); see
  [Test prompts](marp-um/test-prompts.md#sending-the-results-back). Never
  put built decks inside the skill. Before committing a run, replace any
  absolute local paths in its `handover.md` and in the README inside its
  zip with paths relative to the deck folder (`<deck folder>/x.html` or
  the file name); `grep -cE '/(private/tmp|Users)/'` on every file in
  `samples/marp-um/` must end at 0 (a zip's README is compressed, so check
  its members). Add the review's contact sheet as
  `output/<platform>/contact-sheet.png`, at most 1600 px on its long side
  (`sips -Z 1600` only when it is larger: `sips` enlarges smaller images
  and often writes a bigger PNG).
- **Design record.** `docs/marp-um-design.md` holds the decisions behind
  the skill. It is for maintainers only: `exclude_docs` in `mkdocs.yml`
  keeps it out of the built site.
- **Screenshots.** The images in `docs/marp-um/images/` come from the
  smoke-test deck (`examples/smoke-test/smoke.md`) built in each theme
  with `build_deck.py` (tier 2) and captured with headless Chrome at
  1280×720 per slide; the theme sheets put the 12 slides in a 3×4 grid at
  640×360 each. Re-render them after a change to the themes, the notes or
  the review page.
