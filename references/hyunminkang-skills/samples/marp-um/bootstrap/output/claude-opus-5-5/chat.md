# Test 2 (new deck) on Claude.ai (Claude Opus 5.5), 2026-11-03

Prompt: `Use marp-um to make a 20-minute lecture on the bootstrap for first-year PhD biostatistics students, with R code.`

## Turn 1: the agent (intake and outline in one message)

> I'll build a 20-minute Marp lecture on the bootstrap for first-year biostat
> PhD students, with runnable R code. Loading the slide skill first.
>
> R is installed here, so every output on the slides will be from real runs.
> Here is the outline for you to check before I write the pilot slides.
>
> **The Bootstrap: Standard Errors and Intervals by Resampling**: 20 slides,
> about 20 minutes, R only, UMich theme, 16:9
>
> Running example: the cd4 data from the boot package, which has CD4 counts
> for 20 HIV-positive patients at baseline and after one year of treatment.
> The statistic is the correlation between the two counts. In a trial run,
> r = 0.723, and its bootstrap distribution is skewed left because r cannot
> exceed 1. That skew is what makes the interval comparison worth showing.
>
> | # | Title | Key message | Carries |
> |---|---|---|---|
> | 1 | Title | | |
> | 2 | Section: The idea | | |
> | 3 | We know SE for the mean, not for most statistics | σ/√n is easy; median, ratio, correlation have no simple formula | math |
> | 4 | Running example: CD4 counts in 20 patients | Data and r = 0.723; how uncertain is it? | R + output |
> | 5 | With the population, we could just simulate | Repeat the study many times and read the spread; we can't, since F is unknown | |
> | 6 | Use the sample in place of the population | Draw from F̂ₙ, i.e. resample with replacement (the plug-in principle) | math |
> | 7 | A bootstrap sample repeats some values and drops others | Toy sample(x, replace = TRUE); each point is left out with probability (1−1/n)ⁿ ≈ 0.368 | R + output |
> | 8 | The bootstrap in four steps | Algorithm box, θ̂*_b, SE_boot formula | box, math |
> | 9 | Check it where we know the answer | Bootstrap SE of the baseline mean ≈ s/√n | R + output |
> | 10 | Resample patients, not single values | Bootstrap the correlation by resampling row indices, so pairs stay together | R + output |
> | 11 | The bootstrap correlations are skewed | Histogram of 2,000 r*, with the left skew | figure |
> | 12 | Section: Confidence intervals | | |
> | 13 | Percentile interval: read off the quantiles | Formula and the interval 0.49 to 0.86 | math, R |
> | 14 | The normal interval ignores the skew | Table comparing normal and percentile intervals; the normal one is shifted right | table |
> | 15 | boot() and boot.ci() do the bookkeeping | statistic(data, idx); percentile and BCa output | R + output |
> | 16 | A 95% interval is only approximately 95% | Simulation with exponential data and n = 20: percentile coverage ≈ 0.90 | R + output |
> | 17 | Section: Limits | | |
> | 18 | The bootstrap fails for the sample maximum | max* equals max(x) with probability ≈ 0.632, which puts a spike at θ̂ | R + figure |
> | 19 | Resample the independent unit | Clusters → resample patients; time series → blocks; B ≈ 1,000 for an SE, ≥ 2,000 for an interval | |
> | 20 | Summary | | |
>
> Left out, or in instructor notes only: bootstrap theory and consistency,
> basic and studentized intervals, the parametric bootstrap, bootstrap
> hypothesis tests, the jackknife, and the history (which goes in a
> background: note). The BCa interval gets one sentence on slide 15, with
> more detail in the notes.
>
> Instructor notes: every slide gets ask:, answer:, pitfall:, and timing:
> callouts.
>
> Two questions:
>
> 1. Course line for the title slide and footer. My default is
>    "Biostatistics: Statistical Inference". Tell me your actual course,
>    such as "BIOSTAT 602: …".
> 2. Does the outline work? Reply "go" and I'll write about five pilot
>    slides and send you the review page. Reply "just build it" to skip the
>    pilot and get the full deck.

## Turn 1: the instructor

