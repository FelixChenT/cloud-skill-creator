# Converting existing slides (job C)

**PDF is the main input**, whatever made it: PowerPoint, Beamer, Keynote,
Google Slides. A `.pptx` is a cheap secondary input. Beamer `.tex` source is
not an input: ask for the PDF. Older `.ppt` files must be saved as `.pptx`
or PDF first.

**Faithful or reworked** is the instructor's call in the request. Faithful
keeps the content and order and only re-lays it out; reworked may split,
merge and rewrite slides under the authoring guide. A request to update,
modernize or fix the code or the content ("update the C++ to C++17") is a
reworked conversion; no question is needed. If the request says neither,
ask once (in a chat, as part of the intake; in a coding agent, as the only
question).

**Apparent errors in the source** (a math typo, a wrong subscript, wrong
conditioning, a missing factorial, a wrong total):

- **Faithful:** keep each one **exactly as written** on the slide; nothing
  on the slide changes unless the instructor asks. Flag it twice:
  - in that slide's instructor note, in this shape:
    `<!-- note: Source page N reads ...; this looks like a slip for ...; kept as in the source. -->`
  - in the hand-over, as a list: slide, source page, what looks wrong,
    suggested correction.

  Confirm each one on the page image first. Extracted text drops symbols
  from equation objects (a conditioning bar, a prime, a hat, a factorial
  sign), so a gap in `outline.md` is not a slip: retype what the page
  image shows, and flag only what the page itself prints.

  This holds for numbers and printed output too: when a run disagrees
  with the source, the source's version stays and is flagged. (A request
  for updated code makes the conversion reworked: see above.)
- **Reworked:** correct it, and list each correction in the hand-over
  (slide, source page, what the source read, what the slide now reads).

## 1. Extract

```
python3 SKILL_DIR/scripts/extract_pdf.py <deck>.pdf -o <work>/extracted
python3 SKILL_DIR/scripts/extract_pptx.py <deck>.pptx -o <work>/extracted
```

`extract_pdf.py` writes:

- `outline.md`: one section per page with its frame number and group, the
  text (headers and footers repeated on most pages are listed once at the
  top), likely equation lines marked `[math?]`, and
  `[N picture(s) not in the text: view the page]`;
- `frames.json`: the frame groups, each with its pages, its kind and the
  suggested slides;
- `pages/page-NNN.png`: page renders (on by default; `--no-pages-png`
  skips them; `--dpi` sets the resolution).

It uses whatever is installed: `pdftotext`/`pdftoppm`/`pdfimages`
(Poppler), pypdf, pypdfium2. Without a text extractor it still lists every
page; read the PDF itself then. Without a renderer there are no page
images: read the uploaded PDF directly, and figures become placeholders.

`extract_pptx.py` writes `outline.md` (title, body in reading order with
bullet levels, tables as Markdown, speaker notes, pictures with alt text),
`slides.json` and `media/slideNNN-K.ext`. Charts, SmartArt and equations
are only noted: ask for a PDF export to see them.

Read `outline.md` in full before writing anything, and view every page
marked as holding pictures.

## 2. Frame grouping

Beamer and PowerPoint builds spread one slide over several PDF pages.
`extract_pdf.py` groups them, using the first signal that works:

1. the PDF's page labels, when plausible (some TeX drivers write frame
   indices instead; such label trees are rejected);
2. a `k / N` frame counter in the footer;
3. text continuation: the next page starts with this page's text, or keeps
   its title and contains all its words;
4. none: one slide per page, and the hand-over says so.

Each group is a **text reveal** (later pages only add text), a **figure
build** (pictures change, or text is replaced) or a single page.

- **Text reveals merge into one slide**, in their final state (the last
  page).
- **Figure builds become one slide per page**, each an image slide of the
  same size. No key-frame shortcuts. This holds also when the build is not
  one frame group but separate single-page frames that show the same
  figure with changing marks (a point added, a region shaded): one slide
  per page, cropped with the same box.
- The hand-over states the counts: "102 pages → 27 frames → 34 slides; merged reveals
  on pages 4-7, 12-15, ...".

## 3. Write the slides

- Keep the order. Content too long for one slide continues on a
  "(cont.)" slide; nothing is rewritten unless the instructor asked for a
  reworked deck, and apparent source errors stay as written (above).
- **Add nothing to a faithful conversion's slides**: no section-divider
  slides, no explanatory bullets and no captions that are not in the
  source. Additions
  go to instructor notes (`<!-- note: ... -->`). The only new slide text
  allowed is a "(cont.)" title. A caption that defines a figure's marks
  (authoring guide §4) goes in an instructor note too, not on the slide.
- **Instructor notes (faithful):** by default only two kinds: the slip
  flags (above) and the definitions of figure marks. Answers to the
  source's questions, explanations, and `ask:`/`answer:` prompts are added
  only when the instructor asks; offer them among the outline's questions
  ("Add answers and explanations as instructor notes? Default: no").
  Speaker notes from a `.pptx` are the source's own and are kept (below).
  The source's wording stays even where it breaks the one-line-bullet or
  density rules (authoring guide §1): list those slides in the hand-over.
- **Box labels (faithful):** a box's label is the source block's title
  exactly, with no added period: a block titled "Proof" is written
  `> **Proof**` and then the text; the period goes in only if the source
  has one (`> **Proof.** text`). A block split over "(cont.)" slides
  repeats its label only as `> **<label> (cont.)**` (e.g. `> **Proof
  (cont.)**`), never a reworded or numbered label.
