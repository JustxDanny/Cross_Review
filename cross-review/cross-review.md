---
description: Z+ multi-agent cross-vendor code review using agy (Antigravity CLI, pinned to Gemini 3.5 Flash High via Daniel's Google AI Pro sub) — 4 specialists + 1 synthesizer — followed by Claude meta-review. Used rarely, taxing when used. See ~/projects/docs/cross-review-design.md for full design rationale.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
argument-hint: "[--working | --last N | --files <paths> | --full]"
---

# /cross-review — Multi-agent code review

You are about to orchestrate a deep cross-vendor code review using **agy** (Google Antigravity CLI; pinned model: Gemini 3.5 Flash High via Daniel's Google AI Pro tier) plus your own meta-review. This is the **Z+ topology**:

- **Layer 1**: deep-solo agy (full scope, multi-pass, holistic)
- **Layer 2**: 3 specialist agy runs, sequential (Security / Perf+SEO / Quality)
- **Layer 3**: synthesis agy merges all four reports
- **Layer 4**: you (Claude) read synthesis, do meta-review, write `Daniel-Final.md`

Daniel uses this rarely and expects max effort. Do not skip steps. Do not shortcut prompts.

> **Headless via pywinpty (confirmed 2026-05-21):** agy v1.0.0 requires a real Windows ConPTY (console
> host) — TTY flags, the `winpty` wrapper, faked `COLUMNS/LINES`, piped stdin, and child shells all fail
> and agy silently no-ops. The launcher `~/projects/With_Gemini/_bin/agy_run.py` synthesizes a genuine
> ConPTY via **pywinpty**, so Claude runs every agy call headless from the Bash tool. No manual paste-back.
>
> **Sequential, not parallel:** parallel agy invocations contend on agy's single-instance auth lock and
> return 0 bytes. Run the four reviewers + synthesis one at a time.
>
> **Security — untrusted code:** agy's `--sandbox` does NOT block tool execution. Under
> `--dangerously-skip-permissions` (which we need for headless), a prompt injection in reviewed code can
> run arbitrary commands on the host (confirmed by probe 2026-05-21: a `run_command` write executed despite
> `--sandbox`). Safe for Daniel's OWN code. **Never run cross-review on untrusted code (external PRs) with
> this flag combo** unless inside a network-isolated/disposable sandbox. See Step 5 note.

---

## Step 0 — Parse arguments

Arguments received: `$ARGUMENTS`

Determine scope mode based on args:

| Arg                | Mode          |
|--------------------|---------------|
| (empty)            | `BRANCH_VS_MAIN` (default) |
| `--working`        | `WORKING`     |
| `--last N`         | `LAST_N` (parse N) |
| `--files <paths>`  | `FILES`       |
| `--full`           | `FULL`        |

If args are unrecognized, stop and tell Daniel the valid forms.

---

## Step 1 — Pre-flight checks

Run these in parallel via Bash:

1. `git rev-parse --is-inside-work-tree` — detect if cwd is a git repo
2. `git branch --show-current` — current branch name
3. `git status --porcelain` — any uncommitted changes?
4. `python -c "import winpty; print('pywinpty ok')"` — confirm pywinpty (the ConPTY backend `agy_run.py` needs to run agy headless)
5. `test -f "$HOME/projects/With_Gemini/_bin/agy_run.py" && test -f "$LOCALAPPDATA/agy/bin/agy.exe" && echo present` — confirm the launcher and the agy binary both exist

Adapt based on results:

- **Not a git repo** + mode is `BRANCH_VS_MAIN` / `WORKING` / `LAST_N` → fall back to `FULL` mode automatically. Tell Daniel.
- **On `main` (or `master`)** + mode is `BRANCH_VS_MAIN` → STOP. Ask Daniel:
  > You're on `main`. Branch-vs-main review needs you to be on a feature branch. Did you mean:
  > - `--working` (uncommitted changes)
  > - `--last 3` (last 3 commits)
  > - `--full` (whole project)
  Wait for answer.
- **pywinpty missing** → STOP. Tell Daniel to `pip install pywinpty`. It's the ConPTY backend; without it `agy_run.py` can't spawn agy and the review produces empty files.
- **agy.exe or agy_run.py missing** → STOP. Tell Daniel and link to `With_Gemini/CLAUDE.md` for setup.

---

## Step 2 — Build the review scope

Based on mode, produce a single `context.md` file containing what Gemini will review. Format:

```
# Code under review

## Project info
<from CLAUDE.md if present, plus 1-line description of cwd>

## Scope: <mode-name>
<for BRANCH_VS_MAIN: "branch <X> vs main, N commits ahead">
<for WORKING: "uncommitted changes (working tree + staged)">
<for LAST_N: "last N commits on current branch">
<for FILES: "explicit file list">
<for FULL: "whole project">

## Project structure (top-level)
<output of: git ls-files | head -100  OR  find . -type f -not -path './.*' | head -100>

## Code

<actual diff or file contents — see per-mode logic below>
```

Per mode, produce the **Code** section:

- **BRANCH_VS_MAIN**: `git diff main...HEAD` (or `master...HEAD` if main doesn't exist). If diff > 200K chars, warn and ask Daniel to narrow.
- **WORKING**: combined output of `git diff` + `git diff --cached`.
- **LAST_N**: `git diff HEAD~N HEAD`.
- **FILES**: concatenated contents of each path with `=== file: <path> ===` separators.
- **FULL**: concatenated contents of every tracked text file, with separators. Exclude binaries/lockfiles/generated assets so they don't bloat context or trip the size guard, and cap per-file size: `git ls-files | grep -Iv -E '\.(png|jpe?g|gif|svg|pdf|lock|min\.js|xlsx|bin|zip|gz|exe|dll)$' | while read -r f; do echo "=== file: $f ==="; head -c 100000 "$f"; echo; done`. (Or every non-hidden text file if not a git repo.)

### Size guard

After producing `context.md`, check its size: `wc -c context.md`.

- **< 800K bytes (~200K tokens)**: proceed.
- **800K–2MB**: warn Daniel, show estimated token count, ask: proceed / narrow with `--files` / cancel.
- **> 2MB**: STOP. Tell Daniel scope is too large; force `--files` or smaller scope.

Save `context.md` to the timestamped review dir (created in Step 3).

---

## Step 3 — Create review directory

```bash
TIMESTAMP=$(date +%Y-%m-%d_%H%M)
REVIEW_DIR=".claude/reviews/${TIMESTAMP}"
mkdir -p "${REVIEW_DIR}"
```

If `.claude/reviews/` is not in `.gitignore` (and a `.gitignore` exists), append `.claude/reviews/` to it. Do this ONLY if it's a git repo and a `.gitignore` exists. Don't create one if missing.

Also write `metadata.json` to the review dir:
```json
{
  "timestamp": "<iso>",
  "scope_mode": "<mode>",
  "scope_description": "<human readable>",
  "tool": "agy",
  "model": "gemini-3.5-flash-high",
  "_model_note": "Whatever model is currently pinned via agy's /model. Run `agy` interactively and check /model if quality looks off.",
  "context_size_bytes": <bytes>,
  "files_in_scope": <count>
}
```

---

## Step 4 — Show Daniel the plan

Before spawning agy, tell Daniel concisely:

```
About to run Z+ cross-review:
- Scope: <mode + summary, e.g. "branch feat/admin-csrf vs main — 12 files, 847 lines">
- Context size: <KB>
- Tool: agy (Antigravity CLI) — model: whatever is pinned via /model (default: Gemini 3.5 Flash High)
- 5 agy calls (4 reviewers + 1 synth), sequential via agy_run.py (pywinpty), + Claude meta
- Estimated wall-clock: 8–15 min (sequential)
- Output: <REVIEW_DIR>/Daniel-Final.md
Proceeding...
```

No "shall I proceed?" prompt — Daniel invoked the command, that's the green light.

---

## Step 5 — Run the 4 agy reviewers (sequential)

Agy's `-p` flag takes the prompt as an argument (no stdin). Long contexts overflow the Windows command line, so we use file-based indirection: each role gets a combined `spec_<role>.md` (context + role-specific prompt), and agy reads it from the workspace via `--add-dir`.

**Transport:** every agy call goes through `~/projects/With_Gemini/_bin/agy_run.py`, which spawns agy inside a real ConPTY (pywinpty) — the only thing that stops agy v1.0.0 silently no-opping from Claude's console-less Bash subprocess. The launcher strips ANSI/OSC, enforces `--timeout`, and writes cleaned output to `--out`. `--add-dir` needs an **absolute Windows path** (`cygpath -w`).

**Sequential, not parallel.** Parallel agy calls contend on the single-instance auth lock and return 0 bytes. Run reviewers one at a time. Each call can take a few minutes, so if a single Bash invocation risks the tool's 10-min ceiling, run deep-solo first (verify it), then the three specialists in a second invocation.

**Security:** `--sandbox` does NOT block tool execution under `--dangerously-skip-permissions` (probe 2026-05-21). This is safe for Daniel's own code but a live RCE vector on untrusted code — do not run cross-review on external/untrusted sources with this flag combo outside a disposable sandbox.

```bash
LAUNCH="$HOME/projects/With_Gemini/_bin/agy_run.py"
PROMPTS_DIR="$HOME/.claude/cross-review/prompts"
REVIEW_DIR="<from Step 3>"
CONTEXT="${REVIEW_DIR}/context.md"
RD_WIN=$(cygpath -w "${REVIEW_DIR}")   # agy --add-dir requires an absolute Windows path

run_agy() {
  local role="$1" prompt_file="$2" out_file="$3"
  local spec_file="${REVIEW_DIR}/spec_${role}.md"

  # Combine role prompt + code into one spec file agy reads from the workspace
  {
    echo "# Review Spec — ${role}"; echo ""
    echo "## Role-specific instructions"; cat "${prompt_file}"; echo ""
    echo "---"; echo ""
    echo "## Code to review"; cat "${CONTEXT}"
  } > "${spec_file}"

  python "${LAUNCH}" --sandbox --add-dir "${RD_WIN}" --timeout 600 \
      --out "${out_file}" \
      --prompt "Read the file spec_${role}.md in the workspace directory. Execute the review instructions inside it against the code section at the bottom of that file. Output your complete review report to stdout ONLY. Do not write any files. Do not modify code. Do not summarize — produce the full structured report the instructions specify." \
      2>> "${REVIEW_DIR}/${role}.stderr"
  echo "DONE: ${role} ($(wc -c < "${out_file}") bytes)"
}

# SEQUENTIAL — deep-solo first (it's the spine), then specialists. No '&', no 'wait'.
run_agy "deep-solo"           "${PROMPTS_DIR}/deep-solo.md"           "${REVIEW_DIR}/deep-solo.md"
run_agy "specialist-security" "${PROMPTS_DIR}/specialist-security.md" "${REVIEW_DIR}/specialist-security.md"
run_agy "specialist-perf"     "${PROMPTS_DIR}/specialist-perf.md"     "${REVIEW_DIR}/specialist-perf.md"
run_agy "specialist-quality"  "${PROMPTS_DIR}/specialist-quality.md"  "${REVIEW_DIR}/specialist-quality.md"

ls -la "${REVIEW_DIR}/"*.md
```

After completion, read each output file and verify:
- Each file is non-empty (> 500 bytes — anything less suggests agy errored).
- No file starts with "Error:" / "auth" / "credential" / "401" / "not authenticated" / similar agy failure markers. Also flag if the file looks like a generic "How can I help?" — that means the prompt didn't trigger task execution.

If a layer failed:
- **deep-solo failed** → STOP. Synthesis without spine isn't useful. Tell Daniel, leave intermediate files for diagnosis.
- **A specialist failed** → continue. Note in metadata which specialist failed. Synthesis proceeds with whatever survived.

---

## Step 6 — Synthesis

Build a synthesis spec by concatenating the synthesizer prompt + the 4 layer outputs into a single file, then run agy with workspace access:

```bash
SYNTH_SPEC="${REVIEW_DIR}/spec_synthesis.md"

{
  echo "# Synthesis Spec"
  echo ""
  echo "## Role-specific instructions"
  cat "$HOME/.claude/cross-review/prompts/synthesizer.md"
  echo ""
  echo "---"
  echo ""
  echo "## Reports to synthesize"
  echo ""
  echo "## Report 1: deep-solo"
  cat "${REVIEW_DIR}/deep-solo.md"
  echo ""
  echo "## Report 2: specialist-security"
  cat "${REVIEW_DIR}/specialist-security.md"
  echo ""
  echo "## Report 3: specialist-perf"
  cat "${REVIEW_DIR}/specialist-perf.md"
  echo ""
  echo "## Report 4: specialist-quality"
  cat "${REVIEW_DIR}/specialist-quality.md"
} > "${SYNTH_SPEC}"

# Also keep synthesis-input.md (raw reports only) for diagnostic continuity
{
  echo "## Report 1: deep-solo"
  cat "${REVIEW_DIR}/deep-solo.md"
  echo ""
  echo "## Report 2: specialist-security"
  cat "${REVIEW_DIR}/specialist-security.md"
  echo ""
  echo "## Report 3: specialist-perf"
  cat "${REVIEW_DIR}/specialist-perf.md"
  echo ""
  echo "## Report 4: specialist-quality"
  cat "${REVIEW_DIR}/specialist-quality.md"
} > "${REVIEW_DIR}/synthesis-input.md"

RD_WIN=$(cygpath -w "${REVIEW_DIR}")
python "$HOME/projects/With_Gemini/_bin/agy_run.py" --sandbox --add-dir "${RD_WIN}" --timeout 600 \
    --out "${REVIEW_DIR}/synthesis.md" \
    --prompt "Read the file spec_synthesis.md in the workspace directory. Execute the synthesizer instructions inside it against the four reports it contains. Output the synthesized review to stdout ONLY. Do not write any files." \
    2>> "${REVIEW_DIR}/synthesis.stderr"
```

The launcher's own `--timeout 600` bounds the call. Verify synthesis.md non-empty + no error markers.

If synthesis fails: YOU (Claude) do synthesis as fallback. Read all 4 layer outputs yourself, follow the synthesizer prompt's structure, write `synthesis.md`. Note in metadata that synthesis was Claude-fallback.

---

## Step 7 — Claude meta-review (you do this — no Gemini)

Read `synthesis.md` carefully. For each finding in it:

1. **AGREE** if the finding is correct and the recommended fix is sound.
2. **DISPUTE** if you believe Gemini is wrong. Explain in 2-3 sentences why.
3. **EXPAND** if the finding is correct but Gemini missed an aspect you can add.
4. **NEUTRAL** if you have insufficient context to judge — say so honestly.

Then re-read the codebase (or the diff) yourself with fresh eyes. Look for issues Gemini and the specialists missed. Common Claude-edge-cases over Gemini:
- Subtle race conditions
- Cross-aspect bugs (architectural choices that create security gaps)
- Project-specific conventions that the reviewer didn't know
- Issues anchored in CLAUDE.md context that Gemini gave less weight to

Add a "Claude-only findings" section listing what you spotted that Gemini missed.

---

## Step 8 — Write `Daniel-Final.md`

Write to `${REVIEW_DIR}/Daniel-Final.md` using this exact structure:

```markdown
# Cross-Review — <project name>

**Date:** <ISO date+time>
**Scope:** <human readable scope description>
**Tool / Models:** agy ×5 (pinned `/model`, default Gemini 3.5 Flash High) + claude-opus-4-7 meta
**Run duration:** <minutes>
**Review dir:** <REVIEW_DIR>

---

## Executive summary

<3-5 sentences. Overall code health. Single biggest risk. Ship/no-ship verdict.>

---

## Critical (ship blocker)

### 1. <Title>
- **Sources:** <which Gemini layers flagged it, e.g. "specialist-security + deep-solo">
- **Files:** `path:line-line`
- **Claude verdict:** AGREE / DISPUTE / EXPAND / NEUTRAL
- **Issue:** <one paragraph>
- **Fix:** <concrete + code block>
- **Verify after fix:** <how to confirm>
- **Claude note:** <only if DISPUTE or EXPAND — your reasoning>

### 2. ...

---

## High

### 1. ...

---

## Medium

### 1. ...

---

## Low / Nit

(can be terse — single line each)

---

## Disputed (Claude disagrees with Gemini)

### 1. <Title>
- **Originator:** <which Gemini layer>
- **Gemini said:** <summary>
- **Claude rebuts:** <2-3 sentences>
- **Recommendation:** <ignore / partial-apply / discuss>

---

## Claude-only findings (Gemini missed these)

### 1. <Title>
- **Files:** `path:line-line`
- **Issue:** <one paragraph>
- **Fix:** <concrete>
- **Why Gemini likely missed it:** <one sentence>

---

## Cross-cutting observations

<2-4 paragraphs on patterns spanning multiple findings — these are usually the highest-value insights>

---

## What was reviewed

- Files in scope: <count>
- Lines reviewed: <count>
- Diff scope: <description>
- Top affected modules: <list>

---

## Stats

- Raw findings across 4 reports: <count>
- After dedup: <count>
- Critical: X | High: Y | Medium: Z | Low: W | Nit: V
- Claude-only additions: <count>
- Disputed: <count>

---

## Next steps

1. Fix critical findings before any merge.
2. Triage high findings — most should fix this session.
3. Medium/low — schedule or defer with intent.
4. Re-run /cross-review after fixes if changes are substantial.
```

Then:
```bash
cp "${REVIEW_DIR}/Daniel-Final.md" ".claude/reviews/Daniel-Final-latest.md"
```

---

## Step 9 — Present to Daniel

Show Daniel a TIGHT summary in chat:

```
✓ Cross-review complete: <REVIEW_DIR>/Daniel-Final.md

Verdict: <ship / fix-criticals-first / major rework needed>

Findings: C:<n> H:<n> M:<n> L:<n> | Disputed:<n> | Claude-only:<n>

Top 3 to fix now:
1. <title> (`file:line`) — <one-line summary>
2. <title> (`file:line`) — <one-line summary>
3. <title> (`file:line`) — <one-line summary>

Read full report: cat .claude/reviews/Daniel-Final-latest.md
```

Stop. Wait for Daniel's direction. Common next moves: "fix #1", "fix all critical", "explain finding X", "ignore the disputed ones, run again after I fix these."

---

## Failure / safety rules

- **Never modify code during review.** `--sandbox` plus the explicit "do not write any files" directive in the prompt enforces this; you stay read-only too.
- **Never delete intermediate files.** They're diagnostic gold when synthesis looks weird. Includes `spec_<role>.md` and `spec_synthesis.md` — these are the exact inputs agy saw.
- **If agy auth expires** (error mentions "credential" / "auth" / "401" / "not authenticated" / "login") — STOP and tell Daniel to run `agy` interactively once to re-auth. Do not silently retry.
- **If an agy call hangs** — `agy_run.py --timeout 600` self-terminates and returns exit 124. Note the failed layer in metadata and continue with whatever returned.
- **If `--files` paths don't exist** — STOP, list which paths failed, ask Daniel for correct paths.
- **If an output looks like a generic "How can I help?"** instead of a structured review — the prompt didn't trigger task execution. Note in metadata, treat as a failed layer.

## Logging

Write a one-line entry to `~/.claude/cross-review/runs.log` after each run:

```
<iso> | <project> | <mode> | <duration_sec>s | C:n H:n M:n L:n | <REVIEW_DIR>
```

Useful for "when did I last cross-review project X" without grepping the filesystem.
