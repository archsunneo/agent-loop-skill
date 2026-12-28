#!/usr/bin/env python3
"""Preflight for the closed-loop agent rules (de-identified).

Checks: required files exist, Python compiles, RULES/policy agree,
de-identification scan, and each tool's --self-test. Stdlib only.

Usage:
    python3 preflight.py [--root .]
    python3 preflight.py --scan <path> [<path> ...]
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

REQUIRED = ["RULES.md", "guard.py", "session_start.py", "inject_rules.py", "queue_lock.py", "policy.yaml", "preflight.py"]
TOOLS = ["guard.py", "session_start.py", "inject_rules.py", "queue_lock.py"]
PATTERNS = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("home_path", re.compile("/" + "Users/" + r"[^/\s]+/|/" + "home/" + r"[^/\s]+/")),
    ("private_ip", re.compile(r"\b(10|192\.168|172\.(1[6-9]|2\d|3[01]))\.\d+\.\d+\b")),
    ("secret_token", re.compile("gh" + "p_[A-Za-z0-9]+|" + "github_" + "pat_[A-Za-z0-9_]+|" + "sk" + r"-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}")),
    ("private_key", re.compile("BEGIN [A-Z ]*" + "PRIVATE" + " KEY")),
    ("password_assignment", re.compile(r"pass" + r"word\s*[:=]\s*[^\s<]+", re.IGNORECASE)),
]


def scan_text(name, text):
    return [name + ": possible " + label for label, pattern in PATTERNS if pattern.search(text)]


def scan_file(path):
    return scan_text(str(path), Path(path).read_text(encoding="utf-8", errors="ignore"))


def files_under(item):
    path = Path(item)
    return sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]


def scan_paths(paths):
    return [hit for item in paths for file in files_under(item) for hit in scan_file(file)]


def compile_error(root, name):
    try:
        compile((Path(root) / name).read_text(encoding="utf-8"), name, "exec")
        return None
    except SyntaxError as exc:
        return "syntax error in " + name + ": " + str(exc)


def policy_errors(root):
    rules = (Path(root) / "RULES.md").read_text(encoding="utf-8")
    policy = (Path(root) / "policy.yaml").read_text(encoding="utf-8")
    missing = ["RULES/policy do not both list " + n for n in REQUIRED if n not in rules or n not in policy]
    checks = [("closure_hook_items: 7" not in policy, "policy must set closure_hook_items: 7"), ("owner_must_differ_from_verifier: true" not in policy, "policy must separate owner and verifier")]
    return missing + [msg for bad, msg in checks if bad]


def tool_error(root, name):
    result = subprocess.run([sys.executable, str(Path(root) / name), "--self-test"], capture_output=True, text=True)
    return None if result.returncode == 0 else "self-test failed: " + name + " " + (result.stdout + result.stderr).strip()


def check_root(root):
    missing = ["missing file: " + n for n in REQUIRED if not (Path(root) / n).is_file()]
    if missing:
        return missing
    syntax = [e for n in REQUIRED if n.endswith(".py") for e in [compile_error(root, n)] if e]
    tools = [e for n in TOOLS for e in [tool_error(root, n)] if e]
    return syntax + policy_errors(root) + scan_paths([str(Path(root) / n) for n in REQUIRED]) + tools


def finish(errors):
    if errors:
        print("STOP: preflight failed")
        print("\n".join("- " + e for e in errors))
        return 1
    print("PASS: preflight (files, syntax, policy, de-identification, self-tests)")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Closed-loop preflight")
    parser.add_argument("--root", default=".")
    parser.add_argument("--scan", nargs="+", metavar="PATH")
    args = parser.parse_args(argv)
    errors = scan_paths(args.scan) if args.scan else check_root(args.root)
    return finish(errors)


if __name__ == "__main__":
    sys.exit(main())
