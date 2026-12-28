#!/usr/bin/env python3
"""Session start for the closed-loop agent rules (de-identified).

Loads RULES.md + policy.yaml, reports queue-lock and checkpoint
state, and prints the closure hook. Any missing file = STOP.
Stdlib only.

Usage:
    python3 session_start.py [--root .] [--checkpoint checkpoint.json]
    python3 session_start.py --self-test
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

REQUIRED = ["RULES.md", "guard.py", "session_start.py", "inject_rules.py", "queue_lock.py", "policy.yaml", "preflight.py"]
CLOSURE_HOOK = [
    "1. Acceptance criteria passed item by item? Evidence where?",
    "2. Verified by someone other than the owner?",
    "3. Reproducible evidence and rollback recorded?",
    "4. Checkpoint and handoff summary updated?",
    "5. Queue lock released?",
    "6. Output scanned for personal data and secrets?",
    "7. If unfinished: blocker, attempts, next step, owner?",
]


def check_root(root):
    return [name for name in REQUIRED if not (Path(root) / name).is_file()]


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def report(root, checkpoint):
    missing = check_root(root)
    if missing:
        print("STOP: missing files: " + ", ".join(missing))
        return 1
    rules = (Path(root) / "RULES.md").read_text(encoding="utf-8")
    print("RULES loaded: " + str(len(rules)) + " chars")
    lock = read_json(Path(root) / ".agent-loop.lock.json")
    print("queue lock: " + (json.dumps(lock, ensure_ascii=False) if lock else "free"))
    state = read_json(checkpoint) if checkpoint else None
    print("checkpoint: " + (json.dumps(state, ensure_ascii=False) if state else "none"))
    print("Next: python3 preflight.py && python3 guard.py <work-order.json>")
    print("Closure hook (all 7 before claiming done):")
    for line in CLOSURE_HOOK:
        print("  " + line)
    return 0


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        for name in REQUIRED:
            Path(tmp, name).write_text("x\n", encoding="utf-8")
        assert check_root(tmp) == []
        assert report(tmp, None) == 0
        Path(tmp, "RULES.md").unlink()
        assert check_root(tmp) == ["RULES.md"]
        print("session_start self-test: PASS")
        return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--self-test"]:
        return self_test()
    parser = argparse.ArgumentParser(description="Closed-loop session start")
    parser.add_argument("--root", default=".")
    parser.add_argument("--checkpoint", default="checkpoint.json")
    args = parser.parse_args(argv)
    return report(args.root, args.checkpoint)


if __name__ == "__main__":
    sys.exit(main())
