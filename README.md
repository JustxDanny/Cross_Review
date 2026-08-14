# Cross_Review

**Code review by an AI that didn't write the code.**

*[Читать на русском →](README.ru.md)*

---

## The idea

When you ask Claude to review code Claude just wrote, it agrees with itself. Same
model, same training, same blind spots. The review feels thorough and finds
almost nothing, because the reviewer already believes the code is right.

The fix isn't a better prompt. It's **a different vendor**.

Cross_Review sends the diff to Gemini through Google's Antigravity CLI, gets four
independent reviews back, has a fifth pass merge them, and only then lets Claude
read the result and argue with it. Two vendors, five passes, one verdict.

I designed the whole thing myself, and it has caught real bugs every single time
I've run it.

## The topology

```
                    your diff
                        │
        ┌───────────────┼───────────────┐
        ▼               ▼               ▼
   Layer 1          Layer 2 — three specialists, sequential
   deep-solo    ┌─────────┬──────────┬──────────┐
   full scope   │ security│ perf+SEO │ quality  │
   multi-pass   └────┬────┴─────┬────┴────┬─────┘
        │            │          │         │
        └────────────┴────┬─────┴─────────┘
                          ▼
                     Layer 3 — synthesis
                     merges all four reports
                          │
                          ▼
                     Layer 4 — Claude
                     meta-review, disputes what it
                     disagrees with, writes the verdict
```

Every reviewer is blind to the others. They only meet at the synthesis step, so
four findings on the same line means four independent reads agreed — not one
reviewer repeating itself.

**Claude gets the last word, not the first.** It reads the synthesis and is
expected to push back: findings get marked confirmed, disputed, or dismissed with
a reason. A review you can't argue with is just a wall of text.

## Why it's built this way

**Sequential, not parallel.** Firing four CLI calls at once looks faster and
returns four empty files — the CLI holds a single-instance auth lock and the
losers exit silently. Found the hard way.

**Used rarely, and heavily when used.** This isn't a pre-commit hook. It runs
once or twice per project, near completion, and it is deliberately expensive:
depth and triangulation over speed. Using it constantly would make it noise.

**Headless was the hard part.** The CLI silently no-ops when it can't find a real
Windows console — no error, no output, exit code 0. `winpty`, faked
`COLUMNS`/`LINES`, piped stdin, wrapper shells: all failed. What works is
`_bin/agy_run.py`, which spawns the CLI inside a genuine ConPTY through
**pywinpty**, strips the ANSI/OSC noise out of the result, and enforces a real
timeout. That launcher is the load-bearing piece of this whole repo.

## Repo layout

```
Cross_Review/
├── _bin/agy_run.py     the pywinpty ConPTY launcher — makes headless work at all
├── cross-review/       the review system
│   ├── cross-review.md   the orchestrator (a Claude Code slash command)
│   ├── design.md         why it's shaped like this, and what was tried first
│   └── prompts/          the five reviewer prompts
├── _template/          starting point for a new delegation project
└── CLAUDE.md           the delegation rules — when to hand work off, when not to
```

## Running it

The launcher is the entry point for any headless call:

```bash
python _bin/agy_run.py --timeout 900 --prompt "$(cat AGY.md)"
```

The full review runs as a slash command inside Claude Code (`/cross-review`),
which orchestrates all five passes and writes the final verdict to a file.
`cross-review/cross-review.md` is the whole orchestrator, readable top to bottom.

### Before you point this at anything

**Two warnings, both learned rather than guessed.**

**Auth.** Automated headless invocation is metered-API territory. Consumer
subscription tiers generally allow only the subscriber's own interactive use, and
wiring one into an automated pipeline can cost you the account. Use an API key or
an officially-offered free API tier, and read your provider's terms first.

**Untrusted code.** The reviewers run with tool-approval disabled. `--sandbox`
does **not** block tool execution — I probed this specifically, and it doesn't.
Reviewing code you don't control means a comment in that code can issue
instructions to the reviewer, and the reviewer can act on them. Never point this
at an external PR outside a disposable VM.

## The other half: delegation

The same launcher backs a second, simpler pattern — Claude plans and reviews,
Antigravity does the bulk work. Generating twenty near-identical files, running
the same command across a fleet of servers, heavy mechanical transforms. Claude
writes the spec, the other model executes it, Claude checks the output.

Rules for what to hand off and what never to hand off are in
[CLAUDE.md](CLAUDE.md), including a short playbook for keeping a fast, overconfident
model honest.

## Status

Works. Used on real projects. One known limitation: an IP range being blocked by
the provider takes the whole thing offline, which is where it currently stands —
the orchestration is sound, the transport needs an alternative.
