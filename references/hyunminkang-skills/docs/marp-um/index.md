# marp-um

Writes lecture slides for STEM courses as plain Marp Markdown and builds
them into HTML that works offline: the slides, student notes, instructor
notes and a review page. [Marp](https://marp.app/) is a free tool that
turns a plain-text Markdown file into slides; the skill brings its own
copy, so you install nothing. Math, code and figures are built by the same
bundled engine in Claude.ai, ChatGPT and coding agents.

**Tested in coding agents (Claude Code), on four worked examples with an
independent review; runs in Claude.ai and ChatGPT are under way**
([status](how-it-works.md#status)).

**Input:** a topic or outline, notes, a paper, a syllabus line, or old
slides as a PDF (from PowerPoint, Beamer, Keynote or anything else) or a
`.pptx`.

**Output:** one Marp file, `<deck>.md`, which stays the source you or the
agent can edit, built into four HTML files:

| file | what it is |
|---|---|
| `<deck>.html` | the slides: arrow keys, `f` full screen, `o` overview. No comment of any kind reaches it. |
| `<deck>_notes.html` | student notes: the slides as one readable page; fine to post |
| `<deck>_notes_instructor.html` | the same plus your instructor callouts (questions to ask, expected answers, pitfalls, timing); not for students |
| `<deck>_review.html` | every slide beside a comment box, with overflow and math checks and a **Copy feedback** button |

Every HTML file carries its own images and fonts, so you can email it or
post it in Canvas as one file. (A slides file built without Node needs a
rebuild where Node is installed, or its **Save rendered copy**, before
Canvas; see [Engine tiers](usage.md#engine-tiers-simply).) The slides need
no network; the notes load
their math renderer from the web when opened, unless you ask for an
offline build.

**In a chat** you get two downloads:

| download | what it is |
|---|---|
| `<deck>.html` | the slides; opens with one click |
| `<deck>.zip` | everything in a folder `<deck>/`: the four HTML files, the `.md`, images, theme, the code and runs behind the slides (`code/`, `runs/`, `figures-src/`, scripts such as `make_figures.R`), a README, and settings for the VS Code preview. Keep it: bring it back to a chat for changes. |

In a coding agent the files stay next to the `.md`; ask for a zip if you
want one.

**See it:** [themes](themes.md), and the [examples](examples.md): a deck
from a topic prompt and three public lecture PDFs converted in Claude
Code, each with the prompt, what the skill handed back, every slide on one
contact sheet, and what an independent review found.

## What it does

| job | you give | you get |
|---|---|---|
| **A. New deck** | a topic, outline, notes, paper or syllabus line | a deck drafted under the [authoring guide](authoring-guide.md), with instructor callouts |
| **B. Build** | a finished `.md` (or a deck zip) | the HTML files; the `.md` is not touched |
| **C. Convert** | a PDF of slides, or a `.pptx` | a Marp deck: text retyped, equations retyped as LaTeX, figures cropped from the pages ([conversion](conversion.md)) |
| **D. Revise** | the deck zip or `.md` plus requests, or feedback pasted from the review page | only the slides you named are changed, then rebuilt |

- **The code is the truth.** Every code block that shows output is run,
  and the real output is pasted in console style (`>` or `>>>` prompts).
  Code that can't run where the agent works (often R in a chat) gets a
  visible placeholder, and `fill_outputs.py` in the zip fills it on your
  computer.
- **Asks before drafting, in a chat:** a few intake questions, then a
  one-screen outline, then a five-slide pilot page (`<deck>_pilot.html`),
  each in its own reply, then the full deck. "Just build it" skips all
  three. Coding agents build in one go.
- **Accessible by default:** captions and header scopes on tables, each
  formula labelled with its TeX source for screen readers, contrast of at
  least 4.5:1 in every theme, and a warning for any figure without alt
  text. The build fails rather than ship a comment inside the slides.
- **HTML only:** no PDF or PowerPoint export, no logos, no animations.

## Three themes

All three share one dense layout (27 px body text, tight padding); only
the colors differ. `umich` is the default. Details and other schools'
colors: [Themes](themes.md).

![The marp-um smoke-test deck in the umich theme: navy title and section slides with a maize rule, off-white content slides with navy headings and maize underlines.](images/theme-umich.png)

## What a slide looks like

![A slide titled "1. Text, inline math and a box": a sentence with the sample mean formula, a pale blue box with a navy bar headed "Theorem (Central Limit Theorem)" holding a display formula, and two bullets.](images/slide-box.png)

![A slide titled "4. Python and C++ with a shell": a Python console block with >>> prompts and its output, a C++ block, and a shell block that compiles and runs it, each with colored syntax.](images/slide-code.png)

![A slide titled "6. A figure beside the text": four bullets on the left and, on the right 42 percent of the slide, a histogram of 2,000 bootstrap means with a vertical line at the sample mean.](images/slide-figure.png)

## The notes and the review page

The instructor notes show each slide's content as a readable page, with
your callouts in yellow boxes. The student notes are the same page
without the callouts.

![The instructor notes of the smoke-test deck: a yellow banner saying not to post the file for students, the slide text with rendered math and a theorem box, followed by yellow boxes labelled "Instructor note", "Ask the class", "Expected answer" and "Common pitfall".](images/notes-instructor.png)

The review page shows every slide beside a comment box. Type comments,
press **Copy feedback**, and paste the text into the chat
([how](usage.md#the-review-page)).

![The review page: a "Copy feedback" and a "Download feedback (.txt)" button, a Checks panel reporting no overflow, no math errors, no wrapped bullets, no retyped equations and no unverified output, a box for comments on the whole deck, then slide 1 and slide 2 each beside an empty comment box.](images/review-page.png)

## Requirements

None in a chat: everything the skill uses (the Marp engine, MathJax,
fonts, Python libraries) is inside the skill, and it needs no network.
In a coding agent: Python 3.9 or newer; Node 18 or newer is optional
(details on [Install](install.md)).
