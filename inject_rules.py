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
    separator = "" if not target_text or target_text.endswith("\n") else "\n"
    return BLOCK.sub(lambda _: block, target_text, count=1) if BLOCK.search(target_text) else target_text + separator + "\n" + block + "\n"


def is_current(target_text, rules_text):
    return render(rules_text) in target_text


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        rules = "# Rules\n- evidence required\n"
        once = inject("# Prompt\n", rules)
        assert once == inject(once, rules) and is_current(once, rules)
        updated = inject(once, rules + "- new rule\n")
        assert "new rule" in updated and updated.count("BEGIN agent-loop") == 1
        target = Path(tmp) / "prompt.md"
        target.write_text(once, encoding="utf-8")
        assert is_current(target.read_text(encoding="utf-8"), rules)
        print("inject_rules self-test: PASS")
        return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Inject RULES.md idempotently")
    parser.add_argument("target", help="prompt/context file to update")
    parser.add_argument("--rules", default="RULES.md")
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(argv)


def load(args):
    try:
        rules = Path(args.rules).read_text(encoding="utf-8")
        target = Path(args.target)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        return rules, current, None
    except OSError as exc:
        return "", "", str(exc)


def finish(args, rules, current, error):
    ok = is_current(current, rules)
    print("STOP: " + error if error else "PASS: rules current" if args.check and ok else "STOP: rules missing/stale" if args.check else "PASS: injected rules into " + args.target)
    return 1 if error or (args.check and not ok) else 0


def run(args):
    rules, current, error = load(args)
    Path(args.target).write_text(inject(current, rules), encoding="utf-8") if not error and not args.check else None
    return finish(args, rules, current, error)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    return self_test() if argv == ["--self-test"] else run(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
