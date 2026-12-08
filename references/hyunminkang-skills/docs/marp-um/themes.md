# Themes

Three themes ship with the skill. They share one layout, dense enough for
lecture content (27 px body text, tight padding: about nine one-line
bullets under a title), and differ only in color. Pick one with
`theme:` in the deck's front matter, in the [profile](profiles.md), or
just by asking ("use the chalk theme").

- **Fonts:** Atkinson Hyperlegible for text and JetBrains Mono for code
  (both SIL Open Font License), embedded in each theme file, so no font
  is downloaded.
- **Contrast:** every text and background pair is at least 4.5:1 (WCAG AA
  for normal text), code colors included. The build checks it again on
  every deck.
- **No logos.** No theme has a logo or wordmark, and the skill does not
  add one.

The screenshots show the skill's smoke-test deck, one slide per feature.

## umich (default)

Navy `#00274C` headings and title slides, maize `#FFCB05` rules, on
off-white paper.

![The smoke-test deck in the umich theme: navy title and section slides, off-white content slides with navy headings over a maize rule, pale blue boxes with a navy bar, light gray code blocks with colored syntax, and a table with a navy header row.](images/theme-umich.png)

## classic

Dark slate headings and teal accents on white.

![The smoke-test deck in the classic theme: dark slate title and section slides, white content slides with slate headings over a teal rule, pale teal boxes with a teal bar, and a table with a slate header row.](images/theme-classic.png)

## chalk

Light text on dark slate, amber accents, for dark rooms or by preference.
Code colors are a separate set checked against the dark code background.

![The smoke-test deck in the chalk theme: dark slate slides with light text, amber rules under the headings, darker boxes with an amber bar, dark code blocks with light syntax colors, and the white-background plots shown as they are.](images/theme-chalk.png)

Plots keep their own background: a plot drawn on white stays white on a
chalk slide, as above.

## Your school's colors

Ask the agent: *"Make a marp-um theme in Ohio State colors and rebuild the
deck with it."* It runs `make_theme.py` with two colors, a primary (for
headings and title slides) and an accent (for rules and bars):

```bash
python3 <skill folder>/scripts/make_theme.py --name osu \
    --primary '#BB0000' --accent '#666666' --title "Ohio State" --out <deck folder>
```

```text
wrote <deck folder>/osu.css (lowest contrast 4.81:1)
```

Then set `theme: osu` in the deck's front matter (the agent does this) and
rebuild. The theme file travels in the deck zip, so a later chat can
rebuild with it.

- **The contrast check.** The primary color is darkened (lightened, on a
  dark theme) until text in it reads at 4.5:1 on the paper; the accent is
  adjusted the same way where it is used for text, on title slides. Every
  text and background pair is then checked, and if any pair is still below
  4.5:1, nothing is written and the failing pairs are listed. The output
  line reports the lowest contrast found; `--report` prints every pair.
- **Dark paper:** add `--dark` to start from the chalk palette instead of
  classic.
- **Full control:** `--palette-file my_palette.json` takes every color
  explicitly (the keys of `scripts/palettes.json`), with the same check.
- **No logo**, even on request: a theme is colors and fonts only.

## How a theme file is made

Each theme is one flat CSS file in `themes/`, written by `make_theme.py`
from `scripts/theme_template.css` and a palette in `scripts/palettes.json`.
Every color is a literal hex value (no CSS variables, no `@import`), so
Marp, VS Code's preview and accessibility checkers that read stylesheets
without rendering them all see the same colors. On a dark theme every rule
that sets a text color also states its background, because such checkers
assume white otherwise.

Edit the palette and rerun the script rather than editing a theme file;
`make_theme.py --all` rebuilds the three built-in themes.
