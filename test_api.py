
import json
from time import perf_counter
from ai_client import analyze_message

with open("data/knowledge_base.json", encoding="utf-8") as file:
    knowledge_base = json.load(file)

while True:
    message = input("Вы: ")

    if message == "/exit":
        break

    start = perf_counter()

    result = analyze_message(message, knowledge_base)

    print("Результат:", result)
    print(f"Время ответа: {perf_counter() - start:.2f} сек.")
