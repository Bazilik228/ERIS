"""Persistent local profiles, conversations and campus announcements."""

from contextlib import contextmanager
from datetime import datetime
import re
import time

from portal_store import connect
from safety import PERSONAL


@contextmanager
def session(write=False):
    db = connect()
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def stamp():
    return datetime.now().astimezone().isoformat()


def personal(text):
    return bool(re.search(PERSONAL, text.lower().replace("ё", "е")))


def initialize(legacy_ids):
    with session(True) as db:
        # Original table allowed each state only once, which prevented reopening.
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            db.execute("ALTER TABLE changes RENAME TO old_changes")
            db.execute(
                "CREATE TABLE changes(ticket TEXT NOT NULL, state TEXT NOT NULL, changed TEXT NOT NULL)"
            )
            db.execute("INSERT INTO changes SELECT ticket,state,changed FROM old_changes ORDER BY rowid")
            db.execute("DROP TABLE old_changes")
            db.execute("CREATE INDEX changes_ticket ON changes(ticket)")
            db.execute("PRAGMA user_version=1")
        for sql in (
            """CREATE TABLE IF NOT EXISTS accounts (
                id TEXT PRIMARY KEY, login TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
                building TEXT NOT NULL, floor INTEGER NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL)""",
            "CREATE TABLE IF NOT EXISTS owners(ticket TEXT PRIMARY KEY, profile TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS threads(id INTEGER PRIMARY KEY, profile TEXT NOT NULL, title TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY, thread INTEGER, author TEXT, body TEXT, ticket TEXT)",
            "CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, ticket TEXT, author TEXT, body TEXT, created TEXT)",
            "CREATE INDEX IF NOT EXISTS posts_ticket ON posts(ticket,id)",
            "CREATE TABLE IF NOT EXISTS seen(ticket TEXT, reader TEXT, last_id INTEGER, PRIMARY KEY(ticket,reader))",
            "CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, building TEXT, title TEXT, body TEXT, expires INTEGER)",
        ):
            db.execute(sql)
        db.executemany("INSERT OR IGNORE INTO owners VALUES(?, 'iskra')", ((n,) for n in legacy_ids))


def threads(profile):
    with session() as db:
        return list(
            db.execute("SELECT id,title FROM threads WHERE profile=? ORDER BY id DESC", (profile,))
        )


def start_turn(profile, thread, body):
    with session(True) as db:
        if thread is None:
            thread = db.execute(
                "INSERT INTO threads(profile,title) VALUES(?,?)", (profile, body[:56])
            ).lastrowid
        if not db.execute(
            "SELECT 1 FROM threads WHERE profile=? AND id=?", (profile, thread)
        ).fetchone():
            raise ValueError("Диалог принадлежит другому профилю.")
        db.execute("INSERT INTO turns(thread,author,body) VALUES(?,?,?)", (thread, "Вы", body))
        return thread


def transcript(profile, thread):
    with session() as db:
        return list(
            db.execute(
                """SELECT author,body,ticket FROM turns JOIN threads ON threads.id=turns.thread
            WHERE threads.profile=? AND threads.id=? ORDER BY turns.id""",
                (profile, thread),
            )
        )


def answer(thread, author, text, ticket, profile, place, request):
    with session(True) as db:
        db.execute(
            "INSERT INTO turns(thread,author,body,ticket) VALUES(?,?,?,?)",
            (thread, author, text, ticket),
        )
        if ticket:
            db.execute("INSERT OR IGNORE INTO owners VALUES(?,?)", (ticket, profile))
            db.execute("INSERT OR IGNORE INTO places VALUES(?,?,?,?)", (ticket, *place))
            db.execute(
                "INSERT INTO posts(ticket,author,body,created) VALUES(?,?,?,?)",
                (ticket, "resident", request, stamp()),
            )


def owned(profile):
    with session() as db:
        return [
            r[0]
            for r in db.execute(
                "SELECT ticket FROM owners WHERE profile=? ORDER BY rowid DESC", (profile,)
            )
        ]


def owner(ticket):
    with session() as db:
        row = db.execute("SELECT profile FROM owners WHERE ticket=?", (ticket,)).fetchone()
        return row[0] if row else None


def authorize(db, ticket, actor):
    if actor == "desk":
        return
    if not db.execute("SELECT 1 FROM owners WHERE ticket=? AND profile=?", (ticket, actor)).fetchone():
        raise ValueError("Заявка другого профиля.")


