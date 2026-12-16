"""Local resident accounts in the same SQLite database as conversations."""

from dataclasses import dataclass
from hashlib import pbkdf2_hmac
from hmac import compare_digest
import re
from secrets import token_bytes
from uuid import uuid4

from knowledge_base import load_json
from resident_store import session

LEGACY = {"iskra": "Искра", "signal": "Сигнал"}


@dataclass(frozen=True)
class Resident:
    id: str
    login: str
    name: str
    building: str
    floor: int  # Zero means the resident skipped the optional floor.


def password_hash(password, salt):
    return pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)


def details(name, building, floor):
    name = name.strip()
    if not re.fullmatch(r"[a-zA-Zа-яА-ЯёЁ][a-zA-Zа-яА-ЯёЁ0-9_-]{0,23}", name):
        raise ValueError("Введите вымышленное имя одним словом, до 24 символов. Начните с буквы.")
    choices = load_json("dormitories.json")["buildings"]
    dorm = next((b for b in choices if b["id"] == building), None)
    if dorm is None or not isinstance(floor, int) or not 0 <= floor <= dorm["floors"]:
        raise ValueError("Выберите корпус и допустимый этаж.")
    return name, building, floor


def demo_histories():
    with session() as db:
        used = {
            row[0] for row in db.execute("SELECT profile FROM owners UNION SELECT profile FROM threads")
        }
    return {key: title for key, title in LEGACY.items() if key in used}


def register(login, password, name, building, floor, legacy=None):
    login = login.strip().casefold()
    if not re.fullmatch(r"[a-zа-яё][a-zа-яё0-9_-]{2,23}", login):
        raise ValueError(
            "Логин должен начинаться с буквы. Допустимы 3–24 буквы, цифры, дефис или подчёркивание."
        )
    if len(password.strip()) < 8:
        raise ValueError("Придумайте пароль длиной от 8 символов.")
    user = Resident(uuid4().hex, login, *details(name, building, floor))
    salt = token_bytes(16)
    digest = password_hash(password, salt)
    with session(True) as db:
        if db.execute("SELECT 1 FROM accounts WHERE login=?", (login,)).fetchone():
            raise ValueError("Логин занят. Выберите другой или войдите в свой кабинет.")
        db.execute(
            "INSERT INTO accounts VALUES (?,?,?,?,?,?,?)",
            (user.id, login, user.name, building, floor, salt, digest),
        )
        if legacy:
            if legacy not in LEGACY:
                raise ValueError("Неизвестный учебный профиль.")
            # Move only the demo explicitly selected by the resident, once.
            args = (user.id, legacy)
            tickets = db.execute("UPDATE owners SET profile=? WHERE profile=?", args)
            chats = db.execute("UPDATE threads SET profile=? WHERE profile=?", args)
            if tickets.rowcount + chats.rowcount == 0:
                raise ValueError("Эту историю уже перенесли. Выберите пустой кабинет.")
            db.execute("UPDATE seen SET reader=? WHERE reader=?", args)
    return user


def sign_in(login, password):
    with session() as db:
        row = db.execute(
            "SELECT id, login, name, building, floor, salt, digest FROM accounts WHERE login=?",
            (login.strip().casefold(),),
        ).fetchone()
    digest = password_hash(password, row[5] if row else bytes(16))
    if not row or not compare_digest(digest, row[6]):
        raise ValueError("Проверьте логин и пароль.")
    return Resident(*row[:5])


def edit(user, name, building, floor):
    updated = Resident(user.id, user.login, *details(name, building, floor))
    with session(True) as db:
        db.execute(
            "UPDATE accounts SET name=?, building=?, floor=? WHERE id=?",
            (updated.name, updated.building, updated.floor, user.id),
        )
    return updated
