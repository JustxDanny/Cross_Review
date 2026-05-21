#!/usr/bin/env python
"""Headless agy launcher via pywinpty (ConPTY).

agy v1.0.0 demands a real Windows console handle. TTY flags, the winpty wrapper,
faked COLUMNS/LINES, piped stdin, and child shells all fail to satisfy it -- agy
silently no-ops and returns zero bytes. pywinpty synthesizes a genuine ConPTY, so
agy runs from a console-less subprocess (e.g. Claude's Bash tool).

Single calls only: parallel agy invocations contend on the single-instance auth
lock and return empty. Callers must run reviewers/tasks sequentially.

generate_image writes into agy's internal ~/.gemini/antigravity-cli/brain/<session>/
dir, NOT cwd -- harvest the newest file from there afterward for image tasks.

Usage:
  python agy_run.py --prompt "..." [--add-dir DIR] [--sandbox] [--out FILE]
                    [--cols N] [--rows N] [--timeout SEC]

Cleaned (ANSI/OSC stripped) output goes to --out if given, else stdout.
A one-line diagnostic (char count + exit code) is written to stderr.
"""
import argparse
import os
import re
import sys
import threading

from winpty import PtyProcess

AGY = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
    "agy", "bin", "agy.exe",
)
ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
OSC = re.compile(r"\x1b\][^\x07]*(?:\x07|\x1b\\)")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")  # bare control bytes; keeps \t \n \r


def strip(s: str) -> str:
    return CTRL.sub("", OSC.sub("", ANSI.sub("", s)))


def main() -> int:
    ap = argparse.ArgumentParser(description="Run agy headless via ConPTY.")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--add-dir", dest="add_dir")
    ap.add_argument("--sandbox", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--cols", type=int, default=400)
    ap.add_argument("--rows", type=int, default=50)
    ap.add_argument("--timeout", type=int, default=0,
                    help="seconds before killing agy (0 = no internal timeout)")
    a = ap.parse_args()

    if not os.path.isfile(AGY):
        sys.stderr.write(f"[agy_run] agy.exe not found at {AGY}\n")
        return 127

    argv = [AGY]
    if a.sandbox:
        argv.append("--sandbox")
    argv.append("--dangerously-skip-permissions")
    if a.add_dir:
        argv += ["--add-dir", a.add_dir]
    argv += ["-p", a.prompt]

    try:
        proc = PtyProcess.spawn(argv, dimensions=(a.rows, a.cols))
    except Exception as e:  # missing pywinpty backend, bad argv, ConPTY alloc failure
        sys.stderr.write(f"[agy_run] spawn failed: {e}\n")
        return 1

    timed_out = threading.Event()
    timer = None
    if a.timeout > 0:
        def _kill():
            timed_out.set()
            try:
                proc.terminate(force=True)
            except Exception:
                pass
        timer = threading.Timer(a.timeout, _kill)
        timer.daemon = True
        timer.start()

    buf = []
    while True:
        try:
            data = proc.read()
        except EOFError:
            break
        if data:
            buf.append(data)
    if timer:
        timer.cancel()
    clean = strip("".join(buf))

    try:
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(clean)
        else:
            sys.stdout.write(clean)
    except OSError as e:
        sys.stderr.write(f"[agy_run] write failed ({a.out}): {e}\n")
        return 1

    if timed_out.is_set():
        sys.stderr.write(f"[agy_run] TIMEOUT after {a.timeout}s — killed; {len(clean)} chars captured\n")
        return 124
    code = proc.exitstatus if proc.exitstatus is not None else 0
    sys.stderr.write(f"[agy_run] {len(clean)} chars, exit={code}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
