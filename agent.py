from classifier import classify
from knowledge_base import load_json, get_answer, render_answer
from ai_client import analyze_message


def process_message(message):
    if not message.strip():
        return "unknown", "Введите ваше обращение."

    answer = None
    result = None

    try:
        knowledge_base = load_json("knowledge_base.json")
        result = analyze_message(message, knowledge_base)
    except (OSError, ValueError, KeyError, TypeError):
        result = None

    if result is None:
        print("[ERIS] Активирован резервный режим.")
        category = classify(message)
        answer = get_answer(message)
    else:
        category = result["category"]
        knowledge_id = result["knowledge_id"]

        if knowledge_id is not None and category in ("question", "request"):
            try:
                campus = load_json("dormitories.json")

                for entry in knowledge_base:
                    if entry["id"] == knowledge_id:
                        answer = render_answer(entry["answer"], campus)
                        break
            except (OSError, ValueError, KeyError, TypeError):
                answer = None

    if category == "question":
        if answer is None:
            return category, "Не удалось найти точный ответ. Уточните ваш вопрос."

        return category, answer

    elif category == "request":
        if answer is None:
            answer = "Необходимо уточнить характер неисправности."

        return category, answer + "\nДля решения проблемы требуется оформление заявки."

    elif category == "complaint":
        return category, "Для рассмотрения жалобы необходимо участие ответственного сотрудника."

    else:
        return category, "Уточните ваш запрос. Я специализируюсь на вопросах обслуживания студгородка «Вектор»."
