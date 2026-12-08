# Smoke test on Claude.ai (Claude Opus 5.5), 2026-11-03

Prompt: `Use marp-um to build its smoke-test deck and tell me which engine tier ran.`

## Hand-over (as the agent wrote it)

It ran on engine tier 2. The deck was rendered by the marp-core copy that
ships with the skill, run with plain Node v22.23.4 inside marp-cli's page
template. Tier 1 was skipped because there is no marp-cli on PATH. Tier 2
produces the same HTML tier 1 would, so the slides are drawn at build time
rather than when the page is opened.

Download these two files:

- smoke.html: the slides. Open it in a browser; arrow keys move between
  slides and f goes full screen.
- smoke.zip: the slides, student notes, instructor notes, review page, the
  .md source, images and theme. Unzip it and open the folder in VS Code to
  edit, or bring the zip back to a chat for changes.

The build made 12 slides with the umich theme at 16:9. It passed every
check (deck, images, comments, math, tables, contrast) on the slides, both
notes editions and the review page.

Overflow and wrapped bullets are only an estimate. The estimate flagged
none, but nothing was measured. Headless Chrome is installed here, but it
hung trying to reach blocked Google hosts, including when I retried it
without the sandbox. Opening smoke_review.html in your own browser runs the
real measurement.

This deck has no slides with unverified code output.

## Notes

- Result: pass. Slides checked by screenshot; same rendering as a local
  build. Claude.ai's sandbox has Node v22, so tier 2 runs there.
- Went wrong: the run was slow, with retries, because headless Chrome hung
  on blocked network hosts while measuring overflow. Fixed after this run:
  `measure_slides.py` now turns off Chrome's background networking, makes
  every host name fail at once, times out after 60 s, and SKILL.md tells the
  agent never to retry a failed measurement.

## Rerun, 2026-11-04

Rerun with the skill zip whose `measure_slides.py` drives Chrome over its
DevTools pipe. The files in this folder are from this rerun. The agent's
reply:

> Engine tier 2 ran. Tier 1 was skipped because there's no marp CLI on
> PATH, so Node v22.23.4 rendered the slides at build time with the bundled
> Marp engine.
>
> Download these two files:
>
> - smoke.html (0.5 MB): the slides; open in a browser (arrow keys,
>   f = full screen).
> - smoke.zip (2.4 MB): the slides, student notes, instructor notes, review
>   page, the .md source, images and theme. Unzip and open the folder in VS
>   Code to edit; bring the zip back to a chat for changes.
>
> Built with engine tier 2 (Node rendered the slides at build time with the
> bundled Marp engine), 12 slides, theme umich, 16:9.
> Engine: tier 1 skipped: no marp-cli on PATH; tier 2: Node v22.23.4.
> Overflow and wraps: measured in google-chrome, none left.
> Unverified output: none.
> To review: open smoke_review.html from the zip, type a comment beside any
> slide, press Copy feedback, and paste the text here.
>
> All 26 build checks passed: math, tables, images, contrast, and no
> comments leaking into the slides. I built the skill's own smoke.md
> unchanged, from a copy outside the skill folder.

- Result: pass. The build measured overflow and wraps in the sandbox's
  Chrome for the first time on Claude.ai, with no retries.
