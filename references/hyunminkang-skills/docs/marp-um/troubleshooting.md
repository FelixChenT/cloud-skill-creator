# Troubleshooting

For install problems (the upload is rejected, the agent doesn't list the
skill), see [Install a skill → Troubleshooting](../install.md#troubleshooting).

## In a chat

**The skill doesn't start, or its scripts don't run.**

- Claude.ai: turn on **Settings → Capabilities → Code execution and file
  creation**.
- Call it by name: type **/** (Claude.ai) or **@** (ChatGPT) and pick
  `marp-um`.

**I don't see a preview of the slides in the chat.** Expected: download
`<deck>.html` and open it in your browser. ChatGPT's Canvas is not
available on GPT-5.5 and later.

**ChatGPT's download links stopped working.** Sandbox files expire.
Download promptly; if they are gone, ask the agent to build again.

**The agent says R (or C++) could not run.** Expected in many chat
sandboxes. The slide shows a placeholder, and the zip has the code in
`snippets/` plus `fill_outputs.py`: run `python3 fill_outputs.py <deck>.md`
in the unzipped folder on a computer with R (or a compiler), zip the folder
again and attach it for a rebuild
([step by step](usage.md#output-the-agent-could-not-produce)).

**The agent tried to install packages.** It doesn't need to: everything is
inside the skill. Tell it to use the bundled scripts.

## The slides

**The build fails with "comment text in the slides".** A comment did not
close (`-->` missing), or it sits inside something Marp shows as text.
Fix the `.md` (never the HTML) and rebuild.

**The build fails with "math errors" or "notes' math differs".** An
unbalanced brace or an unknown command; the message names the slide. An
odd number of `$` on a slide also warns: write a literal dollar sign as
`\$`. Math written with `\(...\)` or `\[...\]` warns too, naming the
slide: Marp slides render only `$` and `$$`, so write math with those, in
the notes as well.

**The build fails with "image not found" or "image left as a local
path".** Fix the path (relative to the `.md`), or the image's alt text:
brackets may nest only once (`x on [0, 1]`). In a chat, the usual cause is
a `.md` attached on its own: after editing a deck by hand, zip the whole
`<deck>` folder again (with its `images/` and any custom theme) and attach
that zip ([how](writing.md#build)).

**A slide is too full (overflow warning), or a bullet or title wraps.**
Split the slide, move the extras into a `<!-- note: ... -->` callout, or
shorten the bullet or title (a title beside a `bg right` figure has less
room). Without a browser the warning at build time is an estimate; the
review page measures the real heights in your browser.

**A whole code block is tiny.** One line is too long: Marp shrinks the
block to fit its longest line. Keep lines under about 100 characters.

**A plot is cut off.** Add `fit`: `![bg right:40% fit ...](...)`. Without
it, Marp crops the image to fill the space.

**The slides look empty in Canvas.** A tier-3 file (built without Node)
draws its slides when opened in a browser; Canvas reads files without
running them. Post a rebuild made where Node is installed, or the file the
slides' **Save rendered copy** button saves.

**The notes show raw TeX like `$\bar X$`.** The notes load their math
renderer from the web when opened. Without a network, ask for "offline
notes" (`--offline`).

**"not run (tier 3)" in the build output.** Not an error: without Node,
checks that need the rendered slides can't run at build time. The review
page reports math errors and overflow when you open it.

## Editing by hand

**The VS Code preview shows plain Marp, not the theme.** Open the deck
folder with **File → Open Folder** (not just the `.md`), trust it when
asked, and keep `.vscode/settings.json` beside the `.md`. VS Code reads
that setting only from a trusted folder.

**The preview and the built slides differ slightly.** Expected; the
preview is close, not identical. Rebuild to see the real output.

**Numbered lists or line breaks look wrong in the notes.** The notes use
a different Markdown reader in rare cases: write `1.` (not `1)`) for
numbered lists, and blank lines instead of a backslash at the end of a
line.

## Themes

**I want my school's colors.** Ask for a theme in those colors; the agent
runs `make_theme.py` ([Themes](themes.md#your-schools-colors)). If one of
your colors is too light for text, the script darkens it until it reads
at 4.5:1.

**I want a logo on the slides.** Not supported: themes are colors and
fonts only.
