"""Answer a few campus questions locally without adding the account to an AI prompt."""

import re
from datetime import datetime

from agent import process_message
from event_log import create_case_id, log_event
from knowledge_base import normalize
from resident_store import announcements
from safety import check_message


def residence(user, dorm):
    floor = f", этаж {user.floor}" if user.floor else ""
    return f"корпус «{dorm['name']}»{floor}"


def name_question(message):
    return normalize(message) in ("как меня зовут", "какое у меня имя", "мое имя")


def campus_answer(message, user, dorm):
    query = normalize(message)
    action = check_message(message)
    # Asking for one's display name is safe. Giving personal data still goes to the filter.
    if action in (None, "personal") and name_question(message):
        return f"В вашем кабинете указано имя «{user.name}»."
    if action or not dorm:
        return None
    if query in ("привет", "здравствуй", "здравствуйте", "добрый день"):
        return f"Здравствуйте, {user.name}! Чем помочь в общежитии?"
    if query in (
        "где я живу",
        "в каком корпусе я живу",
        "какой у меня корпус",
        "мой корпус",
        "какой мой корпус",
        "какой у меня этаж",
        "на каком этаже я живу",
        "мой этаж",
        "кто я",
    ):
        extra = " Этаж можно добавить в кабинете." if not user.floor else ""
        return f"{user.name}, у вас указан {residence(user, dorm)}.{extra}"

    # Match the entire question. Breakdowns, complaints and multi-part requests
    # should follow the usual classification and ticket workflow.
    query = re.sub(r"^(?:подскажи|скажи|покажи|напомни)(?: пожалуйста)? ", "", query)
    query = re.sub(
        r" (?:пожалуйста|у нас|у меня|в (?:моем |нашем )?(?:корпусе|общежитии)|моего корпуса)$",
        "",
        query,
    )
    network = r"(?:wi fi|wifi|вайфай|вай фай|сеть|беспроводная сеть)"
    if re.fullmatch(
        rf"(?:(?:какой|какая|как называется|название|имя|как подключиться к) )?"
        rf"(?:(?:у меня|у нас|моя|мой|наша|наш|сеть|сети) )*{network}",
        query,
    ):
        return f"{user.name}, в корпусе «{dorm['name']}» выберите сеть {dorm['wifi']}."
    if re.fullmatch(
        r"(?:(?:кто|как зовут|какой|какой у меня|дай) )?"
        r"(?:(?:у нас|у меня|мой|наш|номер|телефон|контакт|контакты|внутренний номер|моего|нашего) )*комендант(?:а)?",
        query,
    ):
        return (
            f"{user.name}, комендант корпуса «{dorm['name']}» — {dorm['manager']}. "
            f"Внутренний номер — {dorm['phone']}."
        )
    if query in (
        "объявления",
        "новости",
        "что нового",
        "какие новости",
        "какие у нас новости",
        "какие новости у нас",
        "какие объявления",
        "есть ли объявления",
        "есть новости",
        "есть ли новости",
    ):
        notices = announcements(dorm["id"])
        if not notices:
            return f"{user.name}, для корпуса «{dorm['name']}» сейчас нет активных объявлений."
        items = []
        for _, _, title, body, expires in notices[:5]:
            end = datetime.fromtimestamp(expires).strftime("%d.%m %H:%M")
            summary = " ".join((title + " — " + body).split())
            items.append(f"• {summary} (до {end})")
        return f"{user.name}, последние объявления для корпуса «{dorm['name']}»\n" + "\n".join(items)
    return None


def resident_message(message, user, dorm):
    reply = campus_answer(message, user, dorm)
    if reply is None:
        return process_message(message)
    case = create_case_id()
    log_event(case, "received")
    log_event(case, "completed", "question", "answered")
    return "question", reply
