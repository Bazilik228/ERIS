"""Database connection, ticket locations and status transitions."""
import sqlite3
from datetime import datetime
from pathlib import Path
from contextlib import closing

from tickets import TICKETS_FILE

DATABASE = Path(TICKETS_FILE).with_name("portal.sqlite3")
STATES = {"pending": "В очереди", "active": "В работе", "done": "Выполнена", "closed": "Подтверждена жильцом"}
NEXT = {"pending": "active", "active": "done"}


def connect():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=3)
    db.execute("""CREATE TABLE IF NOT EXISTS places (
        ticket TEXT PRIMARY KEY, building TEXT NOT NULL, zone TEXT NOT NULL, subject TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS changes (
        ticket TEXT NOT NULL, state TEXT NOT NULL, changed TEXT NOT NULL,
        PRIMARY KEY(ticket, state))""")
    return db


def remember_place(ticket, building, zone, subject):
    with closing(connect()) as db, db:
        db.execute("INSERT OR IGNORE INTO places VALUES(?, ?, ?, ?)", (ticket, building, zone, subject))


def snapshot():
    with closing(connect()) as db:
        places = {ticket: (building, zone, subject)
                  for ticket, building, zone, subject in db.execute("SELECT ticket, building, zone, subject FROM places")}
        history = {}
        for ticket, state, changed in db.execute("SELECT * FROM changes ORDER BY rowid"):
            history.setdefault(ticket, []).append((state, changed))
        return places, history


def advance(ticket, previous):
    """Only allow advancing the state visible to the operator, once."""
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT state FROM changes WHERE ticket=? ORDER BY rowid DESC LIMIT 1", (ticket,)).fetchone()
        current = row[0] if row else "pending"
        if current == previous and current in NEXT:
            db.execute("INSERT INTO changes VALUES(?, ?, ?)",
                       (ticket, NEXT[current], datetime.now().astimezone().isoformat()))
