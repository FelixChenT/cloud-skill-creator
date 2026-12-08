# Authoring guide

Universal rules for lecture slides. They come from an instructor's reviews
of real decks: each one fixes something that was rejected. Course specifics
(languages, notation, terms to avoid) live in the profile
(`profile.md`); the request overrides both. Before/after examples of every
rule are in `../examples/rejected-patterns.md`.

## 1. One message per slide

- **One key message per slide.** If the title needs "and", it is two slides.
- **Many simple slides beat a few dense ones.** Splitting is never wrong; a
  slide that needs a smaller font is. The pace is about one simple slide
  per minute: a 50-minute lecture is about 50 slides (`profile.md`).
- **One-line bullets.** A bullet that wraps is a paragraph; shorten it or
  split it into two bullets. About six bullets under a title is a full
  slide.
- **Extras go to the instructor notes.** Side remarks, history, caveats,
  "for the curious": put them in `<!-- note: ... -->` or
  `<!-- background: ... -->`, not on the slide.
- The title states the point when it can ("Resampling estimates the
  spread"), not just the topic ("Bootstrap").
- **Faithful conversions keep the source's wording.** There the source wins
  over the one-line-bullet and density rules of this section: a long
  bullet or a full slide stays as written (split only into "(cont.)"
  slides when it does not fit). Do not rewrite such slides; list them in
  the hand-over ("slides 4, 9: long bullets kept as in the source") so the
  instructor can decide. A faithful conversion also adds nothing to the
  slides (no section dividers, explanatory bullets or captions; additions
  go to instructor notes) and keeps apparent source errors (a typo, a wrong
  subscript, a wrong total) exactly as written, each flagged in that
  slide's `note:` and in the hand-over (`conversion.md`). A reworked deck
  follows this section in full and may correct source errors, listing
  each correction in the hand-over.

## 2. Explain with what the audience already has

- **Examples, not jargon.** Show the concrete case first, then name it. A
  term the audience has not met needs an example on the same slide.
- **Only ideas already taught.** Explain with concepts from earlier slides
  or earlier lectures. No forward references ("we will see later that..."),
  and no explanation that leans on a topic still to come.
- **A "why" slide states the mechanism**: a cause the audience can check on
  the slide, not a re-plot of the symptom. "Each step moves along the
  steepest direction, which points across the valley" explains; a second
  picture of the zig-zag does not.
- **Verify a textbook claim before drawing it.** Measure it on the exact
  run the slide shows, and prefer the framing that predicts the numbers.

## 3. Notation

- **Symbolic parameters in definitions and formulas.** Write
  $\bar X_n = \frac{1}{n}\sum_{i=1}^n X_i$, not a version with 40 in place
  of $n$. State "$n = 40$" only beside a computed number.
- One symbol, one meaning, for the whole deck (and the course: the
  profile's `notation`). Define every symbol on the slide where it first
  appears.
- Standard terms over local nicknames; spell out an abbreviation once.
- Math is written with $ and $$ only, in slides and in notes: `$...$`
  inline, `$$...$$` for display, never `\(...\)` or `\[...\]`
  (`syntax.md`).

## 4. Figures

- **Drawn by code, on the running example**, so the picture, the table and
  the code output agree. Keep the plotting script next to the deck
  (`images/` for the output); never hand-edit a figure.
- **Every mark is defined in words on the slide itself**: each color, line
  style and dot ("the navy line marks the sample mean"). A legend inside
  the image does not replace this. In a faithful conversion, where nothing is
  added to the slides, that definition goes in an instructor note.
- **Beside text:** `![bg right:40% fit](images/x.png)`. `fit` keeps the whole
  plot (Marp's default `cover` crops it). In the flow: `![w:760](...)`.
- **Alt text on every image**: what it shows and the one thing to see in it
  (`![bg right:40% fit A histogram of 2,000 bootstrap means, centred on the
  sample mean](...)`). Marp's keywords are not alt text.
- **Converted multi-page figure builds** (an animation spread over several
  PDF pages) become one image slide per page, every page rendered at the
  same size; no key-frame shortcuts.
- Plots: readable at the back of the room (axis text at least about 14 pt
  at slide size), colorblind-safe colors, no 3-D effects.

## 5. Code and output

- **Verify every claim and number by running the code.** Never invent
  output; never translate R to Python (or the reverse) to obtain output for
  the other language. Code that cannot run here gets a placeholder and an
  `<!-- unverified: reason -->` marker (`syntax.md`), and nothing else: no
  process remarks in the notes or callouts ("this code has not been run
  here", the names of runs or snippets). `fill_outputs.py` removes the
  marker with the placeholder; any other remark would stay behind, stale.
- **Console style.** Show calls with their prompts, `>` (R) or `>>>`
  (Python), and the output under each call, as a console prints it. When
  setup code and its output are both needed, use one input block and one
  output block. Never `#>` comments in place of output.
- **One session script for slides that build on each other.** When later
  slides use objects that earlier slides made (one running example), keep
  every shown call in one script in slide order, `runs/session.R` (or
  `runs/session.py`) next to the deck, and its full output in
  `runs/session.out` (`R -q --no-save < runs/session.R > runs/session.out
  2>&1`; for Python, a script that prints each statement after `>>> ` and
  then its output). Paste the slides' output from that file.
  - Give every random block its own `set.seed()` / `np.random.default_rng()`
    seed on the slide, so each slide reproduces alone, not only after the
    slides before it.
  - Before the build, check that every `> ` / `>>> ` input line on the
    slides occurs in the session script (a `grep -F` per line, or a short
    script); a line that is not there was never run.
  - The packaged zip carries `runs/` so the instructor can re-run it.
- **Compiled languages (C, C++).** Each program shown is a complete file in
  `code/` next to the deck (`code/fisher.cpp`), with `code/run_all.sh`
  that compiles every program (`g++ -std=c++17 -O2 -o fisher fisher.cpp`)
  and runs it with the arguments the slides show. On the slide, the source
  block (```` ```cpp ````) comes first, then a `bash` block with the call and
  its output, as a terminal prints it:

  ````
  ```bash
  $ ./fisher 2 7 8 2
  [the output of the run, pasted as printed]
  ```
  ````

  Keep the compiled programs out of `code/` or let `run_all.sh` build them
  into `code/bin/`; the zip skips binaries either way.
- **Lines at most about 100 characters.** Marp shrinks the whole block to
  fit the longest line, so one long line makes every line small. Break the
  call, or shorten names.
- Short blocks: about 12 lines of code on a slide. Longer code goes in the
  notes or is split across slides.
- Fence labels always: `r`, `py`, `cpp`, `c`, `java`, `bash`, `make`,
  `sql`, `text`.
- Libraries the audience knows over hand-written helpers; no helper that
  the slides never introduced.
- **Slides that preview a homework** show the problem, the math and hand
  traces on small inputs, and library output. Never the code of the graded
  functions.
- Several languages (profile `languages` with `side_by_side: true`): the
  same example in each, with the same numbers where the languages agree;
  where their random generators differ, say so instead of forcing a match.

## 6. Wording and context

- **Never name prior course offerings, terms or internal file names** on
  slides, in notes or in code comments ("as in last fall's version",
  "see topic02_plan.md"). Describe choices on their own merits. The
  profile's `avoid_terms` lists the words to check for.
- No application framing the course does not teach (a homework about
  matrices needs no story about genomes) unless the instructor asks.
- Plain sentences; no marketing tone; no emoji.

## 7. House style (see `../examples/smoke-test/smoke.md`)

- **Front matter:** `marp: true`, `theme:`, `paginate: true`,
  `math: mathjax`, `title:`, `footer:` (course name).
- **Title slide:** `<!-- _class: lead -->` and `<!-- _paginate: false -->`,
  then by default `# <lecture title>` as the big line and
  `## <course line>` (`## BIOSTAT 602: Statistical Inference`) as the small
  line, and at most one line of subtitle. A profile with
  `title_order: course-first` swaps the two: the course line is the big
  line (`# DEPT 000: Course title`) and the lecture
  title the small one (`## Topic N : <lecture title>`). A converted deck
  keeps the source's title hierarchy instead (`conversion.md` §3).
- **Section dividers:** a `lead` slide with `## Section name` and one line.
- **Every other slide:** `## Title`, then the content.
- **Boxes:** a block quote whose first words are bold and end in a period:
  `> **Theorem (Central Limit Theorem).** If ...`,
  `> **Definition.** ...`, `> **Key idea.** ...`, `> **Example.** ...`.
  The box stays in place, with an accent bar; the bold lead phrase is its
  title. One box per slide is the norm; two at most.
- **Conversation slides** (`<!-- _class: chat -->`): each block quote is
  one turn, `> **You:** ...`, `> **Assistant:** ...`.
- **Screenshot placeholders** (`<!-- _class: slot -->`): a block quote
  `> **Screenshot to capture:** what, cropped how` marks a screenshot the
  author will add later. List them in the hand-over.
- **Math:** `$...$` inline, `$$...$$` display on their own lines;
  `\begin{aligned}` for derivations, one step per row; `\top` for
  transpose; `\operatorname{Var}`; `\mid` for conditioning. Do not put
  math in headings unless needed (the slide title is also the caption of
  its tables).
- **Tables:** short header words, math allowed in cells, at most about six
  rows; a table carries numbers the code produced.
- **Emphasis:** bold for the few words that carry the message; italics
  rarely.
- **Callouts** after the slide content, one per idea: `ask:` a question
  for the class, `answer:` its expected answer, `pitfall:` a common
  mistake, `timing:` minutes, `note:` anything else for the instructor,
  `background:` deeper context. Callouts are about the content, never
  about how the deck was made (runs, snippets, what could not run here).

## 8. Self-check before the build

- Every slide: one message, a title, no wrapped bullets, no unexplained
  term, nothing from later in the course. In a faithful conversion a long
  bullet kept in the source's wording may wrap (§1): list it in the
  hand-over instead of rewriting it.
- Every number on a slide traces to a run you did (or the slide is marked
  unverified). In a faithful conversion a source number the run
  contradicts stays as written and is flagged (`conversion.md`).
- Every `> ` / `>>> ` input line on the slides occurs in `runs/session.*`
  (when the slides share one session); every C/C++ program builds and runs
  with `code/run_all.sh`.
- Every figure: drawn by code, alt text, every mark defined on the slide.
- No `avoid_terms` word anywhere: `grep -i` the `.md` for each.
- `python3 SKILL_DIR/scripts/check_deck.py <deck>.md` is clean apart from
  warnings you can explain; after the build, no measured overflow or
  wrapped bullet is left that you cannot explain (a faithful conversion's
  source wording is such an explanation).
