def get_response(message):
    return "Ваше обращение получено."


def main():
    print("Добро пожаловать в DormFix AI!")
    print("Техническая поддержка студенческого общежития.")
    print("Для завершения работы введите /exit.")

    while True:
        message = input("\nВы: ").strip()

        if message.lower() == "/exit":
            print("DormFix AI: До свидания!")
            break

        response = get_response(message)
        print("DormFix AI:", response)


if __name__ == "__main__":
    main()