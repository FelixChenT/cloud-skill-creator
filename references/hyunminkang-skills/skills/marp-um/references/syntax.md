# Deck syntax (cheat sheet)

A deck is standard Marp Markdown: anyone can edit it in a text editor and
see it in the VS Code Marp preview. The build renders any valid Marp and
never rewrites the `.md`.

## Skeleton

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
<!-- _paginate: false -->
# Lecture 2: Factorization Theorem
## BIOSTAT 602: Statistical Inference

---

## Sufficient statistics

> **Theorem (Factorization).** $T(X)$ is sufficient for $\theta$ iff
> $f(x \mid \theta) = g(T(x) \mid \theta)\, h(x)$.

- One key message per slide

<!-- ask: Is the sample median sufficient for a normal mean? -->
<!-- answer: No; ... -->
```

The title slide puts the lecture title first (`#`) and the course line
second (`##`); a profile with `title_order: course-first` swaps them
(`profile.md`).

Without front matter the build uses `theme: umich` and MathJax. The build
always uses MathJax, even if the deck says `math: katex`.

## Elements

| element | syntax |
|---|---|
| slide break | `---` on its own line, blank line above |
| slide title | `## Title` |
| title or section divider | `<!-- _class: lead -->` at the top of the slide |
| no page number on one slide | `<!-- _paginate: false -->` |
| box (definition, theorem, key idea) | `> **Label.** text`: in place, accent bar, bold lead phrase as its title |
| inline / display math | `$...$` / `$$...$$` (display on its own lines); never `\(...\)` or `\[...\]` |
| code | a fence with a label: `r`, `py`/`python`, `cpp`, `c`, `java`, `bash`, `make`, `sql`, `text` |
| console output | `> ` (R) / `>>> ` (Python) prompts inside the fence; never `#>` comments |
| figure beside text | `![bg right:40% fit Alt text](images/x.png)` (`left:40%` too); `fit` keeps the whole plot |
| figure in the flow | `![w:600 Alt text](images/x.png)` (`h:` also works) |
| conversation slide | `<!-- _class: chat -->`: block quotes become turns (`> **You:** ...`) |
| screenshot to capture later | `<!-- _class: slot -->`: the box is drawn as a dashed placeholder |
| two columns | `<!-- _class: cols -->` (60/40: `cols-wide-left`, `cols-wide-right`; an intro line across both: `cols-span`): see below |
| one-off tweak | `<style scoped> section { font-size: 24px; } </style>` (use rarely) |
| 4:3 slides | `size: 4:3` in the front matter, only when the source's figures need it (default 16:9) |

Not used: HTML layouts (`<div>`), chips, logos, fragments (`*` lists that
reveal), transitions. Marp shows only a few HTML tags; write Markdown.

## Two columns

`<!-- _class: cols -->` at the top of a slide lays it out in two columns:
the `## Title` spans both, and the blocks after it (lists, paragraphs, boxes,
code, images) split in half, in order: the first half fills the left
column, the rest the right (an odd block goes left). Blocks side by side
line up, so give both columns the same blocks: one list each, or a label
line and a list each.

```markdown
<!-- _class: cols -->

## Genotype counts and frequencies

- $n_{AA} = 30$
- $n_{Aa} = 50$

+ $\hat p_{AA} = 0.30$
+ $\hat p_{Aa} = 0.50$
```

- Two lists in a row need different bullets (`-` then `+`): with the same
  bullet, Markdown joins them into one list, and it fills the left column.
  A label line above each list (`**Counts**`) also separates them.
- `cols-wide-left` / `cols-wide-right` make the left / right column 60%.
- `<!-- _class: cols-span -->`: the first block under the title (an intro
  line) spans both columns too, and the blocks after it split in half. If
  that intro is a list, give it its own bullet, as with any two lists in
  a row:

  ```markdown
  <!-- _class: cols-span -->

  ## Testing Hardy-Weinberg equilibrium

  - Consider a sample of $2N$ alleles

  + $n_A$ alleles of type A
  + $n_B$ alleles of type B

  - Frequency $p_A = n_A / (2N)$
  - Frequency $p_B = n_B / (2N)$
  ```

  `cols-span` has equal columns; it does not combine with
  `cols-wide-left` or `cols-wide-right`.
- The notes show the blocks one after another. Never lay out columns as a
  table: a table with empty header cells is a build warning.

## Comments

No comment of any kind reaches the slides (`<deck>.html`); the build fails
if comment text shows up there.

| comment | goes to |
|---|---|
| `<!-- note: ... -->` (alias `instructor:`) | instructor notes, "Instructor note" |
| `<!-- timing: ... -->` | instructor notes, "Timing" |
| `<!-- ask: ... -->` | instructor notes, "Ask the class" |
| `<!-- answer: ... -->` | instructor notes, "Expected answer" |
| `<!-- pitfall: ... -->` | instructor notes, "Common pitfall" |
| `<!-- background: ... -->` | instructor notes, "Background" |
| `<!-- unverified: reason -->` | instructor notes, "Unverified output"; listed by the build and the review page |
| `<!-- retyped: page 4 -->` | review page list of equations retyped from a source page (job C) |
| `<!-- notes-skip -->` | the slide is left out of both notes (an intermediate step of a reveal) |
| `<!-- anything else -->` | nowhere: stays in the `.md` for the author |
| Marp directives (`<!-- _class: lead -->`, `<!-- _paginate: false -->`, ...) | applied, not shown |

Callouts may span several lines and use Markdown. A callout alone between
paragraphs stays at that spot in the instructor notes; one inside a list,
table or block quote moves to the end of its slide.

## Unverified output

When code cannot run where the deck is written, the slide gets a marker,
a placeholder block, and the code goes in `snippets/` next to the deck:

````markdown
```r
> summary(fit)
```

<!-- unverified: no R in this sandbox -->
```text
[output: run snippets/slide-07.R]
```
````

`python3 fill_outputs.py <deck>.md` runs each named snippet once in
`snippets/` (R with `Rscript`, `.py` with Python, `.cpp` compiled with
`-std=c++17`, `.sh` with bash) and replaces the marker and the placeholder
with the real output. It keeps `<deck>.md.bak` and changes nothing else.

## Limits to keep in mind

- Code lines at most about 100 characters: Marp shrinks the whole block to
  fit the longest line.
- About 630 px of content fit under the title at the 27 px body text:
  about nine one-line bullets, or a 12-line code block and two bullets.
  `check_deck.py` estimates each slide; the review page measures it.
- `headingDivider` works in the slides, but set it in the front matter
  (the notes do not read it from a comment), and the review page counts
  only `---` breaks.
- The notes use Python-Markdown, which differs from Marp in rare cases:
  `1)` ordered lists and backslash line breaks. Use `1.` lists and blank
  lines.
- Math is written with $ and $$ only, in slides and in notes (callouts
  too): Marp slides render no `\(...\)` or `\[...\]`, and in a chat app
  those lose their backslashes on the way. `check_deck.py` warns about
  them, naming the slide.
- Write a literal dollar sign as `\$`.
