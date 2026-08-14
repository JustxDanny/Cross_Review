# Agy Task Spec

> Written by Claude. agy needs a real ConPTY, so:
> - **Claude (Bash tool):** `python ~/projects/Cross_Review/_bin/agy_run.py --timeout 900 --prompt "$(cat AGY.md)"`
>   (pywinpty synthesizes the ConPTY — agy no-ops from a console-less subprocess without it).
> - **Daniel (own terminal):** `agy --dangerously-skip-permissions -p "$(cat AGY.md)"`
>
> Drop all output into `agy-out/`

## Accuracy directives (read first)

- **Rely only on the context provided below.** Do not assume or infer beyond what is explicitly stated here.
- **Be conservative. Do not speculate.** If uncertain, output a clearly-labelled placeholder (`TODO: <question>`) rather than guessing.
- **One step at a time.** If this task has multiple phases, complete and report each phase before starting the next. Do not batch-reason across steps.

## Objective


## Context


## Exact Requirements
1.
2.

## Output Location
Write all generated files to `agy-out/` relative to this directory.

---

### Image generation block (delete if not needed)

If this task involves generating images, append this section verbatim — `agy` will invoke `generate_image` (Imagen 3):

```
Run `generate_image` immediately.
- Prompt: "<visual description>"
- ImageName: "<lowercase_max_3_words>"
# For edits, also include:
# - ImagePaths: ["C:/absolute/path/to/original.png"]
Do not write code or plans. Execute and exit.
```
