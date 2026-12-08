# Writing slides by hand

A marp-um deck is one plain-text file in [Marp](https://marp.app/)
Markdown. You never have to touch it: the agent writes and edits it. But
it is short and readable, and fixing a typo yourself is often faster than
asking. This page is Marp in five minutes, as this skill uses it. The
compact version, the one the agent reads, is the
[Syntax reference](syntax.md).

## A deck in one screen

````markdown
---
marp: true
theme: umich
paginate: true
math: mathjax
title: "Lecture 2: Factorization Theorem"
footer: "BIOSTAT 602: Statistical Inference"
---
<!-- _class: lead -->
<!-- _paginate: false -->
# BIOSTAT 602
## Lecture 2: Factorization Theorem

---

## Sufficient statistics

> **Theorem (Factorization).** $T(X)$ is sufficient for $\theta$ iff
> $f(x \mid \theta) = g(T(x) \mid \theta)\, h(x)$.

- One key message per slide

<!-- ask: Is the sample median sufficient for a normal mean? -->
<!-- answer: No; ... -->
````

- **Front matter**, between the first two `---` lines: `marp: true`, the
  theme, page numbers, MathJax, the title (shown in the browser tab) and
  the footer (the course name, at the bottom of every slide). Without it
  the build uses `umich` and MathJax.
- **`---`** on its own line, with a blank line above, starts a new slide.
- **`## Title`** on every slide. One key message per slide; if the title
  needs "and", it is two slides.
- **Lead slides:** `<!-- _class: lead -->` at the top of a slide makes it a
  title or section slide in the theme's dark color. `<!-- _paginate: false -->`
  hides its page number. A section divider is a lead slide with
  `## Section name` and one line.

## Boxes

A block quote whose first words are bold and end in a period becomes a box,
in place, with an accent bar; the bold phrase is its title.

```markdown
> **Definition.** The bootstrap standard error is the standard deviation
> of the $B$ recomputed statistics.
```

Use `**Theorem (Name).**`, `**Definition.**`, `**Key idea.**`,
`**Example.**`. One box per slide is the norm, two at most.

## Math

- Inline: `$\bar X_n = \frac{1}{n}\sum_{i=1}^n X_i$`.
- Display: `$$ ... $$` on their own lines. For a derivation, one step per
  row:

    ```markdown
    $$
    \begin{aligned}
    \hat\beta &= (X^\top X)^{-1} X^\top y \\
    \operatorname{Var}(\hat\beta) &= \sigma^2 (X^\top X)^{-1}
    \end{aligned}
    $$
    ```

- A literal dollar sign is `\$`.
- Only `$` and `$$`, also in the instructor notes: Marp slides do not
  render `\(...\)` or `\[...\]` (the build warns about them).
- The build always uses MathJax, and the notes show exactly the same TeX as
  the slides (the build checks this).

## Code and console output

Fence code with a language label: `r`, `py` (or `python`), `cpp`, `c`,
`java`, `bash`, `make`, `sql`, `text`. Show output the way a console prints
it, with the prompt (`>` in R, `>>>` in Python) before each call:

````markdown
```r
> round(mean(x), 3)
[1] 1.239
> quantile(boot, c(0.025, 0.975))
     2.5%     97.5%
0.8761971 1.6909138
```
````

- Never write output as `#>` comments.
- Keep lines under about 100 characters: Marp shrinks the whole block to
  fit its longest line.
- About 12 lines of code fit on a slide with two bullets.
- If you change code by hand, run it and paste the new output (or ask the
  agent to).

## Figures

| you want | write |
|---|---|
| a plot beside the text | `![bg right:40% fit A histogram of 2,000 bootstrap means](images/boot.png)` |
| the same on the left | `![bg left:40% fit ...](images/boot.png)` |
| a figure in the flow, 600 px wide | `![w:600 Scatter plot of y against x](images/scatter.png)` (`h:` sets the height) |

- `bg right:40%` puts the image on the right 40% of the slide and narrows
  the text column. **`fit` keeps the whole plot**; without it Marp crops
  the image to fill the space.
- Everything after the keywords is the alt text: say what the figure shows
  and the one thing to see in it. The build warns when it is missing.
- Images go in `images/` next to the `.md`. The build puts them inside
  each HTML file.
- Define every color, line and dot in words on the slide ("the navy line
  marks the sample mean").

## Tables

Ordinary Markdown tables, with short header words and at most about six
rows. Math works in cells. The build adds a caption (the slide title) and
header scopes for screen readers. Give every column a header: an empty
header cell is a build warning (a screen reader names no column). For two
columns of content, use the two-column layout below, not a table.

## Two columns

`<!-- _class: cols -->` at the top of a slide puts its content in two
columns, with no HTML. The title spans both; the blocks after it (lists,
paragraphs, boxes, code, images) split in half, in order: the first half on
the left, the rest on the right.

```markdown
<!-- _class: cols -->

## Genotype counts and frequencies

- $n_{AA} = 30$
- $n_{Aa} = 50$

+ $\hat p_{AA} = 0.30$
+ $\hat p_{Aa} = 0.50$
```

- Start the second list with `+` instead of `-`: two lists in a row with
  the same bullet are one list to Markdown. A label line above each list
  (`**Counts**`) also keeps them apart.
- Blocks side by side line up, so give both columns the same blocks (one
  list each, or a label and a list each).
- `cols-wide-left` or `cols-wide-right` makes one column 60% wide.
- `<!-- _class: cols-span -->` lets the first block under the title, such
  as an intro line, span both columns; the blocks after it split in half.
  (Equal columns only.) If the intro is a list, give it its own bullet:
  `-` for the intro, `+` for the left list, `-` again for the right.
- It works in the VS Code preview too. The notes show the blocks one after
  another.

## Conversation and placeholder slides

- `<!-- _class: chat -->`: each block quote is one turn of a conversation,
  e.g. with an AI assistant.

    ```markdown
    > **You:** Write a function that returns the bootstrap standard error.

    > **Assistant:** Resample with `sample(x, replace = TRUE)` ...
    ```

- `<!-- _class: slot -->`: a dashed box reminding you to add a screenshot
  later:

    ```markdown
    > **Screenshot to capture:** the course page, cropped to the top menu.
    ```

## Instructor callouts: what goes where

Comments never appear on the slides. Some kinds go to the instructor notes:

| you write | slides | student notes | instructor notes |
|---|---|---|---|
| `<!-- note: ... -->` (or `instructor:`) | no | no | "Instructor note" |
| `<!-- ask: ... -->` | no | no | "Ask the class" |
| `<!-- answer: ... -->` | no | no | "Expected answer" |
| `<!-- pitfall: ... -->` | no | no | "Common pitfall" |
| `<!-- timing: ... -->` | no | no | "Timing" |
| `<!-- background: ... -->` | no | no | "Background" |
| `<!-- unverified: reason -->` | no | no | "Unverified output" |
| `<!-- retyped: page 4 -->` | no | no | no; the review page lists the slide among equations retyped from a source page |
| `<!-- notes-skip -->` | no; the slide still shows | the slide is left out | the slide is left out (an intermediate step of a reveal) |
| `<!-- anything else -->` | no | no | no: stays in the `.md` for you |
| `<!-- _class: lead -->` and other Marp directives | applied | applied | applied |

Callouts may span several lines and use Markdown. Put them after the
slide's content, one per idea. Side remarks, history and "for the
curious" belong in a callout, not on the slide.

## Preview in VS Code

The deck zip includes `.vscode/settings.json`, which tells the Marp
extension where the theme is.

1. Install the **Marp for VS Code** extension.
2. Unzip `<deck>.zip`, then **File → Open Folder** and choose the `<deck>`
   folder (not just the `.md` file).
3. Trust the folder when asked: VS Code reads the theme setting only from a
   trusted folder.
4. Open `<deck>.md` and click **Open Preview to the Side**.

The preview is close to the built slides, not identical; rebuild to see
the real output. If it shows Marp's plain default look, the folder was not
opened or not trusted.

## Build

**In a chat:** attach the deck and ask for a build.

- If you edited the `.md` inside an unzipped deck folder, zip the whole
  `<deck>` folder again and attach that zip, not the `.md` alone. The
  `.md` needs its `images/` folder, and any custom theme (such as
  `osu.css`), beside it; the old zip still holds the old `.md`.
    - Mac: right-click the folder → **Compress**.
    - Windows: right-click the folder → **Send to → Compressed (zipped)
      folder**.
- A deck that has no images and uses a built-in theme can go as the `.md`
  alone.

**On your computer:** you need Python 3.9 or newer and the skill folder.
In a coding agent the skill folder is already installed. Otherwise it is
the folder `marp-um/` inside
[`zip/claude/marp-um.zip`](https://github.com/hyunminkang/skills/raw/main/zip/claude/marp-um.zip);
unzip it anywhere (or clone the repository). Then:

```bash
python3 <skill folder>/scripts/build_deck.py lecture02.md
```

It writes the four HTML files next to the `.md`, prints the engine tier
and every check, and stops with a message naming the slide if something is
wrong (an unclosed formula, a missing image, a comment that would leak into
the slides). Fix the `.md`, never the HTML, and build again.
