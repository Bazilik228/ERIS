from agent import process_message


def main():
    print("=" * 50)
    print("E.R.I.S. — Error Reporting & Incident System")
    print("Студенческий городок «Вектор»")
    print("Демонстрационный режим")
    print("Введите /exit для завершения работы")
    print("=" * 50)

    while True:
        message = input("\nВы: ").strip()

        if message.lower() == "/exit":
            print("ERIS: Завершение работы.")
            break

        if not message:
            continue

        category, answer = process_message(message)

        print(f"[CATEGORY: {category.upper()}]")
        print(f"ERIS: {answer}")


if __name__ == "__main__":
    main()
