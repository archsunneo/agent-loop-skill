#!/usr/bin/env python3
"""Work-order guard for the closed-loop agent rules (de-identified).

Usage:
    python3 guard.py <work-order.json>
    python3 guard.py --self-test

Exit 0 = may start; exit 1 = stop and fix/escalate. Stdlib only.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REQUIRED = [
    "id", "title", "owner", "verifier", "deadline", "scope_in",
    "scope_out", "acceptance_criteria", "budget", "evidence_required",
    "stop_conditions", "handoff_to",
]
PLACEHOLDER = re.compile(r"<[^>]+>|\bTODO\b|\bTBD\b|YYYY|MMDD")
SECRET = re.compile(
    r"(ghp_|github_pat_|sk-[A-Za-z0-9]|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|password\s*[:=])",
    re.IGNORECASE,
)


def _empty(value):
    return value is None or value == "" or value == [] or value == {}


def validate(order, now=None):
    errors = []
    if not isinstance(order, dict):
        return ["work order must be a JSON object"]
    for field in REQUIRED:
        if field not in order or _empty(order[field]):
            errors.append(f"missing/empty field: {field}")
    text = json.dumps(order, ensure_ascii=False)
    if PLACEHOLDER.search(text):
        errors.append("unresolved placeholder (e.g. <owner>, TODO)")
    if SECRET.search(text):
        errors.append("possible secret in work order; use env/secret manager")
    if order.get("owner") and order.get("owner") == order.get("verifier"):
        errors.append("owner must differ from verifier")
    deadline = order.get("deadline")
    if isinstance(deadline, str) and deadline:
        try:
            parsed = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                errors.append("deadline must include a timezone")
            elif parsed < (now or datetime.now(timezone.utc)):
                errors.append("deadline already passed")
        except ValueError:
            errors.append("deadline must be ISO 8601")
    budget = order.get("budget")
    if isinstance(budget, dict):
        for key in ("max_attempts", "max_minutes", "max_cost"):
            value = budget.get(key)
            if not isinstance(value, (int, float)) or value < 0:
                errors.append(f"budget.{key} must be a number >= 0")
        if budget.get("max_attempts") == 0:
            errors.append("budget.max_attempts must be > 0")
    elif "budget" in order:
        errors.append("budget must be an object")
    for field in ("scope_in", "acceptance_criteria", "stop_conditions"):
        if field in order and not isinstance(order[field], list):
            errors.append(f"{field} must be a list")
    return errors


def self_test():
    good = {
        "id": "WO-20260101-001", "title": "example", "owner": "agent-a",
        "verifier": "agent-b", "deadline": "2999-01-01T00:00:00+00:00",
        "scope_in": ["x"], "scope_out": ["y"],
        "acceptance_criteria": ["evidence attached"],
        "budget": {"max_attempts": 3, "max_minutes": 60, "max_cost": 0},
        "evidence_required": ["command output"],
        "stop_conditions": ["budget_exhausted"], "handoff_to": "agent-b",
    }
    assert validate(good) == [], validate(good)
    bad = dict(good, verifier="agent-a")
    assert validate(bad), "owner==verifier must fail"
    print("guard self-test: PASS")
    return 0


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        order = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"STOP: cannot read work order: {exc}")
        return 1
    errors = validate(order)
    if errors:
        print("STOP: work order rejected")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"PASS: {order['id']} may start (owner={order['owner']}, "
          f"verifier={order['verifier']}, deadline={order['deadline']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
