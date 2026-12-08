# Examples

Four worked examples: one new deck from a topic prompt and three public
lecture PDFs converted. Each ran in Claude Code with the skill installed,
and an independent reviewer then checked the result (re-ran the code,
compared every slide with its source page). Each folder in
[`samples/marp-um/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um)
holds:

- `input/`: `prompt.txt`, the request as typed (the same text as
  [Test prompts](test-prompts.md)), and the lecture PDF;
- `output/claude-code/`: what the skill handed back: the slides
  `<deck>.html`, the deck zip `<deck>.zip` (all four HTML files, the
  `.md`, images and theme), `handover.md` (the agent's closing summary),
  and `contact-sheet.png` (every slide on one page, from the review).

To look at a deck, download its `.html` and open it in your browser
(GitHub shows the file's source, not the slides). Unzip the `.zip` for the
notes and the review page.

**Chat apps:** the instructor's runs of the [test prompts](test-prompts.md)
are saved in `output/<platform>/` beside `claude-code/`, each with a
`chat.md` of the agent's replies. So far:

| test | Claude.ai (Opus 5.5) | ChatGPT (GPT-6.1) |
|---|---|---|
| [1. smoke test](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/smoke-test/output) | pass: tier 2 (Node 22); slides identical to a local build; rerun 2026-11-04: overflow measured in the sandbox's Chrome | pass: tier 2 (Node 24); slides identical to Claude.ai's; notes built `--offline` |
| [2. a new deck](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/bootstrap/output) | pass: outline (with its questions), pilot, then 23 slides; every R output from a real run | 20 slides in one reply, with no outline or pilot; no R in the sandbox, so placeholders and `snippets/` |
| [3. faithful conversion](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/hardy-weinberg/output) | pass: outline (with three questions), pilot, then 36 slides for 36 pages; overflow measured; six source slips kept and flagged; zip 8.5 MB | pass with the prompt's extra "Show me the outline first and wait for my OK.": outline, pilot, then 37 slides; one false slip (a conditioning bar lost in text extraction) |
| [faithful conversion, 102 pages](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/stat602-factorization/output) | outline, pilot and a Copy feedback round trip, then 30 slides; seven source slips kept and flagged | 33 slides in one reply, with no stops |
| [a school's colors](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/osu-theme/output) | pass: an `osu` theme from Ohio State's published colors, made with `make_theme.py`; every text pair at least 5.11:1 | pass: the same colors, with code highlighted in scarlet and gray; no browser, so overflow was estimated |

What these runs showed:

- **ChatGPT runs a skill as one task** unless told to wait: it skipped the
  outline and pilot stops, even with the stops first in `SKILL.md`. With
  "Show me the outline first and wait for my OK." in the request, it
  stopped at both.
- **Measuring works in Claude.ai's sandbox** since 2026-11-04. Before,
  Chrome never finished with `--dump-dom` and a virtual-time budget, and the
  agent measured another way or reported an estimate. `measure_slides.py`
  now drives Chrome over its DevTools pipe in real time (about a second per
  deck on a laptop). ChatGPT's sandbox has no browser: there, the build
  estimates and the review page measures.
- **Slip flags need the page image**: ChatGPT flagged a conditioning bar
  that text extraction had dropped as a source slip, and left it off the
  slide. The conversion guide now says to confirm each slip on the page
  image.

| example | slides | what it shows |
|---|---|---|
| [The bootstrap](#the-bootstrap) | 16 | a new deck from one sentence, R run for every number |
| [The factorization theorem](#the-factorization-theorem) | 34 | a math-heavy Beamer PDF converted faithfully |
| [C++ and Fisher's exact test](#c-and-fishers-exact-test) | 50 | a code-heavy PDF reworked, the code updated to C++17 |
| [Hardy-Weinberg equilibrium](#hardy-weinberg-equilibrium) | 36 | a PowerPoint PDF with plots and tables, converted faithfully |

All four built in engine tier 2 (the bundled engine with Node), in the
`umich` theme, with every check passing, no overflow measured in headless
Chrome, and no unverified output. Since they ran in Claude Code, there were
no intake, outline or pilot stops; the agent chose the defaults and listed
them in its hand-over.

The two faithful conversions add nothing to the slides and keep apparent
errors in the source exactly as written: each one is flagged in that
slide's instructor note and listed in the hand-over (slide, source page,
what looks wrong, suggested correction), for the instructor to decide. The
reworked conversion corrects such errors on the slides and lists each
correction.

## The bootstrap

**Prompt:**

> Use marp-um to make a 20-minute lecture on the bootstrap for first-year
> PhD biostatistics students, with R code.

**Input:** the prompt only
([`input/prompt.txt`](https://github.com/hyunminkang/skills/blob/main/samples/marp-um/bootstrap/input/prompt.txt)).

**What came out:** 16 slides, tier 2, in
[`bootstrap/output/claude-code/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/bootstrap/output/claude-code):
`bootstrap-intro.html`, `bootstrap-intro.zip` (with `make_figures.R` and
`runs/session.R` plus its output), `handover.md`. The deck covers the
plug-in idea, the bootstrap standard error, the percentile interval, the
choice of B, the `boot` package and one failure case (the sample maximum),
on one simulated sample of 25 values and its median.

![The 16 slides of the bootstrap deck: a navy title slide, then slides with R console blocks and their output, a definition box with the bootstrap standard error formula, a pair of histograms comparing medians of new samples with bootstrap medians, a bar chart of bootstrap maxima, and a summary.](images/example-bootstrap.png)

