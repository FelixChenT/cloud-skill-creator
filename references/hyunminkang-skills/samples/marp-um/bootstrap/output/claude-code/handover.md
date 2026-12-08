The deck is built. Files in the deck folder (`<deck folder>/`):

1. bootstrap-intro.html: the slides; open in a browser (arrow keys, f = full screen, o = overview).
2. bootstrap-intro_notes.html: student notes, fine to post.
3. bootstrap-intro_notes_instructor.html: the notes plus the instructor callouts (ask, answer, pitfall, note, background); not for students.
4. bootstrap-intro_review.html: every slide beside a comment box, with the overflow and math checks.
5. bootstrap-intro.md: the source; edit it by hand or ask me for changes.

Also there: images/ (two figures), make_figures.R (draws them with the slides' seeds), runs/session.R and runs/session.out (the R run behind every number on the slides).

Built with engine tier 2 (the bundled Marp engine run with Node; slides are fully rendered and checked at build time, the same HTML marp-cli 4.5 would give), 16 slides, theme umich. All checks passed; the review page measures no overflow and no math errors.
To review: open bootstrap-intro_review.html, comment on any slide, press Copy feedback, and paste the text here.

Defaults I chose (no profile was found; tell me to change any of them):

- Length: 16 slides for 20 minutes (title and summary included), with no section dividers.
- Audience: first-year PhD biostatistics students who know standard errors, quantiles and basic R.
- Code: R only, console style; every output was produced by R 4.5.2 (boot 1.3.32) and pasted as printed.
- Running example: one sample of n = 25 drawn from a lognormal (meanlog 1, sdlog 0.8) with seed 615, and its median. It is simulated, so the slides can compare the bootstrap with the true standard error and the true median.
- Content: the plug-in idea, the bootstrap standard error, a check against s/sqrt(n) for the mean, the percentile interval, the choice of B, the boot package, and one failure case worked out (the sample maximum) plus a short list of other cases. Left out: the basic and BCa intervals (named in one instructor note), the parametric bootstrap, and bootstrap tests.
- Theme umich, footer "The bootstrap: standard errors and intervals by resampling". No course code on the title slide because none was given.
- Callouts: ask, answer, pitfall and note on most slides, plus one background note (Efron 1979). No timing notes.

One result to know before you present: on this sample the bootstrap standard error of the median is 0.69, while the true value (from 2,000 new samples) is 0.55. The slides say this plainly and use it on slide 11: more resamples settle near 0.69, not 0.55, because B removes simulation noise and only n brings the estimate closer to the truth. If you would rather have the two numbers agree closely, I can switch to a larger n or another seed.

Unverified output: none. Retyped equations: none (new deck). Warnings left unfixed: none.
