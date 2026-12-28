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

REQUIRED = ["id", "title", "owner", "verifier", "deadline", "scope_in", "scope_out", "acceptance_criteria", "budget", "evidence_required", "stop_conditions", "handoff_to"]
PLACEHOLDER = re.compile(r"<[^>]+>|\bTODO\b|\bTBD\b|YYYY|MMDD")
SECRET = re.compile("gh" + "p_|" + "github_" + "pat_|" + "sk" + r"-[A-Za-z0-9]|AKIA[0-9A-Z]{16}|" + "BEGIN [A-Z ]*" + "PRIVATE" + " KEY|" + r"pass" + r"word\s*[:=]", re.IGNORECASE)


def is_empty(value):
    return value is None or value == "" or value == [] or value == {}


def deadline_error(order, now):
    try:
        parsed = datetime.fromisoformat(str(order.get("deadline")).replace("Z", "+00:00"))
        return "deadline must include a timezone" if parsed.tzinfo is None else "deadline already passed" if parsed < now else None
    except ValueError:
        return "deadline must be ISO 8601"


def budget_errors(order):
    budget = order.get("budget")
    checks = [("budget.max_attempts must be a number > 0", not isinstance(budget, dict) or not isinstance(budget.get("max_attempts"), (int, float)) or budget.get("max_attempts", 0) <= 0), ("budget.max_minutes must be a number >= 0", not isinstance(budget, dict) or not isinstance(budget.get("max_minutes"), (int, float)) or budget.get("max_minutes", -1) < 0), ("budget.max_cost must be a number >= 0", not isinstance(budget, dict) or not isinstance(budget.get("max_cost"), (int, float)) or budget.get("max_cost", -1) < 0)]
    return [msg for msg, bad in checks if bad]


def validate(order, now=None):
    now = now or datetime.now(timezone.utc)
    text = json.dumps(order, ensure_ascii=False) if isinstance(order, dict) else ""
    missing = ["missing/empty field: " + f for f in REQUIRED if not isinstance(order, dict) or f not in order or is_empty(order[f])]
    checks = [("work order must be a JSON object", not isinstance(order, dict)), ("unresolved placeholder (e.g. <owner>, TODO)", bool(PLACEHOLDER.search(text))), ("possible secret in work order; use env/secret manager", bool(SECRET.search(text))), ("owner must differ from verifier", isinstance(order, dict) and bool(order.get("owner")) and order.get("owner") == order.get("verifier"))]
    lists = [f + " must be a list" for f in ("scope_in", "acceptance_criteria", "stop_conditions") if isinstance(order, dict) and f in order and not isinstance(order[f], list)]
    deadline = [e for e in [deadline_error(order, now)] if e] if isinstance(order, dict) and order.get("deadline") else []
    return missing + [msg for msg, bad in checks if bad] + deadline + budget_errors(order if isinstance(order, dict) else {}) + lists


def sample_order():
    return {"id": "WO-20260101-001", "title": "example", "owner": "agent-a", "verifier": "agent-b", "deadline": "2999-01-01T00:00:00+00:00", "scope_in": ["x"], "scope_out": ["y"], "acceptance_criteria": ["evidence attached"], "budget": {"max_attempts": 3, "max_minutes": 60, "max_cost": 0}, "evidence_required": ["command output"], "stop_conditions": ["budget_exhausted"], "handoff_to": "agent-b"}


def self_test():
    good = sample_order()
    bad = dict(good, verifier="agent-a")
    assert validate(good) == [], validate(good)
    assert validate(bad), "owner==verifier must fail"
    print("guard self-test: PASS")
    return 0


def load_order(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, str(exc)


def finish(order, error):
    errors = ["cannot read work order: " + error] if error else validate(order)
    print("STOP: work order rejected\n" + "\n".join("- " + e for e in errors) if errors else "PASS: " + order["id"] + " may start (owner=" + order["owner"] + ", verifier=" + order["verifier"] + ", deadline=" + order["deadline"] + ")")
    return 1 if errors else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    return self_test() if argv == ["--self-test"] else finish(*load_order(argv[0])) if len(argv) == 1 else 2


if __name__ == "__main__":
    sys.exit(main())
