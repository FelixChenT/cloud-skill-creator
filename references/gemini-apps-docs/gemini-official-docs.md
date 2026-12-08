# Gemini Apps & Gemini Enterprise Official Skills Documentation Summary

Extracted via browser verification on 2026-12-08 directly from Google's official documentation pages (all collapsible sections and platform tabs expanded).

## Sources

1. **Write effective skills for Gemini Apps** — https://support.google.com/gemini/answer/17102773?hl=en
2. **Transfer skills from other platforms to Gemini Apps** — https://support.google.com/gemini/answer/18977944?hl=en
3. **Create & manage skills for Gemini Apps** — https://support.google.com/gemini/answer/17094296?hl=en
4. **Create and manage skills | Gemini Enterprise** — https://docs.cloud.google.com/gemini/enterprise/docs/skills (Last updated 2026-12-03 UTC)

---

## 1. Authoring Best Practices (Gemini Apps Help #17102773)

- **Three-stage progressive loading:**
  1. Check relevance using only `name` and `description`.
  2. Load full `SKILL.md` instructions when triggered.
  3. Open attached reference files (templates, style guides, spreadsheets) only when needed.
- **When to create vs. skip:**
  - Create when prompts are frequently repeated, output formatting/style is repeatedly corrected, or multi-step Connected Apps workflows (Gmail, Docs, Calendar) are repeated.
  - Skip for one-off tasks, tasks Gemini already performs well unguided, or rapidly changing procedures.
- **Think cheat sheets, not manuals:** Keep skills short, focused on a single job (composable with other skills), emphasizing quick instructions, formatting rules, and common mistakes.
- **Naming:**
  - Action-led or verb-led (`plan-meal-from-recipe` rather than `recipe-data`).
  - Avoid vague words (`helper`, `tools`, `data`).
  - Lowercase with hyphens separating words (`my-new-skill`).
- **Description:**
  - 1–2 sentences within 1,024 characters.
  - Start with a **third-person** capability statement (avoid `"I can help you"` or `"You can use this to"`).
  - Include specific trigger scenarios starting with `"Use when…"`.
- **Instructions:**
  - Generalize to the task type, not a single concrete instance.
  - Calibrate direction: high freedom for creative tasks, strict step-by-step instructions for accuracy/format-critical tasks.
  - Provide explicit output templates/formats.
  - Add a **Common mistakes** section for recurring pitfalls.
  - Use `[ ] Step 1: ...` progress checklists for multi-step workflows.
  - Explicitly instruct Gemini to **stop and ask** when required details are missing instead of guessing or silently omitting fields.

---

## 2. Hard Upload, Frontmatter & Runtime Constraints

### Consumer Gemini Apps (#18977944 & #17094296)

- **Package format & layout:**
  - Upload a standalone `SKILL.md`, a cleaned folder, or a `.zip` file (web app `gemini.google.com` only; mobile apps do not support upload/sharing).
  - **`.skill` files are NOT supported** — rename `.skill` to `.zip`, extract, and ensure `SKILL.md` is at the root folder.
  - One skill per upload.
  - Updating reference files requires re-uploading the entire skill package (or using web UI replace controls).
- **Frontmatter & body:**
  - Exact filename `SKILL.md` in the root folder.
  - `name`: valid kebab-case (unicode lowercase letters, numbers, hyphens), max **64 chars**.
  - `description`: max **1,024 chars**.
  - Body after closing `---` **must not be empty**.
- **Size & count limits:**
  - Total skill upload size: **< 100 MB**.
  - `SKILL.md` size: **< 10 MB**.
  - Max files: **100 files**.
- **Sandbox & script restrictions:**
  - Allowed script extensions: `.py`, `.sh`, `.ipynb`, `.js`.
  - **No internet access or external API calls** inside scripts (blocked at runtime; scripts cannot perform actions/requests on external websites).
- **Verbatim Supported File Extensions:**
  - Documents & text: `.docx`, `.pdf`, `.rtf`, `.tex`, `.log`, `.md`, `.rst`, `.txt`, `.markdown`, `.odt`
  - Spreadsheets & data tables: `.csv`, `.ods`, `.xlsx`
  - Presentations & slides: `.odp`, `.pptx`
  - Photos & images: `.jpg`, `.png`, `.svg`, `.gif`, `.heic`, `.ico`, `.jpeg`, `.tif`, `.webp`
  - Code & scripts: `.py`, `.sh`, `.ipynb`, `.js`
  - Web & UI files: `.css`, `.html`, `.htm`
  - Data & config: `.env`, `.json`, `.toml`, `.xml`, `.yaml`, `.yml`
- **Verbatim Unsupported File Extensions / Files to Remove:**
  - Legacy Microsoft Office: `.doc`, `.xls`, `.ppt`
  - Images: `.raw`
  - Audio & video files
  - Nested archives / compressed files (e.g., nested `.zip`)
  - Code & scripts: `.cs`, `.kt`, `.kts`, `.php`, `.r`, `.rb`, `.scala`, `.swift`, `.ts`
  - Web & UI: `.jsx`, `.tsx`
  - Data & config: `.sql`
  - Build/cache/hidden artifacts: `Makefile`, `__pycache__/`, `.pyc`, `.DS_Store`, suspicious binaries.

### Gemini Enterprise (Google Cloud Docs)

- **YAML Frontmatter & Body Limits:**
  - `name` (Required): 1–64 chars, strictly ASCII lowercase `a-z`, `0-9`, `-`, no leading/trailing `-`, no `--`, must match parent folder name if wrapped.
  - `description` (Required): 1–1,024 chars.
  - `license` (Optional): 1–1,024 chars (non-empty if present).
  - `metadata` (Optional): scalar string keys; values must be scalar strings or lists of scalar strings.
  - Markdown body: max **500,000 characters**.
- **ZIP Archive Limits:**
  - Exactly one `SKILL.md` at archive root or within a single top-level wrapper folder (up to 3 levels deep).
  - Max **100 MB compressed** AND max **100 MB uncompressed**.
  - Max **100 files**.
  - Max **10 levels** directory nesting depth from skill root.
  - No duplicate paths or `..` path traversal.
- **Runtime Limitations:**
  - **Python and Bash execution only** (`.js`/`.ipynb` not listed as executable runtimes).
  - Skills cannot be combined with custom agents in the same prompt.
  - Web editor creates single-file `SKILL.md` only; multi-file/script skills must be uploaded as `.zip`.
  - Skills work best with Canvas when single-file (`SKILL.md` only).
