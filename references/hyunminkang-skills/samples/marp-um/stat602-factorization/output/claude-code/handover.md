Built factorization-theorem.md: 34 slides, theme umich, 4:3 (the source is 4:3 and its three plots fill the page; 16:9 would shrink them).
- factorization-theorem.md: the source; edit it, then rebuild
- factorization-theorem.html: the slides
- factorization-theorem_notes.html: student notes (fine to post)
- factorization-theorem_notes_instructor.html: instructor notes (not for students)
- factorization-theorem_review.html: review page; comment beside any slide, press
  Copy feedback, paste the text here
Engine tier 2; tier 1 skipped: marp-cli 4.3.1 (marp-core 4.3.0) found; tier 1 needs marp-cli 4.5.x with marp-core 4.4.x.
Overflow and bullet wraps: measured in Google Chrome (headless), no overflow; 6 bullets wrap, all kept (below).
Defaults I chose: faithful conversion (the request says "Keep the content faithful"); footer "Biostatistics 602 - Lecture 02"; title slide keeps the source's name and date (January 15th, 2013); no course profile, so no terms removed.
Unverified output: none (the deck has no code).
Retyped equations: slide 3 (page 7), slide 4 (page 8), slides 5-6 (page 14), slide 7 (page 20), slides 8-9 (page 29), slide 10 (page 34), slide 11 (page 39), slides 12-13 (page 43), slide 14 (page 44), slide 15 (page 46), slide 16 (page 49), slides 17-19 (pages 50-52, titles only), slides 20-21 (page 58), slides 22-23 (page 65), slide 24 (page 69), slide 25 (page 74), slide 26 (page 79), slides 27-28 (page 84), slide 29 (page 89), slide 30 (page 92), slide 31 (page 95), slides 32-33 (page 100), slide 34 (page 102).
Apparent source errors, kept as written (faithful):
- slide 4 (page 8): "Let $f_{\mathbf X}(\mathbf x \mid \theta)$ is a joint pdf or pmf of $X$"; suggest "Let $f_{\mathbf X}(\mathbf x \mid \theta)$ be the joint pdf or pmf of $\mathbf X$".
- slide 6 (page 14): "By theorem 6.2.2. $T(\mathbf X)$ is ..." (period); suggest "By theorem 6.2.2, $T(\mathbf X)$ is ...".
- slide 7 (page 20): "There exists function $g(t \mid \theta)$ and $h(\mathbf x)$"; suggest "There exist functions".
- slide 11 (page 39): second line's right-hand denominator sums over $A_{\mathbf y \in T(\mathbf x)}$; suggest $\sum_{\mathbf y \in A_{T(\mathbf x)}} h(\mathbf y)$.
- slide 11 (page 39): last line's sum $\sum_{A_{T(\mathbf x)}} h(\mathbf y)$ has no index (shorthand); suggest $\sum_{\mathbf y \in A_{T(\mathbf x)}} h(\mathbf y)$, as in the lines above.
- slide 13 (page 43): $g(t \mid \mu) = \Pr(T(\mathbf X) = t \mid \mu) = \exp(-n(t-\mu)^2/(2\sigma^2))$; $\overline X$ is continuous, so that probability is 0 and the exponential is not its density; suggest $g(t \mid \mu) = \exp(-n(t-\mu)^2/(2\sigma^2))$ without the $\Pr$ term.
- slide 16 (page 49): $g(t \mid \theta) = \Pr(T(\mathbf x) = t \mid \theta) = \Pr(\max_i x_i = t \mid \theta) = \theta^{-n}$ for $t \le \theta$; the pmf of $\max_i X_i$ is $(t^n - (t-1)^n)/\theta^n$, and the statistic inside $\Pr$ should be $T(\mathbf X)$; suggest $g(t \mid \theta) = \theta^{-n}$ for $t \le \theta$, 0 otherwise, without the $\Pr$ terms (slides 20-21 give it as $\theta^{-n} I_{\mathbb N_\theta}(t)$).
- slide 26 (page 79): $\mathbf T(\mathbf X) = (T_1(\mathbf x), T_2(\mathbf x))$ mixes $\mathbf X$ and $\mathbf x$; suggest $(T_1(\mathbf X), T_2(\mathbf X))$.
- slide 29 (page 89): $I(\min_i x_i > \theta \wedge \max_i < \theta + 1)$; suggest $\max_i x_i < \theta + 1$.
- slide 31 (page 95): "is a sufficient statistics for $\theta$"; suggest "statistic".
- slide 33 (page 100): $g(t \mid \theta)$ and $f_X(x \mid \theta) = g(T(x) \mid \theta) h(x)$, while the parameter is $\sigma^2$; suggest $g(t \mid \sigma^2)$ and $f_X(x \mid \sigma^2) = g(T(x) \mid \sigma^2) h(x)$.
Each one also has an instructor note on its slide.

Pages to slides: 102 pages became 27 frames and then 34 slides.

- Merged text reveals (shown in their final state): pages 2-6, 9-14, 15-20, 21-29, 30-34, 35-39, 40-43, 45-46, 47-49, 53-58, 59-65, 66-69, 70-74, 75-79, 80-84, 85-89, 90-92, 93-95, 96-100 and 101-102.
- Single pages: 1, 7, 8, 44, 50, 51 and 52. Pages 50-52 show the same plot with marks added, so each is its own image slide, cropped with the same box.
- Seven frames do not fit on one 4:3 slide and continue on a "(cont.)" slide: page 14 (slides 5-6), page 29 (8-9), page 43 (12-13), page 58 (20-21), page 65 (22-23), page 84 (27-28) and page 100 (32-33). The continuation slide repeats the source title with "(cont.)"; the source's own "(cont'd)" titles (pages 34, 39) are kept as written.
- No slides were added. The source's navigation-bar sections (Recap, Factorization Theorem, Summary) are named in the instructor notes of slides 2, 7 and 34.
- The figure slides (17-19) show only the source's title and plot; what each mark means (blue circles h(x), red triangles g(x), purple stars f(x)) is in their instructor notes.

Slides kept as in the source: the titles of slides 5, 6, 12, 13, 21 and 27-29 run to two lines, and these bullets wrap to two lines, because the source wording is kept: slide 10 ("Assume that the factorization ... exists."), slide 14 ("... are iid observations uniformly drawn from ..."), slide 16 ("Thus, by the factorization theorem, ..."), slide 22 ("The problem is to use the Factorization Theorem ..."), slide 23 ("Propose ... as sufficient statistic for ...") and slide 30 ("Define order statistics ... as an ordered permutation of x").

Warnings: none left.
