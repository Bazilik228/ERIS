from classifier import classify
from knowledge_base import get_answer


def process_message(message):
    category = classify(message)

    if category == "question":
        answer = get_answer(message)

        if answer is None:
            return category, "Не удалось найти точный ответ. Уточните ваш вопрос."

        return category, answer

    elif category == "request":
        answer = get_answer(message)

        if answer is None:
            answer = "Необходимо уточнить характер неисправности."

        return category, answer + "\nДля решения проблемы требуется оформление заявки."

    elif category == "complaint":
        return category, "Для рассмотрения жалобы необходимо участие ответственного сотрудника."

    else:
        return category, "Уточните ваш запрос. Я специализируюсь на вопросах обслуживания студгородка «Вектор»."
