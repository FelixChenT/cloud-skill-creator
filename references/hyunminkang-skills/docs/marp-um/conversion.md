# Converting existing slides

Give the agent a PDF of your old slides (whatever made it: PowerPoint,
Beamer, Keynote, Google Slides) or a `.pptx`, and say whether to keep the
content **faithful** or to **rework** it. In a chat, it then shows an
outline and a five-slide pilot before converting the rest
([Using the skill](usage.md#in-a-chat-claudeai-chatgpt)).

What to expect in the hand-over:

- **Page counts:** overlay pages of one slide are merged, e.g.
  "102 pages → 27 frames → 34 slides; merged reveals on pages 4-7, 12-15, ...".
- **Retyped equations:** every equation is retyped as LaTeX from the page
  image. Each slide holding one is listed with its source page, in the
  hand-over and at the top of the review page, so you can check them
  against your PDF.
- **Cropped figures:** figures are cut from the page images, with alt text
  written by the agent; photos, screenshots and pasted tables are taken
  from the PDF at their own resolution (`crop_figure.py --native`), so
  they are not blown up. Ask if you want a figure redrawn in code instead.
- **Two-column pages** become two-column slides (`<!-- _class: cols -->`,
  or `cols-span` when an intro line runs across both columns), not one
  long list or a table with empty headers.
- **Instructor notes, faithful:** only the flags of apparent source errors
  and the definitions of figure marks, unless you ask for more (answers to
  the slides' questions, explanations, questions for the class); the
  outline offers it.
- **Code** shown in the PDF is retyped and run like any other code; ask
  for an update ("modern C++17") and the new code is run too.
- **Box labels and symbols as printed:** in a faithful conversion a box
  keeps the source block's title exactly (`Proof`, not `Proof.`), a block
  continued on a "(cont.)" slide repeats only its label with "(cont.)",
  and bold or plain symbols stay as the source prints them.
- **Apparent errors in the source:** a faithful conversion keeps them
  exactly as written, flags each one in that slide's instructor note, and
  lists it in the hand-over (slide, source page, what looks wrong,
  suggested correction), so you decide. The hand-over lists every
  instructor note that says "kept as in the source", with its slide. A reworked conversion may correct
  them on the slides and lists every correction.

The rest of this page is the skill's own reference,
`references/conversion.md`: the rules the agent follows.

--8<-- "skills/marp-um/references/conversion.md:2:"
