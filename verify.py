import argparse
import hashlib
import json

from event_log import LOG_PATH


def find_error(log_path):
    expected_prev_hash = "0" * 64

    with open(log_path, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                return f"Строка {line_number}: некорректный JSON."

            if not isinstance(event, dict) or "hash" not in event or "prev_hash" not in event:
                return f"Строка {line_number}: нужны поля hash и prev_hash."

            if event["prev_hash"] != expected_prev_hash:
                return f"Строка {line_number}: неверный prev_hash, цепочка разорвана."

            saved_hash = event.pop("hash")
            payload = json.dumps(event, sort_keys=True).encode("utf-8")
            actual_hash = hashlib.sha256(payload).hexdigest()
            if saved_hash != actual_hash:
                return f"Строка {line_number}: хэш события не совпадает."

            expected_prev_hash = actual_hash

    return None


def main():
    parser = argparse.ArgumentParser(description="Проверка хэш-цепочки журнала ERIS.")
    parser.add_argument("log_path", nargs="?", default=LOG_PATH, help="Путь к журналу JSONL")
    args = parser.parse_args()

    try:
        error = find_error(args.log_path)
    except (OSError, UnicodeError) as exc:
        print(f"Не удалось прочитать журнал: {exc}")
        return 2

    if error is not None:
        print(error)
        return 1

    print("Журнал цел.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