def unread(actor):
    incoming = "resident" if actor == "desk" else "desk"
    with session() as db:
        rows = db.execute(
            """SELECT p.ticket,COUNT(*) FROM posts p JOIN owners o ON o.ticket=p.ticket
            LEFT JOIN seen s ON s.ticket=p.ticket AND s.reader=?
            WHERE p.author=? AND p.id>COALESCE(s.last_id,0) AND (?='desk' OR o.profile=?)
            GROUP BY p.ticket""",
            (actor, incoming, actor, actor),
        )
        return dict(rows)


def thread_view(number, actor):
    with session() as db:
        authorize(db, number, actor)
        messages = list(
            db.execute("SELECT id,author,body,created FROM posts WHERE ticket=? ORDER BY id", (number,))
        )
        history = list(
            db.execute("SELECT state,changed FROM changes WHERE ticket=? ORDER BY rowid", (number,))
        )
        return messages, history


def mark_read(number, actor, last):
    with session(True) as db:
        authorize(db, number, actor)
        db.execute(
            """INSERT INTO seen VALUES(?,?,?) ON CONFLICT(ticket,reader)
            DO UPDATE SET last_id=MAX(last_id,excluded.last_id)""",
            (number, actor, last),
        )


def post(number, actor, body="", action=None):
    text = body.strip()
    if personal(text) or len(text) > 1000:
        raise ValueError("До 1000 символов, без личных данных.")
    if not text and action != "confirm":
        raise ValueError("Напишите сообщение.")
    with session(True) as db:
        authorize(db, number, actor)
        row = db.execute(
            "SELECT state FROM changes WHERE ticket=? ORDER BY rowid DESC LIMIT 1", (number,)
        ).fetchone()
        state = row[0] if row else "pending"
        if action in ("confirm", "reopen"):
            if actor == "desk" or state != "done":
                raise ValueError("Статус изменился. Обновите заявку.")
            new = "closed" if action == "confirm" else "active"
            db.execute("INSERT INTO changes VALUES(?,?,?)", (number, new, stamp()))
            text = "Ремонт подтверждён." if action == "confirm" else "Проблема осталась. " + text
        elif state in ("closed", "done"):
            raise ValueError("Для продолжения выберите действие по результату ремонта.")
        db.execute(
            "INSERT INTO posts(ticket,author,body,created) VALUES(?,?,?,?)",
            (number, "desk" if actor == "desk" else "resident", text, stamp()),
        )


def announcements(building=None):
    with session() as db:
        return list(
            db.execute(
                """SELECT id,building,title,body,expires FROM news
            WHERE expires>? AND (? IS NULL OR building='*' OR building=?) ORDER BY id DESC""",
                (int(time.time()), building, building),
            )
        )


def publish(building, title, body, expires):
    title, body = title.strip(), body.strip()
    if not title or not body:
        raise ValueError("Укажите заголовок и текст объявления.")
    if expires <= int(time.time()):
        raise ValueError("Выберите время окончания в будущем.")
    if personal(title + " " + body):
        raise ValueError("Уберите личные данные из объявления.")
    with session(True) as db:
        db.execute(
            "INSERT INTO news(building,title,body,expires) VALUES(?,?,?,?)",
            (building, title, body, expires),
        )


def withdraw(number):
    with session(True) as db:
        db.execute("UPDATE news SET expires=0 WHERE id=?", (number,))


def waiting_for_staff():
    with session() as db:
        return {
            r[0]
            for r in db.execute("""SELECT p.ticket FROM posts p JOIN
            (SELECT ticket,MAX(id) AS latest FROM posts GROUP BY ticket) last
            ON p.id=last.latest WHERE p.author='resident'""")
        }


def reply_inbox(profile):
    """Newest staff reply per owned ticket, with the unread count from the same snapshot."""
    with session() as db:
        return list(db.execute("""
            WITH replies AS (
                SELECT p.ticket, MAX(p.id) AS latest,
                       SUM(CASE WHEN p.id > COALESCE(s.last_id, 0) THEN 1 ELSE 0 END) AS unread
                FROM owners o JOIN posts p ON p.ticket = o.ticket
                LEFT JOIN seen s ON s.ticket = o.ticket AND s.reader = o.profile
                WHERE o.profile = ? AND p.author = 'desk'
                GROUP BY p.ticket
            )
            SELECT r.ticket, r.latest, p.body, p.created, r.unread, COALESCE(l.subject, '')
            FROM replies r JOIN posts p ON p.id = r.latest
            LEFT JOIN places l ON l.ticket = r.ticket
            ORDER BY (r.unread > 0) DESC, r.latest DESC
        """, (profile,)))
