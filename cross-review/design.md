# /cross-review — Design Document

**Status:** implemented
**Author:** Claude (Opus 4.7) + Daniel
**Date:** 2026-05-05
**Slash command:** `~/.claude/commands/cross-review.md`
**Role prompts:** `~/.claude/cross-review/prompts/`

> **Migration 2026-05-20:** The 5 review calls were originally `gemini --model gemini-3.1-pro-preview --approval-mode plan` (gemini-cli). gemini-cli is deprecated next month and was uninstalled. Calls now go through **`agy`** (Google Antigravity CLI v1.0.0+), pinned to whatever model is set via `/model` (default: Gemini 3.5 Flash High). The Z+ topology, prompts, and artifact layout are unchanged. **Quality tradeoff:** we can no longer target Gemini Pro specifically per-call — agy uses one globally pinned model. If review depth degrades, re-run `/model` interactively and pick the strongest Pro-tier option available.
>
> **Update 2026-05-21:** agy calls now run **headless from Claude's Bash tool** via `~/projects/With_Gemini/_bin/agy_run.py` (pywinpty ConPTY) — no manual paste-back. Calls are **sequential**: parallel agy invocations contend on the single-instance auth lock and return empty output. The earlier `winpty`-wrapper approach never actually worked from a console-less subprocess; pywinpty is what fixed it.

---

## Purpose

