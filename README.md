# With_Gemini — Brain/Muscle Projects

Use this folder when you want Claude to delegate execution to **agy** (Google Antigravity CLI). Folder name kept for muscle memory; the underlying tool changed from gemini-cli to `agy` on 2026-05-20.

## When to use this folder

- Bulk SSH operations across many servers
- Image generation/processing (via Imagen 3)
- Large boilerplate generation (20+ similar files)
- Heavy text transforms on massive files
- When hitting Claude session limits

## Workflow

1. Start a Claude Code session in the project folder
2. Claude writes `AGY.md` with exact task spec
3. Run (Daniel's terminal): `agy --dangerously-skip-permissions -p "$(cat AGY.md)"`
   Or (Claude orchestration via Bash tool): `python ~/projects/With_Gemini/_bin/agy_run.py --timeout 900 --prompt "$(cat AGY.md)"` (pywinpty ConPTY — agy no-ops headless without it)
4. Agy drops output into `agy-out/`
5. Claude reviews output and iterates

## New project

Copy `_template/` to your new project name.

## Repository layout

```
With_Gemini/
  CLAUDE.md            delegation rules (brain/muscle), invocation, image-gen, troubleshooting
  README.md            this file
  _bin/agy_run.py      pywinpty ConPTY launcher — runs agy headless from a console-less subprocess
  _template/           copy to start a new delegation project (AGY.md spec + tasks/ + agy-out/)
  cross-review/        v1.0 snapshot of the /cross-review system (live copies live in ~/.claude)
```

`.claude/reviews/` (per-run review artifacts) and `agy-out/` contents are gitignored.

## Reference

Full delegation rules, image-gen patterns, and troubleshooting in `CLAUDE.md` in this folder.
