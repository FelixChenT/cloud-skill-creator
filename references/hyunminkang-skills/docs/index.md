# Agent skills

Agent skills for teaching, by Hyun Min Kang.

- **Format:** each skill is a folder with a `SKILL.md` in the open Agent
  Skills format, plus the scripts, references and examples it uses.
- **Hosts:** the same folder works in Claude.ai, ChatGPT, Claude Code,
  Codex, Antigravity CLI and other agents that read Agent Skills;
  canvas-quizbank also works in Gemini.
- **Downloads:** upload-ready zips are in the repository's
  [`zip/`](https://github.com/hyunminkang/skills/tree/main/zip) folder.

## Skills

| skill | what it does | download |
|---|---|---|
| [canvas-quizbank](canvas-quizbank/index.md) | Turns class material into a Canvas quiz item bank: a QTI `.zip` with math, code, tables and figures, plus a YAML source and an answer-keyed review sheet. Items are verified by running their code. See the [worked example](canvas-quizbank/example-hwe.md) and [how to import](canvas-quizbank/import.md). | [Claude.ai, ChatGPT](https://github.com/hyunminkang/skills/raw/main/zip/claude/canvas-quizbank.zip) · [Gemini](https://github.com/hyunminkang/skills/raw/main/zip/gemini/canvas-quizbank.zip) |
| [marp-um](marp-um/index.md) | Writes, converts and revises Marp lecture slides as HTML, with student notes, instructor notes and a review page. Math, code and figures are built by the same bundled engine in Claude.ai, ChatGPT and coding agents (tested in coding agents; chat runs under way), and every code output comes from running the code. See the [themes](marp-um/themes.md) and the [examples](marp-um/examples.md): a topic prompt and three lecture PDFs, run in Claude Code and independently reviewed. | [Claude.ai, ChatGPT](https://github.com/hyunminkang/skills/raw/main/zip/claude/marp-um.zip) |

![Twelve slides of the marp-um smoke-test deck in the default UMich theme: a navy title slide, slides with a theorem box, display math, R, Python and C++ code with console output, a table, a histogram beside text, a scatter plot, a conversation, a dashed screenshot placeholder, a dense bullet list and a navy section divider.](marp-um/images/theme-umich.png)

*marp-um's smoke-test deck in the default theme.*

## Install

| where | what to do |
|---|---|
| Claude.ai | upload `zip/claude/<skill>.zip` at **Customize → Skills** (code execution on) |
| ChatGPT | upload `zip/claude/<skill>.zip` at [chatgpt.com/skills](https://chatgpt.com/skills) → **Add** |
| Gemini (canvas-quizbank only) | upload `zip/gemini/<skill>.zip` at **Customize → Skills → Create → Upload**, then use it in **Task** mode |
| Claude Code | put the folder `skills/<skill>/` in `~/.claude/skills/` |
| Codex, GitHub Copilot, Cursor and most other agents | put the folder `skills/<skill>/` in `~/.agents/skills/` |
| Antigravity CLI | put the folder `skills/<skill>/` in `~/.gemini/config/skills/` |

[Install a skill](install.md) has step-by-step instructions for each app
and agent.

## License

Apache License 2.0. Third-party components and attributions are listed in
the repository's
[NOTICE](https://github.com/hyunminkang/skills/blob/main/NOTICE) file.
