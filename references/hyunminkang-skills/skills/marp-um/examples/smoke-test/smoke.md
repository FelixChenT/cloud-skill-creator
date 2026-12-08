---
marp: true
theme: umich
paginate: true
math: mathjax
title: "marp-um smoke test"
author: "Hyun Min Kang"
footer: "marp-um smoke test: every feature on one deck"
---
<!-- _class: lead -->
<!-- _paginate: false -->

# marp-um smoke test

## Math, code, tables, figures and boxes

Check each numbered item against the slide that names it

<!-- note: This deck exercises every feature the skill uses. Nothing in any comment may appear in the slides HTML. -->

---

## 1. Text, inline math and a box

The sample mean $\bar X_n = \frac{1}{n}\sum_{i=1}^n X_i$ estimates $\mu$, and $a<b$ stays literal.

> **Theorem (Central Limit Theorem).** If $X_1,\dots,X_n$ are iid with mean $\mu$ and variance $\sigma^2 < \infty$, then
> $$\sqrt{n}\,(\bar X_n - \mu) \xrightarrow{d} N(0, \sigma^2).$$

- **Bold text** takes the heading color; *italic* stays body ink
- Subscripts in pairs, $x_{i} y_{i}$ and $X_1^*, \ldots, X_n^*$, stay math

<!-- ask: What does the theorem need beyond iid? -->
<!-- answer: A finite variance. -->

---

## 2. Display math: aligned rows and a matrix

$$
\begin{aligned}
\hat\beta &= (X^\top X)^{-1} X^\top y \\
\operatorname{Var}(\hat\beta) &= \sigma^2 (X^\top X)^{-1}
\end{aligned}
$$

$$
V = \begin{pmatrix} V_{11} & V_{12} \\ V_{12}^{\top} & V_{22} \end{pmatrix},
\qquad \mathcal{X}_i = \{x : g(x) \in A_i\}
$$

<!-- pitfall: The two rows of each environment must stay on separate lines; a lost `\\` merges them. -->

---

## 3. R code with console output

```r
set.seed(615)
x <- rexp(40)                                   # one sample, n = 40
boot <- replicate(2000, mean(sample(x, replace = TRUE)))
```

```r
> round(mean(x), 3)
[1] 1.239
> quantile(boot, c(0.025, 0.975))
     2.5%     97.5% 
0.8761971 1.6909138 
```

---

## 4. Python and C++ with a shell

```py
>>> import statistics as st
>>> st.mean([2, 4, 4, 5]), st.median([2, 4, 4, 5])
(3.75, 4.0)
>>> st.stdev([2, 4, 4, 5])
1.2583057392117916
```

```cpp
std::vector<double> x{1.5, 2.0, 4.5};
double sum = 0.0;
for (double v : x) sum += v;         // range-based for (C++11)
std::cout << "mean = " << sum / x.size() << "\n";
```

```bash
$ g++ -std=c++17 mean.cpp -o mean && ./mean
mean = 2.66667
```

---

## 5. A table

| method | cost per $\lambda$ | reuse across $\lambda$ |
|---|---|---|
| Cholesky of $X^\top X + \lambda I$ | $O(p^3)$ | none |
| one SVD of $X$ | $O(p^2)$ | full |
| one eigendecomposition of $X^\top X$ | $O(p^2)$ | full |

Header row, striped rows, and math inside cells

---

![bg right:42% fit Histogram of 2,000 bootstrap sample means, centred near the sample mean 1.239](images/bootstrap_means.png)

## 6. A figure beside the text

- Syntax: `![bg right:42% fit](x.png)`
- 2,000 bootstrap means of one sample of 40
- The navy line marks the sample mean, 1.239
- The text column narrows to make room

---

## 7. A sized figure in the flow

![w:760 Scatter plot of 60 points with the true mean line 2 + 0.5x](images/sample_scatter.png)

The navy dots are the data; the amber line is the true mean $2 + 0.5x$

---

<!-- _class: chat -->

## 8. A conversation slide

> **You:** Write a function that returns the bootstrap standard error of the mean.

> **Assistant:** Here is one way: resample with `sample(x, replace = TRUE)` and take `sd()` of the means.

> **You:** Now make it reproducible with a seed argument.

---

<!-- _class: slot -->

## 9. A screenshot placeholder

> **Screenshot to capture:** the Gradescope leaderboard after the first submission, cropped to the top ten rows.

The dashed box is a reminder to the author, replaced by the real image later.

---

## 10. A dense slide

- One key message per slide is the rule; this slide checks how dense text fits
- Body text is 27px with a line height of 1.45
- Lists keep their spacing tight: about nine bullets fit under a title
- Inline `code` sits on a light background
- Links such as [the Marp documentation](https://marp.app/) use the link color
- A footnote-sized remark goes in the instructor notes, not on the slide
- The page number and footer sit below the content
- Long code lines over about 100 characters make Marp shrink the whole block

---

<!-- _class: lead -->

## Section divider

A lead slide marks the start of a section

<!-- timing: About 10 seconds. -->

<!-- Author-only comment: reaches no output. -->