Daniel needed a cross-vendor code review mechanism. Self-review (Claude reviewing Claude's own work) has correlated biases — same model, same training, same blindspots. Real bias-mitigation requires a different vendor. He has Google AI Pro (Gemini-3.1-pro-preview via gemini-cli oauth-personal). The command harnesses Gemini for the bias check.

Used **rarely** (1–2x per project, near completion). When used, **maximally taxing** is the goal — depth and triangulation over speed.

## Topology — Z+

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: deep-solo Gemini                                   │
│   - full scope, multi-pass (5 passes: understanding,        │
│     security, arch, perf, quality+reliability)              │
│   - Gemini's holistic view, cross-aspect reasoning          │
└─────────────────────────────────────────────────────────────┘
        ║
┌───────╫─── sequential (was parallel; agy auth-lock contends) ┐
│       ▼                                                      │
│ Layer 2a: specialist-security                                │
│ Layer 2b: specialist-perf  (perf + SEO)                      │
│ Layer 2c: specialist-quality (maintainability)               │
└─────────────────────────────────────────────────────────────┘
        ║
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 3: synthesis Gemini                                   │
│   - reads all 4 reports                                     │
│   - dedupes overlapping findings                            │
│   - cross-references findings across reports                │
│   - produces unified Critical/High/Medium/Low ranking       │
└─────────────────────────────────────────────────────────────┘
        ║
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 4: Claude meta-review                                 │
│   - reads synthesis                                         │
│   - per finding: AGREE / DISPUTE / EXPAND / NEUTRAL         │
│   - adds "Claude-only findings" Gemini missed               │
│   - writes Daniel-Final.md                                  │
└─────────────────────────────────────────────────────────────┘
```

**5 agy calls (4 reviewers + 1 synth), run sequentially, + Claude meta.** Wall-clock ~8–15 min.

## Why this topology vs alternatives

### Why not pure parallel specialists (no deep-solo)?

Specialists trade depth for breadth. Each gets a sliced perspective. They miss cross-aspect bugs — e.g., an architectural choice that creates a security gap. Deep-solo reasons across aspects in one continuous thought stream. Adding deep-solo on top of specialists costs one extra Gemini call but recovers cross-cutting findings specialists structurally miss.

### Why not deep-solo only (no specialists)?

Generalists skim aspects that specialists obsess over. Security details, perf nits, quality smells — a holistic reviewer catches the obvious; specialists catch the third-tier stuff. Belt + suspenders.

### Why not adversarial debate (Gemini A vs Gemini B per finding)?

Theatrical, expensive, marginal quality gain on real code review per published research. Multi-agent debate works for math/logic problems; for code it mostly burns tokens on phrasing variations.

### Why Claude meta on top?

The whole bias-mitigation point. Multiple Geminis = same blindspots. Adding Claude (different vendor, different training) = real second pair of eyes. AGREE/DISPUTE tags surface conflict explicitly so Daniel doesn't blindly accept either side.

## Scope handling

Default: **branch vs main** (`git diff main...HEAD`). Aligns with Daniel's adopted GitHub Flow: a branch represents one cohesive change; review = "what am I about to ship."

Override flags:

| Flag | Scope | Use case |
|------|-------|----------|
| (none) | branch vs main | Default — pre-merge verification |
| `--working` | uncommitted changes only | Mid-flight gut-check |
| `--last N` | last N commits | Review recent committed work |
| `--files <paths>` | specific paths | Targeted review of admin code, etc. |
| `--full` | whole project | First audit on existing project, or non-git dir |

**Fallbacks:**
- Not a git repo → `--full` automatically.
- On `main` with default mode → STOP, ask which override.

**Size guard:** if context > 800K bytes (~200K tokens), warn before running. > 2MB → stop.

## Artifact layout

```
<project>/.claude/reviews/2026-05-05_1430/
  context.md                  # what was sent to Gemini
  deep-solo.md                # Layer 1 raw output
  specialist-security.md      # Layer 2a raw output
  specialist-perf.md          # Layer 2b raw output
  specialist-quality.md       # Layer 2c raw output
  synthesis-input.md          # what was sent to synthesizer
  synthesis.md                # Layer 3 raw output
  Daniel-Final.md             # Layer 4 — THE FILE DANIEL READS
  metadata.json               # scope, models, durations, sizes
<project>/.claude/reviews/Daniel-Final-latest.md   # convenience copy
```

`.claude/reviews/` auto-added to `.gitignore` on first run if a `.gitignore` exists.

Intermediate files preserved deliberately. When synthesis looks wrong, they're how you debug. Disk is cheap.

## Final report structure (Daniel-Final.md)

Every finding tagged with:
- **Sources** — which Gemini layer(s) flagged it (or "claude-meta" if Claude-only)
- **Files** — `path:line-line` exact references (per CLAUDE.md preference)
- **Claude verdict** — AGREE / DISPUTE / EXPAND / NEUTRAL
- **Issue** — what's wrong + why it bites
- **Fix** — concrete change, with code where useful
- **Verify after fix** — how to confirm

Sections: Executive summary → Critical → High → Medium → Low/Nit → Disputed → Claude-only findings → Cross-cutting observations → What was reviewed → Stats → Next steps.

## Auto-trigger — NOT a hook

`/cross-review` is **not** automatically invoked by a `PostToolUse` hook. Hooks are brittle and add complexity. Instead, Claude is instructed via `~/projects/CLAUDE.md` (Agentic Branch Workflow section) to OFFER `/cross-review` whenever Daniel signals completion ("done", "ready to ship", etc.) on a branch with >100 LoC changed.

This is a **soft** auto-trigger:
- Claude proposes the review.
- Daniel decides yes/no.
- The directive lives in CLAUDE.md, so it's portable, editable, and visible.

## Integration with Daniel's existing workflows

**With_Gemini delegation** (`~/projects/With_Gemini/CLAUDE.md`): that's the *execution* delegation pattern (agy does bulk work). `/cross-review` is the *review* delegation pattern (agy judges Claude's work). They're complementary, not competing. Both go through `agy` post-2026-05-20 migration.

**Difference:** agy calls during /cross-review use `--sandbox --dangerously-skip-permissions` (non-interactive) instead of `--yolo`. The reviewer must not modify code; it audits. What actually keeps it read-only is the explicit "do not write any files" prompt directive plus the read-only nature of the task — **NOT `--sandbox`**, which (confirmed by probe 2026-05-21) does NOT block tool execution under `--dangerously-skip-permissions`. Consequence: this flag combo is safe on Daniel's own code but a real RCE vector on untrusted input (a prompt injection in reviewed code could run commands). Never cross-review untrusted/external code with it outside a disposable sandbox.

**Big-Change Pre-flight** (`~/projects/CLAUDE.md`): updated 2026-05-05 to be branch-aware. On `main` → propose creating a feature branch first.

## Failure modes

| Failure | Behavior |
|---------|----------|
| `agy` not on PATH | STOP, tell Daniel, link to setup doc (fresh PowerShell session may be needed for PATH propagation) |
| agy auth expired | STOP, tell Daniel to run `agy` interactively once to re-auth |
| Deep-solo agy fails | STOP — synthesis without spine isn't useful |
| One specialist fails | Continue. Mark in metadata. Synthesis works with whatever survived. |
| Synthesis agy fails | Claude does synthesis as fallback. Mark in metadata. |
| agy returns "How can I help?" instead of a structured review | Prompt didn't trigger task execution. Treat as failed layer. |
| Context > 2MB | STOP, force `--files` or smaller scope |
| Run on main with default mode | STOP, ask which override |

## What's NOT built (deliberate YAGNI)

- **Auto-fire on threshold via PostToolUse hook.** Soft-trigger via CLAUDE.md is enough. Hook adds brittleness for marginal gain.
- **Claude self-review parallel layer.** Claude is already doing meta-review on Gemini's output. Self-review on top would be Claude reviewing Claude — same bias trap that motivated the whole system.
- **Custom severity calibration.** Synthesizer applies strictest severity when reports disagree. Good enough until proven not.
- **Web UI / report viewer.** Markdown is fine. Daniel reads in VS Code or terminal.
- **Multiple non-Gemini vendors (GPT-5, etc.).** Daniel doesn't have those subs. Easy to add later if needed.

## Files created by this design (2026-05-05)

```
~/.claude/commands/cross-review.md
~/.claude/cross-review/prompts/deep-solo.md
~/.claude/cross-review/prompts/specialist-security.md
~/.claude/cross-review/prompts/specialist-perf.md
~/.claude/cross-review/prompts/specialist-quality.md
~/.claude/cross-review/prompts/synthesizer.md
~/projects/docs/cross-review-design.md   ← this file
```

CLAUDE.md edits:
- `~/projects/CLAUDE.md`: updated Big-Change Pre-flight, added Git Workflow / Commit Conventions / Agentic Branch Workflow / Cross-Review System sections.

## Iteration plan

This is a v1. Expected iteration points after first real-world use:

- **Role prompts** — likely tweak language based on what kind of findings come back too noisy or too thin.
- **Synthesizer behavior** — may need to be sharper at deduplication or stricter at dropping speculation.
- **Severity calibration** — if Gemini consistently over- or under-rates, adjust prompt rubrics.
- **Default scope on non-feature work** — if Daniel ends up running on `main` often despite the new branch workflow, may need different default.
- **Adding `--max` mode** — if Z+ ever feels insufficient (unlikely for current scale), add a multi-vendor mode (GPT-5 + Claude as additional reviewers).

Don't iterate prematurely. Run it 2-3 times on real branches first, see what hurts.
