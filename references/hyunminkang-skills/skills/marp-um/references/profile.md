# Course profile: `slides_profile.yaml`

A profile holds what stays the same across a course's decks: audience,
languages, notation, terms to avoid. The skill **drafts it from the intake
answers** and offers to save it; instructors rarely edit it by hand. It
overrides the skill's defaults; the request overrides both.

Look for it next to the material or the deck, or pasted in the chat. It
travels inside the deck zip. Examples: `../examples/profiles/umich.yaml`
(a University of Michigan course with placeholder details) and the blank
`../examples/profiles/template.yaml`.

## Fields

Every field is optional.

| field | meaning | default |
|---|---|---|
| `course` | course code, e.g. `BIOSTAT 602` | none |
| `title` | course title | none |
| `instructor` | name for the title slide | none |
| `footer` | the deck's `footer:` | `"<course>: <title>"` when both are set |
| `title_order` | title slide of a new deck: `title-first` (`# <lecture title>`, then `## <course line>`) or `course-first` (`# <course line>`, then `## <lecture title>`) | `title-first` |
| `theme` | `umich`, `classic`, `chalk`, or a theme made with `make_theme.py` | `umich` |
| `audience` | level and background, one or two sentences | first-year graduate students in the field |
| `minutes` | lecture length | 50 |
| `slide_count` | target number of slides (overrides `minutes`) | about one simple slide per minute (`authoring-guide.md` §1) |
| `languages` | code fence labels, in order: `[r]`, `[r, py]`, `[cpp, bash]`, `[]` for no code | those in the material, else none |
| `side_by_side` | with several languages: show the same example in each | `false` (first language only) |
| `output` | `console` (prompts `>` / `>>>`, output below each call) | `console` |
| `notation` | list of fixed symbols and spellings | none |
| `callouts` | which instructor callouts to write by default | `[note, ask, answer, pitfall]` |
| `avoid_terms` | words that must appear nowhere (prior terms, internal file names) | none |
| `rules` | extra course rules, one line each | none |

Notes:

- `languages` uses the fence labels of `syntax.md`. `side_by_side: true`
  means one slide per language, or two blocks on one slide when both are
  short; the numbers must agree, or the slide says why they differ (e.g.
  different random number generators).
- `callouts: []` writes none; the instructor notes are then the student
  notes. `timing` is added only on request.
- `avoid_terms` is case-insensitive. Check the `.md` for every term before
  the build (`grep -i`), including code comments and callouts.
- `rules` add to the authoring guide; they never switch a universal rule
  off unless they say so.

## Intake questions

In a chat, ask in **one** message at most four questions, each with a
default, and only what neither the request nor the profile answers. Put
them at the end of the outline message, which ends the turn; only when
audience, length or languages are open for a new deck do they get a turn
of their own before the outline. Pick from:

1. **Audience and level?** (default: first-year graduate students who know
   the prerequisites)
2. **Length?** minutes or slides (default: a 50-minute lecture, about 50
   simple slides)
3. **Code languages?** (default: those in the material; none for a theory
   lecture)
4. **Sections to include or skip?** (default: all of the material)
5. For a conversion: **faithful or reworked?** (default: faithful)

Then, on a first run without a profile, offer to save the answers:
"Save these as `slides_profile.yaml` for your next decks?" Write it only if
the instructor agrees, into `<work>`; it goes into the zip.

In a coding agent there is no intake: use the profile and the defaults, and
list the defaults you chose in the hand-over. The one exception is job C:
when the request does not say faithful or reworked, ask that one question
(and nothing else) before converting. A request to update or modernize the
code counts as reworked.
