from event_log import create_case_id, log_event
from classifier import classify
from knowledge_base import load_json, find_entry, render_answer
from ai_client import analyze_message
from tickets import create_ticket
from safety import check_message


def queue_ticket(category, topic, knowledge_id, answer):
    try:
        ticket = create_ticket(category, topic, knowledge_id)
    except OSError:
        return category, answer + "\nНе удалось сохранить заявку. Обратитесь к ответственному сотруднику."

    return category, (
        answer
        + "\nОбращение зарегистрировано в локальной очереди."
        + f"\nНомер заявки: {ticket['id']}"
        + "\nСтатус: ожидает рассмотрения."
    )


def _process_message(message, case_id):
    action = check_message(message)
    if action == "danger":
        return queue_ticket(
            "request", "emergency", None,
            "Возможна опасная ситуация. Не ждите рассмотрения заявки: "
            "обратитесь в экстренные службы или к дежурному сотруднику."
        )
    if action == "empty":
        return "unknown", "Введите ваше обращение."
    if action == "too_long":
        return "unknown", "Сократите обращение до 1000 символов."
    if action == "personal":
        return "unknown", "Не указывайте персональные данные. Опишите проблему без них."
    if action == "blocked":
        return "unknown", "Не могу выполнить этот запрос. Опишите проблему с обслуживанием общежития."
    if action == "human":
        return queue_ticket(
            "request", "human_support", None,
            "Для рассмотрения обращения требуется участие сотрудника."
        )

    answer = None
    entry = None
    result = None
    knowledge_base = []

    try:
        knowledge_base = load_json("knowledge_base.json")
        result = analyze_message(message, knowledge_base)
    except (OSError, ValueError, KeyError, TypeError):
        result = None

    if result is None:
        print("[ERIS] Активирован резервный режим.")
        log_event(case_id, "fallback", action="ai_unavailable")
        category = classify(message)
        entry = find_entry(message, knowledge_base)
    else:
        category = result["category"]
        knowledge_id = result["knowledge_id"]

        for item in knowledge_base:
            if item["id"] == knowledge_id:
                entry = item
                break

    if entry is not None and category in ("question", "request"):
        try:
            campus = load_json("dormitories.json")
            answer = render_answer(entry["answer"], campus)
        except (OSError, ValueError, KeyError, TypeError):
            answer = None

    if category == "question":
        if answer is None:
            return queue_ticket(
                category, entry["category"] if entry else "unknown",
                entry["id"] if entry else None,
                "В базе знаний недостаточно информации. Требуется рассмотрение специалистом."
            )

        return category, answer

    elif category in ("request", "complaint"):
        topic = entry["category"] if entry is not None else "unknown"
        knowledge_id = entry["id"] if entry is not None else None

        if category == "complaint":
            answer = "Для рассмотрения жалобы необходимо участие ответственного сотрудника."
        elif answer is None:
            answer = "Необходимо уточнить характер неисправности."

        return queue_ticket(category, topic, knowledge_id, answer)

    else:
        return category, "Уточните ваш запрос. Я специализируюсь на вопросах обслуживания студгородка «Вектор»."

def process_message(message):
    case_id = create_case_id()

    log_event(case_id, "received")

    category, answer = _process_message(message, case_id)

    if "Не удалось сохранить заявку" in answer:
        action = "ticket_error"
    elif "Обращение зарегистрировано" in answer:
        action = "escalated"
    elif category == "unknown":
        action = "refused"
    else:
        action = "answered"

    log_event(case_id, "completed", category, action)

    return category, answer