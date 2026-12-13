import json
from collections import Counter

from agent import process_message
from event_log import LOG_PATH


def build_report(log_path=LOG_PATH):
    completed_cases = {}

    try:
        with open(log_path, "r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    return f"Не удалось построить отчёт. Некорректный JSON в строке {line_number}."

                if not isinstance(event, dict):
                    return f"Не удалось построить отчёт. В строке {line_number} ожидалось событие."

                if event.get("activity") != "completed":
                    continue

                case_id = event.get("case_id")
                category = event.get("category")
                action = event.get("action")
                if not all(isinstance(value, str) and value for value in (case_id, category, action)):
                    return f"Не удалось построить отчёт. Неполное событие в строке {line_number}."

                completed_cases[case_id] = (category, action)
    except FileNotFoundError:
        return "Журнал пока не создан. Обработанных обращений нет."
    except (OSError, UnicodeError) as error:
        return f"Не удалось прочитать журнал: {error}"

    counts = Counter(category for category, _ in completed_cases.values())
    escalated = sum(action == "escalated" for _, action in completed_cases.values())

    category_labels = {
        "question": "Вопросы",
        "request": "Заявки",
        "complaint": "Жалобы",
        "unknown": "Неопознанные обращения",
    }
    categories = [f"{label}: {counts[category]}" for category, label in category_labels.items()]
    other_count = sum(counts.values()) - sum(counts[category] for category in category_labels)
    if other_count:
        categories.append(f"Другие категории: {other_count}")

    return "\n".join([
        "Сводка по обращениям",
        f"Всего обработано: {len(completed_cases)}",
        *categories,
        f"Передано сотруднику: {escalated}",
    ])


def main():
    print("=" * 50)
    print("E.R.I.S. — Error Reporting & Incident System")
    print("Студенческий городок «Вектор»")
    print("Демонстрационный режим")
    print("Введите /report для сводки или /exit для завершения работы")
    print("=" * 50)

    while True:
        message = input("\nВы: ").strip()

        if message.lower() == "/exit":
            print("ERIS: Завершение работы.")
            break

        if message.lower() == "/report":
            print(build_report())
            continue

        if not message:
            continue

        category, answer = process_message(message)

        print(f"[CATEGORY: {category.upper()}]")
        print(f"ERIS: {answer}")


if __name__ == "__main__":
    main()
