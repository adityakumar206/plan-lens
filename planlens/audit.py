"""Audit log: one line per AI explanation, saved to data/audit_log.jsonl."""
import json
import os
from datetime import datetime, timezone

LOG_PATH = "data/audit_log.jsonl"


def log_event(event):
    """Append one event to the audit log, with a UTC timestamp."""
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    record = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event}
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def read_recent(n=10):
    """Return the most recent n events, newest first."""
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH, encoding="utf-8") as f:
        lines = f.readlines()[-n:]
    return [json.loads(line) for line in reversed(lines)]