- **Symbols as printed (faithful):** vectors and matrices keep the
  source's style where the theme allows: bold upright as `\mathbf{x}`,
  bold italic or bold Greek as `\boldsymbol{x}`, `\boldsymbol{\beta}`,
  plain as plain. No silent symbol changes: never make a bold symbol
  plain, or a plain one bold, to tidy the notation. Where the source
  itself is inconsistent (a vector bold on one page, plain on the next),
  that difference is a slip to keep as written and flag like any other
  apparent error (above).
- **Title slide:** follow the source's hierarchy. Its big title stays the
  big title (`#`), its smaller lines stay smaller; do not put the course
  line from the profile above it. (In a new deck the course line goes
  where the profile's `title_order` puts it.)
- **Slide size:** keep 16:9 for conversions, even from a 4:3 source,
  unless the source's figures need 4:3 (full-page figures that would be
  shrunk or letterboxed): then `size: 4:3` in the front matter. Say which
  size you used, and why, in the hand-over.
- **Equations are retyped as LaTeX** from the page image, never guessed
  from garbled extracted text, and as the page shows them: in a faithful
  conversion a symbol that looks wrong is retyped as written and flagged
  (above), not silently fixed. Mark each slide holding a retyped equation
  with `<!-- retyped: page N -->`; the review page and the hand-over list
  them with their source pages, for checking.
- Code shown in the PDF is retyped too, then run like any other code
  (authoring guide §5); a faithful conversion keeps the source's printed
  output where the run disagrees, and flags it (above). For a requested update (e.g. "modern C++17"),
  rewrite the code, run it and paste the new output.
- **Tables:** a short table (about eight rows or fewer, plain cells: words,
  numbers, simple math) is retyped as Markdown. A dense one (footnotes,
  superscript marks, merged cells, many rows) is cropped as an image with
  alt text that states what it holds and its key numbers, and a
  `<!-- note: table kept as an image of page N -->` callout. Never invent
  an empty header cell: every column gets the header the source shows
  (the build warns about an empty one, naming the slide).
- **Two columns:** a source page with two columns side by side (two
  lists, each count beside its frequency, text beside a formula block) is
  a layout, not a table: write the slide with `<!-- _class: cols -->`
  (`syntax.md`), the left column's blocks first; with an intro line across
  both columns above them, `<!-- _class: cols-span -->` (no scoped style).
  Never flatten it into one list, and never make it a table with empty
  header cells.
- **A decorative image repeated on several pages** (a logo-like banner, a
  section picture) appears once, on the first slide that has it; the
  instructor note there names the other pages.
- Speaker notes from a `.pptx` go into `<!-- note: ... -->` callouts.
- Course names and dates on the source pages follow the profile's
  `avoid_terms`.

## 4. Figures

Crop each figure from its page render, with alt text written by you:

```
python3 SKILL_DIR/scripts/crop_figure.py --pdf <deck>.pdf --page N --dpi 300 --box x,y,w,h -o <work>/images/fig-N.png
python3 SKILL_DIR/scripts/crop_figure.py --pdf <deck>.pdf --page N --native --box x,y,w,h -o <work>/images/fig-N.png
python3 SKILL_DIR/scripts/crop_figure.py <work>/extracted/pages/page-012.png --box x,y,w,h -o <work>/images/fig-12.png
```

- **Photos, screenshots and pasted tables: `--native`.** They are raster
  images inside the PDF; a 300 dpi crop of one is often several times
  wider than the stored image, with no added detail, and every extra
  pixel goes into each HTML file.
  `--native` keeps the PDF's own image under `--box`, at its stored
  resolution (shrunk to `--max-width`). The outline's
  `[N picture(s) not in the text]` marks the pages that hold such images.
  If the figure turns out to be vector, or Poppler's `pdfimages` is
  missing, it falls back to the normal crop and says so. Check the
  result like any crop.
- **Vector plots and diagrams** (axes, curves and labels drawn by R,
  matplotlib or the slide program): the normal crop with `--pdf --dpi 300`.

- `--box` is left, top, width, height as fractions of the page (or pixels
  with `--px`). Look at the page image, crop, then look at the crop.
- **Leave a margin** of about 0.05 of the page around the figure, more
  than looks needed: R and base-graphics plots put rotated axis labels and
  titles at the very edge, and a tight box cuts them. Check the crop's
  four edges for clipped text.
- **Page PNG or `--pdf`.** `pages/page-NNN.png` is rendered at 144 dpi: a
  Beamer page (5.04 x 3.78 in) is about 725 px wide there, so a figure
  that fills half of it crops to about 360 px, blurry on a 1280 px slide.
  `--pdf deck.pdf --page N --dpi 300` (with Poppler's `pdftoppm`) renders
  only the region at the resolution asked, so vector figures stay sharp
  (capped at `--max-width`). Prefer `--pdf` when Poppler is present; crop
  from the page PNG only without it.
- Crops are scaled to at most 1600 px wide (`--max-width`): sharp on a
  1280 px slide, and every HTML file embeds each image, so larger crops
  multiply the deck's size. Use `--jpeg` for photographs and screenshots.
  Use `--jpeg` for photographs and screenshots, PNG for plots, diagrams and
  text.
- Redraw a figure in code only when the instructor asks.
- No renderer and no Pillow: put a slot slide or a placeholder image line
  with the figure's description, and list it in the hand-over.

## 5. Check the result

- Every page is accounted for: merged, split or kept.
- Every retyped equation is marked; spot-check them against the page
  images.
- Faithful: every apparent source error is still as written on the slide,
  has its `note:` (ending "kept as in the source", which the hand-over
  lists by slide) and is in the hand-over list; box labels and symbols are
  as printed (no added periods, no bold or plain changes). Reworked:
  every correction is in the hand-over list.
- The deck builds without fatal problems; overflow warnings on converted
  slides usually mean a "(cont.)" split is needed.
