# Test 3 variant (602 faithful conversion) on Claude.ai (Claude Opus 5.5), 2026-11-03

Prompt (with the 602 PDF attached): `Convert the attached lecture into /marp-um slides. Keep the content faithful.`

Run with the skill zip that has the chat gate at the top of SKILL.md.

## Summary of the turns (the instructor's paste, condensed)

1. **Outline stop.** After reading all 102 pages: 102 pages = 27 Beamer
   frames, 20 text reveals merged; a 27-row outline with page ranges and
   content; equations retyped with source-page tags; boxes for Beamer
   blocks; 16:9 with likely '(cont.)' splits named in advance; six apparent
   source slips listed up front (pages 8, 39, 43, 49, 89, 95), kept as
   printed and flagged; 'no slides, captions or explanations will be
   added'; three questions with defaults (title slide name and date,
   footer, instructor-note content). Ended the turn.
2. **Instructor:** "Yes, 2. Yes, 3. Keep it faithful to the original."
3. **Pilot stop.** Six slides on one review page (title, the Binomial proof,
   the first h(x) plot, the indicator-function solution, Exercise 6.1 split
   in two). The build's overflow measurement timed out, so the agent
   checked screenshots itself. Listed visible differences (bold serif
   vectors, conditioning-bar spacing, title layout) and one new flag
   (page 100: sigma^2 switches to theta). Ended the turn.
4. **Instructor (via Copy feedback):** "Slide 3 (Example of h(x) when
   theta = 5, n = 1): Make the image to fit."
5. **Full build and hand-over** in the template shape: 30 slides, tier 2,
   umich, 16:9; overflow measured by running the review page's measurement
   in a headless browser itself (the build's own measurement timed out
   again); found and split a 90 px overflow (slide 11); resized the three
   plots to one size; page map 102 pages -> 27 frames -> 30 slides with the
   three '(cont.)' splits named; a table of 7 source slips kept as written
   (slide, page, as printed, suggested); retyped equations listed on the
   review page.

## Notes

- Result: the chat flow worked exactly as designed, including the review
  page's Copy feedback round trip.
- Went wrong: build_deck's built-in overflow measurement timed out in the
  sandbox in both the pilot and the final build (with the quieter Chrome
  launch and the 60 s limit); the agent measured another way each time.

## Sandbox facts seen in the run's tool calls

- The skill was copied to a synced skills folder under `/root/.claude/skills/`;
  the agent worked in `/home/claude/`, read the attachment from
  `/mnt/user-data/attachments/`, and wrote the downloads to
  `/mnt/user-data/outputs/` (a link to `/mnt/attach/outputs`), then shared
  both files.
- Tools present: python3, pdftoppm, google-chrome (`/usr/bin/google-chrome`),
  node 22 (`/opt/node22/bin/node`), Pillow 12.3, ImageMagick. No R in this
  sandbox (the bootstrap run's sandbox had R 4.3.3).
- The agent runs as root, so Chrome needs `--no-sandbox`.
- `extract_pdf.py`: 102 pages, 27 frames from the footer counter, the
  xdvipdfmx /PageLabels correctly rejected, 102 page images.
- `crop_figure.py --pdf ... --dpi 300` gave three identical 1376 x 868 crops.
- `package_deck.py` printed the exact `Unverified output: none.` line.
