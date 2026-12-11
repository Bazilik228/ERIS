import json
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4


LOG_PATH = Path(__file__).resolve().parent / "data" / "events.jsonl"


def create_case_id():
    return uuid4().hex


def log_event(case_id, activity, category=None, action=None):
    event = {
        "case_id": case_id,
        "activity": activity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "category": category,
        "action": action
    }

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(LOG_PATH, "a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")

    return event