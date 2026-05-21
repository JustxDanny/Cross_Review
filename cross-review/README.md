# cross-review — snapshot

Point-in-time copy (v1.0) of the `/cross-review` system. These are **snapshots for
versioning/backup** — the *live* files Claude Code loads are elsewhere:

| Repo copy | Live location (source of truth) |
|-----------|---------------------------------|
| `cross-review.md` | `~/.claude/commands/cross-review.md` |
| `prompts/*.md`    | `~/.claude/cross-review/prompts/` |
| `design.md`       | `~/projects/docs/cross-review-design.md` |

Edit the live files; re-snapshot here when cutting a new tag. Don't expect edits in
this folder to affect the running command.

## What it is

Z+ multi-agent code review: 4 agy reviewers (deep-solo + security/perf/quality) →
1 agy synthesis → Claude meta-review. Runs headless and **sequential** through
`../_bin/agy_run.py` (pywinpty ConPTY). See `design.md` for full rationale.
