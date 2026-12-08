# Rejected patterns

Slides that reviewers sent back, each with the fix. The rules are in
`../references/authoring-guide.md`; the section number is given with each.

## Two messages on one slide (§1)

Rejected:

```markdown
## Bootstrap and its failure modes

- Resample the data with replacement, B times, and recompute the statistic each time
- The spread of the B statistics estimates the standard error of the original statistic
- It fails for the sample maximum, for heavy tails, and for dependent data unless blocks are used
```

Accepted: two slides, one-line bullets, the failure cases on their own slide.

```markdown
## Resampling estimates the spread

- Draw $n$ values from the data, with replacement
- Recompute the statistic; repeat $B$ times
- The standard deviation of the $B$ values estimates the standard error

---

## When the bootstrap fails

- The sample maximum
- Heavy tails
- Dependent data (resample blocks instead)
```

## Extras on the slide (§1)

Rejected:

```markdown
- Efron introduced the bootstrap in 1979 (Annals of Statistics), building on the jackknife
```

Accepted: the history goes to the instructor notes.

```markdown
<!-- background: Efron (1979, Annals of Statistics) introduced the bootstrap, building on the jackknife. -->
```

## Jargon before the example (§2)

Rejected:

```markdown
## Plug-in principle

> **Definition.** The bootstrap replaces $F$ by $\hat F_n$ in the functional $\theta = T(F)$.
```

Accepted: the concrete case first, then the name.

```markdown
## Use the sample in place of the population

- We want the spread of $\bar X_n$ over new samples, but we have one sample
- Treat the sample as the population: draw new samples from it
- This swap of $F$ for the empirical distribution $\hat F_n$ is the **plug-in principle**
```

## A forward reference (§2)

Rejected:

```markdown
- Gradient descent is slow here because the Hessian is ill-conditioned (lecture 9)
```

Accepted: explained with what was taught (slopes and steps).

```markdown
- The slope is steep across the valley and flat along it
- A step that is safe across the valley barely moves along it
```

## A "why" slide that re-plots the symptom (§2)

Rejected: a second plot of the zig-zag path titled "Why it zig-zags".

Accepted: the cause, stated so the audience can check it on the numbers.

```markdown
## Why progress is slow

- Each step follows the slope, which points mostly across the valley
- Across: steep, so the step must be small; along: flat, so a small step barely moves
- Check it on the run: the table lists each step's part across and along the valley
```

## Constants in a definition (§3)

Rejected:

```markdown
> **Definition.** The estimate is $\hat\theta = \frac{1}{5}\sum_{j=1}^{5} f(X_j)$.
```

Accepted: symbols in the definition, the value beside the computed number.

```markdown
> **Definition.** The estimate is $\hat\theta = \frac{1}{t}\sum_{j=1}^{t} f(X_j)$.

With $t = 5$ draws, $\hat\theta = 0.412$.
```

## Undefined marks in a figure (§4)

Rejected:

```markdown
![bg right:40% fit](images/bootstrap_means.png)

## Bootstrap distribution

- 2,000 bootstrap means
```

Accepted: every mark defined in words, alt text, `fit` so the plot is whole.

```markdown
![bg right:40% fit Histogram of 2,000 bootstrap means centred near 1.24](images/bootstrap_means.png)

## The bootstrap means are spread around the sample mean

- Bars: 2,000 bootstrap means of one sample of 40
- The navy line marks the sample mean, 1.239
```

## A figure cropped by `cover` (§4)

Rejected: `![bg right:40%](images/qq.png)`: Marp's default `cover` cuts off the
axes.

Accepted: `![bg right:40% fit QQ plot of the residuals against normal quantiles](images/qq.png)`.

## Output as comments (§5)

Rejected:

```r
mean(x)
#> [1] 1.239
quantile(boot, c(0.025, 0.975))
#>      2.5%     97.5%
#> 0.8761971 1.6909138
```

Accepted: console style, prompts in the block, output as the console prints it.

```r
> mean(x)
[1] 1.239
> quantile(boot, c(0.025, 0.975))
     2.5%     97.5% 
0.8761971 1.6909138 
```

## Invented or translated output (§5)

Rejected: R code on the slide with output produced by running a Python
translation of it, or typed from memory.

Accepted: the R output from an R run; without R, a marker and a placeholder.

````markdown
<!-- unverified: no R in this sandbox -->
```text
[output: run snippets/slide-07.R]
```
````

## A long code line (§5)

Rejected (Marp shrinks the whole block to fit this line):

```r
boot <- replicate(2000, mean(sample(x, size = length(x), replace = TRUE)), simplify = TRUE)  # bootstrap means
```

Accepted:

```r
boot <- replicate(2000, mean(sample(x, replace = TRUE)))   # 2,000 bootstrap means
```

## Homework code in a preview (§5)

Rejected: a slide previewing homework 4 that shows the body of the graded
`myFFT()` function.

Accepted: the problem, the recurrence, a hand trace for $n = 4$, and the
library's answer to compare against.

```markdown
## Homework 4 preview: the FFT

- Split the coefficients into even and odd positions
- $A(\omega^k) = E(\omega^{2k}) + \omega^k O(\omega^{2k})$
- By hand for $n = 4$: two transforms of size 2, then one combine step
- Check against `fft()` in R or `numpy.fft.fft` in Python
```

## Prior offerings and internal names (§6)

Rejected:

```markdown
- Unlike last year's version, this homework uses sparse matrices (see hw6_plan.md)
```

Accepted:

```markdown
- This homework uses sparse matrices: most entries are zero
```
