# Course profiles

A profile is a short file, `slides_profile.yaml`, that holds what stays
the same across a course's decks: the audience, the code languages, the
notation, words to avoid. With one, you don't repeat these in every
request.

- **You don't write it.** On your first new deck in a chat, the agent asks
  a few intake questions and then offers to save your answers as
  `slides_profile.yaml`. Say yes, and it goes into the deck zip.
- **Next time, give it back:** attach `slides_profile.yaml` (or paste it)
  with your request. When you bring back a deck zip for changes, the
  profile is already inside.
- **In a coding agent**, keep it next to your material or your decks; the
  agent looks for it there.
- **To change it**, ask the agent ("add `cpp` to my profile's
  languages"), or edit the file in any text editor.

The profile overrides the skill's defaults, and your request overrides the
profile. The rest of this page is the skill's own reference,
`references/profile.md`, which the agent reads, followed by a template and
examples.

--8<-- "skills/marp-um/references/profile.md:2:"

## Template

```yaml
--8<-- "skills/marp-um/examples/profiles/template.yaml"
```

## A worked example: a University of Michigan course

The course details are placeholders. It shows R and Python side by side,
console-style output and `title_order: course-first` (the course line as
the big line on a new deck's title slide).

```yaml
--8<-- "skills/marp-um/examples/profiles/umich.yaml"
```

## Sketches for other kinds of course

What the intake might settle for a few typical courses. The skill writes
the file for you from your answers; these only show the range.

A theory course, math and no code:

```yaml
course: BIOSTAT 602
audience: >
  First-year PhD students in biostatistics who have had probability at the
  level of Casella and Berger, chapters 1-5.
minutes: 80
languages: []
notation:
  - "theta for the parameter; T(X) for a statistic"
callouts: [note, ask, answer, pitfall]
```

A programming course in C++ with the shell:

```yaml
course: EECS 280
theme: classic
audience: >
  Second-year undergraduates who know one programming language.
languages: [cpp, bash]
rules:
  - "C++17; compile every example with g++ -std=c++17 -Wall"
```

A genetics course converted from old PDF slides, R only:

```yaml
course: BIOSTAT 666
languages: [r]
avoid_terms:
  - "2017"             # the old slides' year, wherever it appears
rules:
  - "keep the original order and content of converted lectures"
```
