# Using the skill

Talk to the agent in plain words; it picks one of four jobs.

| you say | job |
|---|---|
| "Make a 50-minute lecture on the bootstrap for first-year PhD students, with R code." | **A. New deck** from a topic, outline, notes, a paper or a syllabus line |
| "Build `week5.md` into slides." (with the `.md` or a deck zip) | **B. Build**: the `.md` is built as is, never edited |
| "Convert the attached lecture into marp-um slides. Keep the content faithful." (with a PDF or `.pptx`) | **C. Convert** ([details](conversion.md)) |
| "Here is my deck zip and my review feedback; apply it." | **D. Revise**: only what you asked for changes |

Add "just build it" to any request to skip the questions and stops below.
On ChatGPT, add "Show me the outline first and wait for my OK." to a new
deck or a conversion: ChatGPT runs a skill as one task and skips the stops
otherwise.

## In a chat (Claude.ai, ChatGPT)

A new deck (A) or a conversion (C) goes through two short stops, the
outline and the pilot, so you can steer before the whole deck exists. Each
stop is its own reply that waits for yours.

1. **Profile.** If you attach a `slides_profile.yaml` (or paste one), the
   agent follows it. See [Course profiles](profiles.md).
2. **Extract** (C only). The PDF or `.pptx` becomes a numbered outline
   with page images.
3. **Questions.** At most four, each with a default, only about what you
   didn't already say. They come at the end of the outline message; only
   when your request leaves the audience, length or languages open do they
   come first, in a reply of their own:

    - audience and level
    - length (minutes or slides)
    - code languages
    - sections to include or skip
    - for a conversion: keep it faithful, or rework it?

    On a first run, it offers to save your answers as `slides_profile.yaml`.

4. **Outline stop.** One screen: the sections, each slide's title and key
   message, which slides carry code, math or figures, the running example,
   and what is left out, then any open questions. Reply "OK" or edit it.
