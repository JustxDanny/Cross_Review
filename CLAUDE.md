# Agy Delegation — Brain/Muscle Model

This workflow drives **Antigravity CLI (`agy`)**, assuming it is installed and
authenticated on the machine. `agy` replaced gemini-cli here on 2026-05-20
(gemini-cli is being deprecated).

> **Auth is your responsibility, and it matters.** Automated, headless invocation
> is metered-API territory. Check your provider's terms before pointing this at
> any credential — consumer subscription tiers generally permit only the
> subscriber's own interactive use, and wiring one into an automated pipeline can
> cost you the account. Use an API key or an officially-offered free API tier.

- **Claude = Brain:** Planning, architecture, review, orchestration
- **Agy = Muscle:** Bulk execution, boilerplate generation, large-scale transforms, image generation

## Tooling

- **Binary:** `agy.exe` at `~\AppData\Local\agy\bin\agy.exe` (on PATH in fresh PowerShell sessions)
- **Pinned model:** **Gemini 3.5 Flash (High)** — set once via `/model` slash command inside an interactive `agy` session; persists across sessions. If a run uses the wrong model, Daniel must re-run `/model` interactively. Do not assume; verify in run output if quality looks off.
- **Image generation:** **Imagen 3** via the agent's built-in `generate_image` tool (see Image Gen section below).

## Default invocation

**When Daniel runs in his own terminal** (interactive):

```bash
agy --dangerously-skip-permissions -p "$(cat AGY.md)"
```

**When Claude orchestrates via the Bash tool** (console-less subprocess) — agy v1.0.0 silently no-ops without a real Windows ConPTY. `winpty`, faked `COLUMNS/LINES`, piped stdin, and child shells all fail. The launcher `_bin/agy_run.py` spawns agy inside a genuine ConPTY via **pywinpty** — confirmed working headless from the Bash tool 2026-05-21:

```bash
python ~/projects/Cross_Review/_bin/agy_run.py --timeout 900 --prompt "$(cat AGY.md)"
```

