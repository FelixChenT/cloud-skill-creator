Built cpp-fisher.md: 50 slides, theme umich, 16:9 (the source is 4:3; 16:9 keeps code lines of up to about 100 characters at full size).

Paths are relative to the deck folder `cpp-fisher/`.

- `cpp-fisher.md`: the source; edit it, then rebuild
- `cpp-fisher.html`: the slides
- `cpp-fisher_notes.html`: student notes (fine to post)
- `cpp-fisher_notes_instructor.html`: instructor notes, with the quiz answers (not for students)
- `cpp-fisher_review.html`: review page; comment beside any slide, press Copy feedback, paste the text here
- `code/`: the 23 programs, `run_all.sh` and `outputs.txt`

Engine tier 2 (bundled Marp engine on Node v25.2.1: static slides, math and tables rendered and checked at build time); tier 1 skipped: marp-cli 4.3.1 (marp-core 4.3.0) found; tier 1 needs marp-cli 4.5.x with marp-core 4.4.x.

Overflow and bullet wraps: measured in Google Chrome (headless), none left.

Defaults I chose:

- **Reworked conversion.** The request asked to update the C++ to C++17, so the code is rewritten and errors in the source are corrected (listed below). Each section of the source's navigation bar gets a divider slide, and some slides gained short explanatory bullets.
- **Quiz slides** keep their blanks and `// prints ??` lines; the answers, checked by running the code, are in the `ask:`/`answer:` instructor callouts.
- **Dates.** The 2011 date on the title slide and the Problem Set #1 due date are left out.
- **Compiler command** on the slides: `c++ -std=c++17`.

Conversion: 43 PDF pages, 37 frames (the footer's `k / 37` counter), 50 slides.

- Text reveals merged into their last page: pages 11-13, 17-18, 27-28, 41-43.
- No figure builds and no figures to crop: the source is code, tables and math only.
- 7 section dividers added (slides 2, 10, 13, 20, 31, 38, 49).
- "(cont.)" splits so each slide fits: argConv (15-16), call by value/reference (17-18), Fisher's exact test (22-23, the p-value on its own slide), "Even faster" (32-33), the Point class (42-43), objectPointers (46-47).

C++17 update (all programs):

- `std::stoi`/`std::stod` instead of `atoi`/`atof` (argConv now prints "not a number" for `hello`).
- `std::vector` instead of `new[]`/`delete[]`: newFac.cpp is now facs.cpp, and `initLogFacs` returns the table.
- `std::make_unique` instead of `new`/`delete`.
- `const` member functions, `const&` parameters, member initializer lists, brace initialization.
- `'\n'` instead of `std::endl`.
- An argument-count check in every program that reads `argv`.

Every snippet was run; unverified output: none.

- `bash code/run_all.sh` compiles each program with `c++ -std=c++17 -Wall -Wextra -pedantic` (Apple clang 21, no warnings) and reruns every command on the slides; the output is in `code/outputs.txt`.
- A fresh rerun matches `code/outputs.txt` line for line except the `time` lines.
- Timings vary run to run: the `logFishersExactTest` run took 0.605 s (slide 32), 0.615 s (`outputs.txt`) and 0.585 s (rerun); the fast version 0.003-0.004 s. The slide states the ratio (about 200), not the seconds.
- R's `fisher.test()` gives the same p-value for every table.

Corrections to the source (reworked, so these are changed on the slides):

| slide | page | source as written | in the deck |
|---|---|---|---|
| 23 | 19 | box title "Fishers's Exact Test (2-sided)" | "Fisher's exact test (2-sided)" |
| 24 | 20 | calls `atoi` but includes only `<iostream>` (no `<cstdlib>`) | `#include <string>` with `std::stoi` |
| 24 | 20 | comment "sum over probability smaller than the cutoff", while the code adds `p <= pCutoff` | "sum over probabilities at most the cutoff" |
| 26 | 22 | `10! = 362880 // correct` (362880 is 9!) | 10! = 3628800; the run line is dropped, the slide shows 12 and 13, and a note records it |
| 27 | 23 | `Two-sided p-value is 0.023041` | `0.0230141` (the run; R gives 0.02301414) |
| 27 | 23 | "fac(190) > 1e308 - beyond double precision" | "beyond the range of a `double`" (range, not precision) |
| 29 | 25 | calls `atoi` without `<cstdlib>` | `std::stoi` from `<string>` |
| 29, 36 | 25, 31 | code prints two lines ("Two-sided log10-p-value is ..." then "Two-sided p-value is ..."), but page 26 shows the output as one line ("..., p-value is ...") | code prints the one line page 26 shows |
| 32 | 28 | `0:10.17 elapsed` vs `0:00.00 elapsed` | measured `time` output (0.605 s vs 0.003 s); ratio stated |
| 33 | 28 | "# of log calls ≤ 9n² - could be billions in the example above" | "about 1.6 × 10^8 in the example above" (161,560,000 counted; the bound 9n² is 9 × 10^8) |
| 33 | 28 | "# of logHypergeometricProbs calls" | `logHypergeometricProb` (the function's name) |
| 41 | 35 | `Point p(3,4)` without a semicolon | `Point p{3, 4};` |
| 44 | 37 | comment cut off at the page edge: "avoid the overhead of creating n..." | "passed by const reference (no copy)" |
| 48 | 40 | "Constructor is a special class for initializing a class object" | "a special function that initializes a class object" |
| 19 | 16 | "an 1GB object" | "a 1 GB object" |

Math: no corrections. The formulas on pages 19 and 24 (hypergeometric probability, two-sided p-value, log-scale p-value) check out and are retyped as written.

Retyped equations (check against the source page): slide 21 (page 18), slides 22-23 (page 19), slide 28 (page 24), slide 33 (page 28).

Warnings: none.