> 1. default is fine. 2. yes, go ahead

## Turn 2: the agent (pilot stop)

> Going ahead with the pilot: about five slides from the outline (title, the
> algorithm box with display math, the correlation code with real output,
> the histogram, and the interval table), built into a review page for you.
>
> The pilot review page, bootstrap-intro_review.html, has five slides in the
> UMich theme: the title, the four-step algorithm with the SE formula, the
> correlation code, the histogram, and the interval table. All the R output
> comes from a real run (R 4.3.3, boot 1.3-30).
>
> The review page's own checks found no overflow, no math errors, no wrapped
> bullets and no unverified output. Each slide has instructor notes with
> ask, answer, pitfall and timing callouts.
>
> On the full run, two results affect slides I haven't written yet:
>
> - BCa barely differs from percentile on this data. The two intervals are
>   0.528 to 0.861 and 0.528 to 0.861, because its two adjustments nearly
>   cancel (z₀ = −0.035, a = 0.034). I plan to say so plainly on slide 15
>   rather than claim BCa fixes the skew here.
> - The percentile interval moves with the seed. My hand-coded run gives
>   0.510 to 0.853, while boot() with a different seed gives 0.528 to 0.861.
>   I'd use that on slide 19 to show why you need B ≥ 2,000 for an interval.
>
> To review, open the page, comment beside any slide, press Copy feedback,
> and paste the text here. Or reply "looks good", and I'll write the other 15
> slides in the same style and send you the finished deck.

## Turn 2: the instructor

> Looks good. go ahead

## Turn 3: the agent (hand-over)

> Writing the other 18 slides now, using the same session script so every
> number traces to one R run.
>
> Download these two files:
>
> 1. bootstrap-intro.html: the slides. Open it in a browser and use the
>    arrow keys; press f for full screen.
> 2. bootstrap-intro.zip: the slides, student notes, instructor notes,
>    review page, the .md source, images, the theme, and the R scripts
>    (runs/session.R, make_figures.R). Unzip it and open the folder in VS
>    Code to edit. To make changes, bring the zip back to a chat.
>
> The deck has 23 slides in the umich theme at 16:9, built with engine tier
> 2 (the bundled Marp engine running under Node).
>
> I checked for overflow and wrapped bullets by opening the review page in
> headless Chrome, and none are left. The build's own measurement step timed
> out in this sandbox, so I used the review page's in-browser check instead.
>
> To review, open bootstrap-intro_review.html from the zip, comment beside
> any slide, press Copy feedback, and paste the text here.
>
> - Output: all of it is from real R runs (R 4.3.3, boot 1.3-30). All 11
>   code blocks match runs/session.out line for line, and no slide is
>   unverified.
> - Timing: the per-slide timing notes add up to about 18.5 minutes, which
>   leaves a minute or two for questions.
> - Instructor notes: almost every slide has ask, answer, pitfall and timing
>   callouts. The student notes contain none of them.
> - Correction to my earlier message: I gave the BCa acceleration as
>   a = 0.034, but that was the jackknife estimate. boot.ci() estimates it by
>   regression, a = 0.017. With z₀ = −0.035, BCa reads off the 2.48% and
>   97.48% quantiles, which is why it matches the percentile interval. The
>   note on that slide has the right numbers.
> - Slides added since the outline: the boot() / boot.ci() slide became two
>   slides so the output fits. The sample-maximum slide is now two: one with
>   the code, and one with a two-panel figure contrasting the maxima of 2,000
>   new samples with the 2,000 bootstrap maxima.

## Notes

- Result: pass. Intake and outline were combined into one message (the
  request already gave audience, length and language), then a pilot stop
  with only the review page, then the full build. Independent review: no
  statistical errors; re-running runs/session.R reproduces runs/session.out
  byte for byte; no overflow or wrapped bullets when measured.
- Went wrong: the build's measuring timed out in the sandbox, and the agent
  measured another way instead of reporting an estimate (the instructions
  were inconsistent; unified after this run). The pilot message gave a
  wrong BCa acceleration (0.034), corrected in the hand-over, and that
  correction was copied into the deck's README (README now keeps final
  facts only).
