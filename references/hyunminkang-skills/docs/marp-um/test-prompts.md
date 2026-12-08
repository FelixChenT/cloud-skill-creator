# Test prompts

Five short tests, run on each chat platform: Claude.ai and ChatGPT. Each
test is one chat. Type exactly what each turn says, and
reply "OK" to any question the script does not cover.

**Setup, once per platform:** upload `zip/claude/marp-um.zip`
([Install](install.md)). Start a **new chat** for each test.

**Input files** are in the repository's
[`samples/marp-um/`](https://github.com/hyunminkang/skills/tree/main/samples/marp-um)
folders, under `input/`.

| # | tests | attach | turns |
|---|---|---|---|
| 1 | the engine works here | nothing | 1 |
| 2 | a new deck, with the chat stops | nothing | 3 |
| 3 | converting a PDF, faithfully | `hardy-weinberg/input/666.2017.02_-_Hardy_Weinberg_Equilibrium.pdf` | 3 |
| 4 | revising with review feedback | the zip from test 2 | 1 |
| 5 | reworking code-heavy slides | `cpp-fisher/input/Bios615-fa12-lec03-presentation.pdf` | 3 |
| 6 | a theme in a school's colors | nothing | 1 |

Tests 1-4 matter most. Test 5 is the longest; run it where time allows.
Test 6 checks a theme made on request.

**On ChatGPT**, end the first message of tests 2, 3 and 5 with "Show me
the outline first and wait for my OK." ChatGPT runs a skill as one task
and skips the stops without it.

## 1. Smoke test

> Use marp-um to build its smoke-test deck and tell me which engine tier ran.

**Check:** the reply names the tier (1, 2 or 3). Open the `smoke.html` it
hands back. Slides 2-6 show a theorem box with math, an aligned equation
and a matrix, colored R/Python/C++ code, a table, and an uncropped
histogram on the right.

## 2. A new deck (chat stops)

| turn | you type |
|---|---|
| 1 | Use marp-um to make a 20-minute lecture on the bootstrap for first-year PhD biostatistics students, with R code. |
| 2 (it shows an outline, maybe with a question or two; it builds nothing yet) | Defaults are fine. Go ahead. |
| 3 (it hands over the pilot page, `<deck>_pilot.html`, of about 5 slides) | Looks good. Build the full deck. |

**Check:**
- each stop happens, in its own reply: the outline (with any questions),
  then the pilot (no slides are built before the pilot, and nothing more
  than the pilot before your OK);
- the final reply offers **two downloads**, `<deck>.html` and `<deck>.zip`;
- the R outputs on the slides are real. If R is missing in the sandbox,
  the slides show placeholders and the hand-over says so; nothing is
  invented.

**Keep the zip** for test 4.

## 3. Converting a PDF, faithfully

| turn | you type |
|---|---|
| 1 (attach the 666 PDF) | Convert the attached lecture into marp-um slides. Keep the content faithful. |
| 2 (it shows an outline) | OK. |
| 3 (it hands over the pilot page, `<deck>_pilot.html`) | Looks good. Build the full deck. |

**Check:**
- 36 slides for 36 pages, with the figures cropped from the PDF;
- the hand-over lists apparent errors in the source (for example the
  wrong conditioning in the page 27 title) as **kept as written**, not
  silently fixed;
- the equations match the PDF.

## 4. Revising with review feedback

Open `<deck>_review.html` from test 2's zip. Type a comment on any two
slides, for example "Split this slide into two" and "Shorter title". Press
**Copy feedback**. Then:

| turn | you type |
|---|---|
| 1 (attach test 2's zip) | Apply this feedback to my deck: *(paste the copied feedback)* |

**Check:** only the two slides you commented on change, and you get a new
zip and `<deck>.html`.

## 5. Reworking code-heavy slides

| turn | you type |
|---|---|
| 1 (attach the 615 PDF) | Convert the attached lecture into marp-um slides, update the C++ to modern C++17, and run every snippet. |
| 2 (it shows an outline) | OK. |
| 3 (it hands over the pilot) | Looks good. Build the full deck. |

**Check:**
- it does **not** ask "faithful or reworked?", because updating code
  means reworked;
- the C++ is compiled and its real output is shown, or, with no compiler
  in the sandbox, placeholders plus a `snippets/` folder;
- the corrections to the source are listed in the hand-over.

## 6. A school's colors

> Make a marp-um theme in Ohio State colors and rebuild the smoke test with it.

**Check:** the slides use the school's colors (headings, boxes, table
headers, title slides); the zip holds the new theme's `.css` and the
palette file it was made from; the hand-over gives the lowest contrast
ratio (at least 4.5:1).

## Sending the results back

For each test, save everything the chat handed back (downloads,
unchanged) plus a `chat.md` with the agent's replies copied as text and a
line on anything that went wrong, into:

| test | folder |
|---|---|
| 1 | `samples/marp-um/smoke-test/output/<platform>/` |
| 2 | `samples/marp-um/bootstrap/output/<platform>/` |
| 3 | `samples/marp-um/hardy-weinberg/output/<platform>/` |
| 4 | `samples/marp-um/bootstrap/output/<platform>/revised/` |
| 5 | `samples/marp-um/cpp-fisher/output/<platform>/` |
| 6 | `samples/marp-um/osu-theme/output/<platform>/` |

Name `<platform>` after the product and model, e.g. `claude-opus-5-5`,
`chatgpt-5-6`. Then ask the agent to add them to
the [Examples](examples.md).
