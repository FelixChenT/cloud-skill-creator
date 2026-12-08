Built hardy-weinberg.md: 36 slides, theme umich, 16:9.

Paths are relative to the deck folder.

- `hardy-weinberg.md`: the source; edit it, then rebuild
- `hardy-weinberg.html`: the slides (arrow keys, `f` full screen, `o` overview)
- `hardy-weinberg_notes.html`: student notes (fine to post)
- `hardy-weinberg_notes_instructor.html`: instructor notes (not for students)
- `hardy-weinberg_review.html`: review page; comment beside any slide, press Copy feedback, paste the text here

Engine tier 2; tier 1 skipped: marp-cli 4.3.1 (marp-core 4.3.0) found; tier 1 needs marp-cli 4.5.x with marp-core 4.4.x; tier 2 ran under Node v25.2.1.

Overflow and bullet wraps: measured in Google Chrome (headless). No slide overflows. Eight bullets wrap, all because of the source's own wording (listed below).

Defaults I chose: faithful conversion (as asked); theme umich (no `slides_profile.yaml`); footer "Biostatistics 666: Hardy Weinberg Equilibrium"; title slide as in the source: "Hardy Weinberg Equilibrium" big, "Biostatistics 666" small.

Unverified output: none (the deck has no code).

Pages to slides: 36 pages became 36 slides, one per page, in the source order. The PDF has no frame or build signal, so no reveals were merged.

Retyped equations: slide 9 (page 9), 11 (page 11), 12 (page 12), 13 (page 13), 14 (page 14), 17 (page 17), 18 (page 18), 24 (page 24), 25 (page 25), 26 (page 26), 27 (page 27), 32 (page 32).

Apparent source errors, kept as written (faithful). Each one is also in that slide's instructor note.

- slide 12 (page 12): the AB and BB offspring cells read $\tfrac{1}{2} P_{AB}^2$ and $\tfrac{1}{4} P_{AB}^2$ (capital P); suggest lowercase $p_{AB}^2$, as in the other cells.
- slide 17 (page 17): "Expected frequency is $Np_A^2$" (and $2Np_Ap_B$, $Np_B^2$) gives expected counts, while "Frequency" just above means a proportion; suggest "Expected count is $Np_A^2$".
- slide 21 (page 21): the Tokyo sample reads "(JAT)"; suggest JPT, the HapMap label (please check).
- slide 24 (page 24): the conditioning count reads $n_a$ (lowercase), three times; suggest $n_A$, as on slides 25-27.
- slide 27 (page 27): the title reads $P(N_{AB} = n_{AB} \mid N, n_{AB})$; suggest $P(N_{AB} = n_{AB} \mid N, n_A)$, the conditioning used in the equations.
- slide 27 (page 27): the last factor of the first two lines reads $n_A!\,n_B!/2N$; suggest $n_A!\,n_B!/(2N)!$, as on slide 26. With that reading the recursion's final line is right (checked in R for $N = 100$, $n_A = 21$, $n_{AB} = 15$: both sides give 3.617647).

Slides kept as in the source although they break the one-line-bullet rule (the wording is the source's):

- slide 1: "If you haven't done so yet, please mark times when you are available at:" (one line in the source, two at this theme's text size)
- slide 15: the cystic fibrosis question and its two sub-bullets (two lines each in the source too)
- slide 16: "A common first step in any genetic study ..." (two lines in the source too)
- slide 35: the second and third bullets (two lines in the source too)
- slide 36: the Wigginton et al. reference (two lines in the source too)

Layout changes (no wording changed):

- Two-line titles are on one line; slide 25's long title still takes two lines, as in the source.
- Slide 12: the source's spanning "Offspring" header became "Offspring AA / AB / BB" column headers.
- Slide 17: the two columns of bullets are a two-column table with the bullets' wording in the cells and an empty header row.
- Slide 24: the formula is split over two lines to fit (one line in the source).
- The HapMap banner that pages 20-22 repeat in the corner appears once, on slide 19.
- Slides 30 and 31 (tables from Wigginton et al. 2005) are cropped images with alt text.
- Figures carry no added captions. What the marks mean (slides 3, 4, 28, 29, 33, 34) is in the instructor notes; on slide 29 the legend is part of the figure, as in the source.

Instructor notes I added: answers to the questions the source asks (slides 14, 15, 16) and the blank cells of slides 11-12, each marked as added in the conversion; on slide 28, the bar colours are not explained in the source, and an R check with $N = 108$ shows the red bars are not exactly the configurations the exact test sums.

Packaged copies: `hardy-weinberg.zip` (everything, ready for VS Code or a later chat) and `hardy-weinberg.html` (the slides) are in the output folder.
