#!/usr/bin/env python3
"""Inject RULES.md into a prompt/context file, idempotently.

Re-running replaces the marked block instead of appending duplicates.
De-identified, stdlib only.

Usage:
    python3 inject_rules.py <target.md> [--rules RULES.md] [--check]
    python3 inject_rules.py --self-test
"""
import argparse
import hashlib
import re
import sys
import tempfile
from pathlib import Path

BEGIN = "<!-- BEGIN agent-loop-rules sha256={digest} -->"
END = "<!-- END agent-loop-rules -->"
BLOCK = re.compile(r"<!-- BEGIN agent-loop-rules sha256=[0-9a-f]+ -->.*?<!-- END agent-loop-rules -->", re.DOTALL)


def render(rules_text):
    digest = hashlib.sha256(rules_text.encode("utf-8")).hexdigest()
    return BEGIN.format(digest=digest) + "\n" + rules_text.rstrip() + "\n" + END


def inject(target_text, rules_text):
    block = render(rules_text)
    if BLOCK.search(target_text):
        return BLOCK.sub(lambda _: block, target_text, count=1)
    separator = "" if not target_text or target_text.endswith("\n") else "\n"
    return target_text + separator + "\n" + block + "\n"


def is_current(target_text, rules_text):
    return render(rules_text) in target_text


def self_test():
    rules = "# Rules\n- evidence required\n"
    once = inject("# Prompt\n", rules)
    twice = inject(once, rules)
    assert once == twice and is_current(twice, rules)
    updated = inject(once, rules + "- new rule\n")
    assert "new rule" in updated and updated.count("BEGIN agent-loop") == 1
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "prompt.md"
        target.write_text(once, encoding="utf-8")
        assert is_current(target.read_text(encoding="utf-8"), rules)
    print("inject_rules self-test: PASS")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--self-test"]:
        return self_test()
    parser = argparse.ArgumentParser(description="Inject RULES.md idempotently")
    parser.add_argument("target", help="prompt/context file to update")
    parser.add_argument("--rules", default="RULES.md")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        rules = Path(args.rules).read_text(encoding="utf-8")
        target = Path(args.target)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
    except OSError as exc:
        print("STOP: " + str(exc))
        return 1
    if args.check:
        ok = is_current(current, rules)
        print("PASS: rules current" if ok else "STOP: rules missing/stale")
        return 0 if ok else 1
    target.write_text(inject(current, rules), encoding="utf-8")
    print("PASS: injected rules into " + args.target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