- **pywinpty ConPTY** is the only thing that makes agy run headless from Claude's subprocess. `pip install pywinpty` if missing.
- The launcher auto-adds `--dangerously-skip-permissions` (no `--yolo` flag exists in agy), strips ANSI/OSC, enforces `--timeout SEC` (returns 124 on hang), and prints cleaned output to stdout (or `--out FILE`).
- `cd` to the project dir first so agy writes relative paths (e.g. `agy-out/`) in the right place.
- For **read-only** analysis add `--sandbox`. **Note:** `--sandbox` does NOT block tool execution (it's not a security boundary) — never feed untrusted input through it.

**Do not** pass `--model` — that flag doesn't exist in agy v1.0.0. Model selection is via the interactive `/model` slash command and persists; trust the pinned setting.

## Image generation — `generate_image` tool pattern

Image gen is **not** a CLI flag in agy. The agent invokes a built-in `generate_image` tool by prompt. Required and optional params:

- **Prompt** (required) — visual description, e.g. `"Glassmorphism dark-mode card, isometric, neon accents"`
- **ImageName** (required) — lowercase, max 3 words, underscores only, e.g. `glass_card_hero`
- **ImagePaths** (optional, for edits) — list of **absolute paths** to existing image(s) to modify

**Output location gotcha:** `generate_image` writes the file into agy's internal session dir
`~/.gemini/antigravity-cli/brain/<session-id>/<ImageName>_<ts>.png` — **NOT** cwd or `agy-out/`. The
`.png` name often holds JPEG bytes. After the run, harvest the newest matching file and move it.

### New image (Claude orchestration via launcher)

```bash
python ~/projects/Cross_Review/_bin/agy_run.py --timeout 300 --prompt 'Run generate_image immediately.
- Prompt: "Glassmorphism dark-mode card, isometric, neon accents"
- ImageName: "glass_card_hero"
Do not write code or plans. Execute and exit.'
# harvest from agy's brain dir into the project:
SRC=$(ls -t ~/.gemini/antigravity-cli/brain/*/glass_card_hero*.png 2>/dev/null | head -1)
cp "$SRC" ./agy-out/glass_card_hero.png
```

### Edit existing image

```bash
python ~/projects/Cross_Review/_bin/agy_run.py --timeout 300 --prompt 'Run generate_image immediately to modify an existing asset.
- Prompt: "Change button color to emerald green"
- ImageName: "glass_card_v2"
- ImagePaths: ["C:/absolute/path/to/original.png"]
Do not write code or plans. Execute and exit.'
```

(If Daniel runs these in his own terminal, use `agy --dangerously-skip-permissions -p "..."` directly — the launcher is only needed for Claude's console-less Bash subprocess.)

Imagen 3 is the model behind `generate_image`. Do not attempt to swap to Imagen 4 / 2 — the tool does not expose a model selector.

## Workflow

1. Claude writes `AGY.md` (task spec with exact requirements)
2. **Immediately and automatically** run the default invocation above via Bash tool — do NOT wait for user to do this
3. Agy drops output into `agy-out/` (per AGY.md's instructions)
4. Claude reviews, integrates, and verifies output before marking done

## Session start behavior

- If `task.md` exists in cwd, read it immediately before doing anything else
- Treat task.md as the primary task spec for the session
- Proceed directly to planning without asking the user to re-explain

## Project folder convention

Each project follows this structure:

```
<project-name>/
  .claude/        ← Claude plans, context, session notes
  AGY.md          ← Current task spec written by Claude for agy
  tasks/
    todo.md       ← Shared task board
  agy-out/        ← Agy drops generated files/output here
```

## Division of labor rules

- Claude never writes hundreds of lines of boilerplate solo — delegate it
- Agy never makes architectural decisions — Claude specs everything first
- Claude always reviews agy output before it's considered "done"
- If `agy` is unavailable on PATH, Claude proceeds but flags that delegation was skipped

## When to suggest agy delegation

- Bulk SSH operations across 10+ servers
- Image generation/processing (Claude can't do this; agy does it via Imagen 3)
- Large boilerplate generation (20+ similar files)
- When user mentions hitting session limits
- Heavy text transforms on massive files

## When NOT to delegate

- Architecture decisions
- Security-sensitive operations
- Anything requiring multi-step reasoning or context awareness
- Code review (use `/cross-review` for that — also routes through agy now)

## Flash accuracy playbook

Gemini 3.5 Flash is fast but overconfident — high speed, abysmal accuracy on ambiguous tasks.
These techniques close most of the gap. Apply when writing AGY.md task specs.

**1. Grounding preamble (highest ROI)**
Add to every AGY.md before the Objective section (already in the `_template/AGY.md`):
```
Rely only on the context provided. Do not assume or infer beyond what is explicitly stated here.
Be conservative. Do not speculate. If uncertain, output a TODO placeholder rather than guessing.
```

**2. Step decomposition**
Never ask Flash to reason and produce in one shot. Split into phases in the AGY.md:
- Phase 1: analyse / plan only → output plan as text
- Phase 2: produce using that plan
Flash hallucinates most when context-switching between reasoning and generation in a single pass.

**3. Few-shot examples beat instruction prose**
2–3 concrete input→output examples in the prompt outperform long paragraphs of instructions.
When a task produces structured output (JSON, tables, code), include a skeleton example in the spec.

**4. Conservative hint in prompt**
When you can't use structured output, add: `"Be conservative, do not speculate."` at the top
of the task spec. There is no `--temperature` flag in agy CLI, but this phrase measurably tightens output.

**5. Structured output for predictable tasks**
For tasks that produce structured data (lists, JSON, tables), specify the exact format with a
template in the AGY.md. Flash follows formatting examples more reliably than it follows instructions.

## Troubleshooting

- **`agy: command not found`** — fresh PowerShell session needed (PATH propagation). Or run via absolute path: `& "$env:LOCALAPPDATA\agy\bin\agy.exe"`.
- **Zero-byte output / silent no-op** — you ran `agy` directly from the Bash tool instead of through `agy_run.py`. agy v1.0.0 needs a real ConPTY; only the pywinpty launcher provides one from a console-less subprocess.
- **`flags provided but not defined: -yolo`** — `--yolo` is gemini-cli's flag, not agy's. Use `--dangerously-skip-permissions`.
- **`[agy_run] spawn failed: ...` or `ModuleNotFoundError: winpty`** — pywinpty isn't installed. `pip install pywinpty`.
- **`[agy_run] TIMEOUT after Ns`** — the call exceeded `--timeout` and was killed (exit 124). Raise `--timeout` for genuinely long tasks, or check whether agy hit an interactive prompt.
- **Wrong model used** — Daniel must re-run `/model` interactively. There is no per-invocation model flag.
- **Image gen returns text instead of an image** — the prompt didn't trigger `generate_image`. Use the exact `` Run `generate_image` immediately. `` prefix as shown above.