**Independent review:**

- Every R block re-run from `runs/session.R`: the output matched the
  slides byte for byte.
- Every number in the text traced to that run.
- One wording overstatement about the median's standard error, for the
  instructor to soften.
- The hand-over flags the result to know before presenting: the bootstrap
  standard error of the median is 0.69 here against a true 0.55, which the
  slides explain rather than hide.

## The factorization theorem

**Prompt:**

> Convert the attached lecture into marp-um slides. Keep the content
> faithful.

**Input:** BIOSTAT 602, lecture 2 (Beamer, 102 pages):
[`Bios602-wi13-lec02-presentation.pdf`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/stat602-factorization).

**What came out:** 34 slides at 4:3 like the source, tier 2, in
[`stat602-factorization/output/claude-code/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/stat602-factorization/output/claude-code):
`factorization-theorem.html`, `factorization-theorem.zip`, `handover.md`.
Beamer blocks became boxes; the three plots were cropped from the PDF.

![The 34 slides of the factorization theorem deck at 4:3: a navy title slide, then slides of theorem, definition and proof boxes with retyped equations, three plots of h(x), g(x) and f(x) cropped from the PDF, and a summary.](images/example-stat602-factorization.png)

**Independent review:**

- 102 pages → 27 frames → 34 slides: 20 runs of reveal pages merged into
  their final state, and seven frames continued on "(cont.)" slides that
  repeat the source title.
- No slides added: the source's navigation-bar sections (Recap,
  Factorization Theorem, Summary) are named in instructor notes instead of
  divider slides.
- The three-page figure build (pages 50-52) kept as three image slides,
  cropped with the same box; what each mark means is in the instructor
  notes, not in an added caption.
- Every retyped equation checked against its page, symbol by symbol.
- 11 apparent source errors on 10 slides (wording slips, two sums with a
  misplaced or missing index, Pr terms that are not the stated g,
  a parameter named θ where it is σ²) kept as written and
  flagged.
- The source wording that makes six bullets wrap is kept, and listed.

## C++ and Fisher's exact test

**Prompt:**

> Convert the attached lecture into marp-um slides, update the C++ to
> modern C++17, and run every snippet.

**Input:** BIOSTAT 615, lecture 3 (Beamer, 43 pages):
[`Bios615-fa12-lec03-presentation.pdf`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/cpp-fisher).

**What came out:** 50 slides at 16:9, tier 2, in
[`cpp-fisher/output/claude-code/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/cpp-fisher/output/claude-code):
`cpp-fisher.html`, `cpp-fisher.zip` (with `code/`: the 23 programs,
`run_all.sh` and `outputs.txt`), `handover.md`. Because the request asked
for updated code, this is a reworked conversion.

![The 50 slides of the C++ and Fisher's exact test deck: navy section slides, then slides of C++ source with shell blocks showing each program's run, tables of 2 by 2 counts, the hypergeometric formula and its log-scale form, and a summary of classes.](images/example-cpp-fisher.png)

**Independent review:**

- 43 pages → 37 frames → 50 slides; six slides split into "(cont.)"
  slides so each fits.
- The C++ modernized to C++17 (`std::vector`, `std::make_unique`,
  `std::stoi`, argument checks), and every program compiled with
  `-Wall -Wextra -pedantic` (no warnings) and run; a fresh run of
  `code/run_all.sh` matches `code/outputs.txt` except the timings.
- 15 source errors corrected on the slides and listed in the hand-over,
  each with its page: a printed 10! that was 9!, a p-value digit, an
  overstated count of `log` calls, old timings now shown as measured,
  missing headers and semicolons, and wording slips.
- Seven section dividers added, as a reworked deck may.
- The slides with retyped equations listed with their source pages; the
  formulas check out, so none was changed.

## Hardy-Weinberg equilibrium

**Prompt:**

> Convert the attached lecture into marp-um slides. Keep the content
> faithful.

**Input:** BIOSTAT 666, lecture 2 (PowerPoint, 36 pages):
[`666.2017.02_-_Hardy_Weinberg_Equilibrium.pdf`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/hardy-weinberg).

**What came out:** 36 slides, tier 2, in
[`hardy-weinberg/output/claude-code/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um/hardy-weinberg/output/claude-code):
`hardy-weinberg.html`, `hardy-weinberg.zip` (with the nine cropped
figures), `handover.md`.

![The 36 slides of the Hardy-Weinberg deck: genome-wide association plots, bullet slides on allele and genotype frequencies, mating-type tables, derivations of the exact test, a probability bar chart, a type I error plot, two tables cropped as images, genotype cluster plots and a reading list.](images/example-hardy-weinberg.png)

**Independent review:**

- 36 slides for 36 pages: the PDF has no frame signal, so nothing was
  merged.
- Plots cropped from the pages, and the two dense tables from Wigginton
  et al. (2005) kept as cropped images with alt text.
- Six apparent source errors on five slides kept as written and flagged:
  a capital P in two table cells (slide 12), "expected frequency" for an
  expected count (17), the sample label "JAT" (21), n_a for n_A (24),
  and the title's conditioning and a 2N for (2N)! (27). The run checked
  the suggested reading of slide 27's recursion in R.
- Captions under the figures moved to the instructor notes, so the slides
  carry only the source's text.
- The hand-over lists the source bullets that still wrap (slides 1, 15,
  16, 35 and 36), kept as written for a faithful conversion.
