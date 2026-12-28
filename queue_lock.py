#!/usr/bin/env python3
"""Queue lock for the closed-loop agent rules (de-identified).

One holder at a time. Takeover only after expiry; release on
close/stop/escalate. Stdlib only.

Usage:
    python3 queue_lock.py acquire --owner <owner> --work-order <id> [--ttl-minutes 120]
    python3 queue_lock.py release --owner <owner>
    python3 queue_lock.py status
    python3 queue_lock.py --self-test
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_LOCK = ".agent-loop.lock.json"


def now():
    return datetime.now(timezone.utc)


def read_lock(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def is_expired(lock, at=None):
    try:
        return datetime.fromisoformat(lock["expires_at"]) <= (at or now())
    except (KeyError, TypeError, ValueError):
        return True


def create_lock(path, owner, work_order, ttl_minutes, takeover):
    started = now()
    lock = {"owner": owner, "work_order": work_order, "acquired_at": started.isoformat(), "expires_at": (started + timedelta(minutes=ttl_minutes)).isoformat(), "takeover": takeover}
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return lock, "acquired"


def acquire(path, owner, work_order, ttl_minutes=120):
    existing = read_lock(path)
    held = bool(existing) and not is_expired(existing)
    mine = held and existing.get("owner") == owner
    return (existing, "already-held") if mine else (existing, "held-by-other") if held else create_lock(path, owner, work_order, ttl_minutes, bool(existing))


def do_release(path):
    Path(path).unlink(missing_ok=True)
    return "released"


def release(path, owner):
    existing = read_lock(path)
    held = bool(existing) and existing.get("owner") != owner and not is_expired(existing)
    return "no-lock" if not existing else "held-by-other" if held else do_release(path)


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / DEFAULT_LOCK)
        lock, state = acquire(path, "agent-a", "WO-20260101-001")
        assert state == "acquired" and lock["owner"] == "agent-a"
        _, state = acquire(path, "agent-b", "WO-20260101-002")
        assert state == "held-by-other"
        assert release(path, "agent-b") == "held-by-other"
        assert release(path, "agent-a") == "released"
        assert read_lock(path) is None
        print("queue_lock self-test: PASS")
        return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Closed-loop queue lock")
    parser.add_argument("command", choices=["acquire", "release", "status"])
    parser.add_argument("--owner")
    parser.add_argument("--work-order")
    parser.add_argument("--ttl-minutes", type=int, default=120)
    parser.add_argument("--lock-file", default=DEFAULT_LOCK)
    return parser.parse_args(argv)


def run_status(args):
    lock = read_lock(args.lock_file)
    print(json.dumps(lock, ensure_ascii=False) if lock else "no lock")
    return 0


def run_acquire(args):
    lock, state = acquire(args.lock_file, args.owner, args.work_order, args.ttl_minutes)
    print(state + ": " + json.dumps(lock, ensure_ascii=False))
    return 0 if state in ("acquired", "already-held") else 1


def run_release(args):
    state = release(args.lock_file, args.owner)
    print(state)
    return 0 if state in ("released", "no-lock") else 1


def stop(message):
    print("STOP: " + message)
    return 1


def dispatch(args):
    bad_owner = not args.owner or "<" in args.owner
    bad_order = args.command == "acquire" and (not args.work_order or "<" in args.work_order)
    return run_status(args) if args.command == "status" else stop("--owner must be a real value") if bad_owner else stop("--work-order must be a real value") if bad_order else run_acquire(args) if args.command == "acquire" else run_release(args)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    return self_test() if argv == ["--self-test"] else dispatch(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
