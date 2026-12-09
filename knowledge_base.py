import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


def load_json(filename):
    with open(DATA_DIR / filename, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize(text):
    text = text.lower().replace("ё", "е")
    return " ".join(re.findall(r"[^\W_]+", text))


def render_answer(template, campus):
    def replace_value(match):
        value = campus

        for key in match.group(1).split("."):
            value = value[key]

        return str(value)

    return re.sub(
        r"\{([a-z_]+(?:\.[a-z_]+)*)\}",
        replace_value,
        template
    )


def find_entry(message, knowledge_base):
    message = normalize(message)

    if not message:
        return None

    for entry in knowledge_base:
        if message == normalize(entry["question"]):
            return entry

    best_entry = None
    best_score = 0

    for entry in knowledge_base:
        score = 0

        for keyword in entry["keywords"]:
            keyword = normalize(keyword)

            if keyword and f" {keyword} " in f" {message} ":
                score = max(score, len(keyword.split()))

        if score > best_score:
            best_score = score
            best_entry = entry

        elif score == best_score and score > 0:
            best_entry = None

    return best_entry


def get_answer(message):
    try:
        knowledge_base = load_json("knowledge_base.json")
        campus = load_json("dormitories.json")

        entry = find_entry(message, knowledge_base)

        if entry is None:
            return None

        return render_answer(entry["answer"], campus)

    except (OSError, ValueError, KeyError, TypeError):
        return None


if __name__ == "__main__":
    while True:
        message = input("Вы: ")

        if message.strip().lower() == "/exit":
            break

        answer = get_answer(message)

        print("ERIS:", answer or "Нужна дополнительная информация.")