5. **Pilot stop.** About five representative slides (the title, display
   math, code with real output, a figure, a table), built for real and
   handed over as one file, the pilot page `<deck>_pilot.html` (a review
   page of those slides; the full build's review page is
   `<deck>_review.html`, so a saved pilot is never mistaken for it). Open
   it, comment, and paste your feedback back ([below](#the-review-page)).
6. **Draft, verify, build.** The agent writes the rest of the deck into the
   same `.md`, runs every code block that shows output and pastes the real
   output, builds all four HTML files, and fixes anything the checks
   reject.
7. **Hand over.** Two downloads, `<deck>.html` and `<deck>.zip`, and a
   short summary that the packaging script writes from the build (the
   agent pastes it and adds what no script knows): the engine tier, the
   slide count, theme and size, whether overflow and wrapped bullets were
   measured (or only estimated), slides whose output it could not produce,
   equations it retyped from your PDF (with their pages), apparent errors
   in the source kept as written, how to review; then the defaults it
   chose and any warnings it left, with the reason.

| app | how the files appear |
|---|---|
| Claude.ai | as download cards under the reply |
| ChatGPT | as links in the reply; download them promptly, since sandbox files expire |

Open `<deck>.html` in your browser: arrow keys or a click move between
slides, `f` is full screen, `o` the overview. Keep the zip; the agent needs
it for any later change.

## In a coding agent (Claude Code, Codex, Copilot, Antigravity)

No intake and no stops: the agent builds the whole deck in one go from
your request, the profile and the defaults, then hands over the summary
the build writes (`build_deck.py --handover`: the file paths, tier, slide
size, whether overflow and wrapped bullets were measured, and the rest)
plus the defaults it chose. Ask for changes afterwards, or ask for an outline first if you want
one. For a conversion it asks one question, faithful or reworked, only if
your request doesn't say.

The files stay next to the `.md` (by default in `slides/<deck>/`, or the
folder you name), with figures in `images/`. No zip unless you ask.

**Overflow is measured.** When Chrome, Chromium or Edge is installed, the
build measures every slide in a headless browser (tiers 1-2: the rendered
slides, which takes seconds; tier 3: the review page, which first draws
every slide): content that runs past the bottom, and bullets and slide titles
that wrap onto a second line. The agent fixes them before handing over
(splits the slide, moves extras to the instructor notes, shortens the
bullet or title) and lists any it kept, with the reason. Without a
browser the build estimates instead and says `estimate only`; if the
browser fails, it says `measuring failed in <browser>: <reason>; estimate
only`. In a chat the agent never retries a failed measurement; open
`<deck>_review.html`, which measures every slide in your browser. Say "don't measure" (the build's
`--no-measure`) to skip the browser.

## The review page

`<deck>_review.html` shows every slide at a readable size beside a comment
box, with a **Checks** panel at the top: slides that overflow (measured in
your browser), math that failed to render, slide titles and bullets that wrap onto a second
line, equations retyped from a source PDF, and code output that was not
produced by running it.

1. Type a comment beside any slide, and in **Comments on the whole deck**
   if you like. Comments are kept in your browser for this build of the
   deck, so you can close the page and come back.
2. Press **Copy feedback**. If the page can't use the clipboard, it shows
   the text in a box to copy by hand, and **Download feedback (.txt)**
   saves it as `<deck>_feedback.txt`.
3. Paste the text into the chat. It looks like this:

    ```text
    Feedback on bootstrap-intro.md (The bootstrap), marp-um-build 2026-11-03T21:50:43Z
    Whole deck: use B for the number of resamples throughout
    Slide 6 (The bootstrap means are spread around the sample mean): make the figure larger
    Slide 9 (When the bootstrap fails): add an example with the sample maximum
    ```

The agent finds each slide by its title (numbers shift when slides are
added), applies the comment there, rebuilds, and lists what it changed for
each comment, or why not.

## Revising later

Start a new chat with the skill, attach the `<deck>.zip` from last time,
and say what to change, or paste review feedback. The zip holds the `.md`,
the images, the profile and the theme, and the sources behind the slides:
scripts such as `make_figures.R` next to the `.md`, and the folders
`code/` (programs and `run_all.sh`), `runs/` (the session script and its
output), `snippets/` and `figures-src/`. The agent picks up where it left
off and can re-run the code.

- **Only what you asked changes.** Untouched slides are not restyled or
  reworded, even if the rules changed since.
- Code the agent changes is run again and its output re-pasted.
- You can also edit the `.md` by hand ([Writing slides by hand](writing.md))
  and ask for a build (job B). Edit it inside the unzipped `<deck>` folder,
  then zip the whole folder again and attach that zip, not the `.md`
  alone: the `.md` needs its images and theme beside it
  ([how to zip](writing.md#build)).

## Output the agent could not produce

When code can't run where the agent works (often R in a chat sandbox), the
slide shows a placeholder such as `[output: run snippets/slide-07.R]`, and
the zip includes the code in `snippets/` and a small script,
`fill_outputs.py`. You fill the placeholders on your own computer, which
needs Python 3.9 or newer and whatever runs the code: R (with `Rscript`),
a C++ compiler, or bash.

!!! note "On your computer"
    1. Unzip `<deck>.zip`. You get a folder, `<deck>`.
    2. Open a terminal in that folder.
        - Mac: open **Terminal**, type `cd ` (with a space), drag the
          `<deck>` folder into the window, and press Enter.
        - Windows: open the `<deck>` folder, click the address bar, type
          `cmd`, and press Enter.
    3. Run the script (Mac first, Windows second):

        ```bash
        python3 fill_outputs.py bootstrap-intro.md
        ```

        ```bat
        py fill_outputs.py bootstrap-intro.md
        ```

    4. Zip the whole `<deck>` folder again (Mac: right-click →
       **Compress**; Windows: right-click → **Send to → Compressed (zipped)
       folder**).
    5. In a new chat with the skill, attach that zip, not the `.md` alone,
       and ask for a build.

The script runs each snippet (R with `Rscript`, Python, C++ compiled with
`-std=c++17`, shell with bash), pastes the real output over each
placeholder, keeps the old deck as `bootstrap-intro.md.bak`, and changes
nothing else.

If you have the skill folder on your computer, you can rebuild there
instead: `python3 <skill folder>/scripts/build_deck.py bootstrap-intro.md`
([where the skill folder is](writing.md#build)).

## Engine tiers, simply

The slides can be made three ways. The agent picks the best one available
and tells you which ran.

| tier | when | what you notice |
|---|---|---|
| 1 | Marp's own tool, marp-cli 4.5.x (4.5.1 tested), is installed; other versions are skipped | nothing: finished slides |
| 2 | Node.js is available (ChatGPT, probably Claude.ai, most laptops) | the same finished slides as tier 1, byte for byte |
| 3 | no Node (locked sandboxes) | the file holds the deck and draws the slides when you open it, offline; a progress message shows while math renders |

A tier-3 file looks fine in a browser, but Canvas reads files without
running them, so it would see an almost empty page there. For Canvas,
post either a tier-1 or tier-2 rebuild (any computer with Node), or the
file the slides' **Save rendered copy** button saves. Details:
[How it works](how-it-works.md#engine-tiers).

## Tips

- Name the deck and the folder you want; otherwise the agent picks a short
  name such as `bootstrap-intro` and uses `slides/<deck>/`.
- Say "no notes", "no instructor notes" or "no review page" to leave one
  out; all are built otherwise.
- Say which theme you want: `umich` (default), `classic` or `chalk`, or
  ask for your school's colors ([Themes](themes.md)).
- Put lasting preferences (audience, languages, notation, words to avoid)
  in a profile once instead of repeating them.
- "Offline notes" embeds the math renderer in the notes, for readers
  without a network (about 2.3 MB more per notes file).
