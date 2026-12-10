
import json
from pathlib import Path
from datetime import datetime
from uuid import uuid4

TICKETS_FILE = Path(__file__).resolve().parent / "data" / "tickets.jsonl"


def create_ticket(category, topic, knowledge_id=None):
    ticket = {
        "id": str(uuid4()),
        "created_at": datetime.now().astimezone().isoformat(),
        "category": category,
        "topic": topic,
        "knowledge_id": knowledge_id,
        "status": "pending"
    }

    TICKETS_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(TICKETS_FILE, "a", encoding="utf-8") as file:
        file.write(json.dumps(ticket, ensure_ascii=False) + "\n")

    return ticket


def get_tickets():
    if not TICKETS_FILE.exists():
        return []

    with open(TICKETS_FILE, "r", encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]
