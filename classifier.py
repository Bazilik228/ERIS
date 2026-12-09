from knowledge_base import normalize, load_json, find_entry


COMPLAINT_MARKERS = [
    "жалоба", "жаловаться", "игнорируют",
    "никто не отвечает", "никто не чинит",
    "никто не ремонтирует", "никто не решает",
    "до сих пор не", "уже неделю", "уже месяц"
]

REQUEST_MARKERS = [
    "почините", "починить", "отремонтируйте",
    "вызовите", "оформите заявку", "создать заявку",
    "оставить заявку", "прошу заменить", "пришлите мастера"
]

QUESTION_STARTS = (
    "как", "где", "когда", "почему", "куда",
    "кому", "к кому", "какой", "какая", "какие", "какое",
    "сколько", "можно ли", "что делать", "кто"
)

PROBLEM_MARKERS = [
    "не работает", "не работают", "плохо работает",
    "сломался", "сломалась", "сломалось", "сломались",
    "пропал", "пропала", "отключился", "отключилась",
    "нет света", "нет горячей воды", "течет", "мешает спать"
]

TOPIC_MARKERS = [
    "общежитие", "общежитии", "общежития",
    "корпус", "корпусе", "комендант",
    "интернет", "вайфай", "wi-fi", "wifi",
    "розетка", "розетку", "батарея", "отопление",
    "кран", "труба", "проводка", "заявка", "заявку",
    "стиральная машина", "сосед", "мебель", "свет",
    "комендантов", "коменданта", "коменданту",
    "диван", "дивана", "диваны",
    "кровать", "шкаф", "стул", "стол"
]


def has_marker(text, markers):
    return any(
        f" {normalize(marker)} " in f" {text} "
        for marker in markers
    )


def classify(message):
    text = normalize(message)

    if not text:
        return "unknown"

    try:
        entry = find_entry(
            text,
            load_json("knowledge_base.json")
        )
    except (OSError, ValueError, KeyError, TypeError):
        entry = None

    relevant = entry is not None or has_marker(text, TOPIC_MARKERS)

    if not relevant:
        return "unknown"

    if has_marker(text, COMPLAINT_MARKERS):
        return "complaint"

    if has_marker(text, REQUEST_MARKERS):
        return "request"

    if text.startswith(tuple(start + " " for start in QUESTION_STARTS)):
        return "question"

    if has_marker(text, PROBLEM_MARKERS):
        return "request"

    if entry is not None:
        return "question"

    return "unknown"


if __name__ == "__main__":
    while True:
        message = input("Вы: ")

        if message.strip().lower() == "/exit":
            break

        print("Категория:", classify(message))
