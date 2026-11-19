
import json

from backend import check_interactions, APIError


def get_user_input() -> list[str]:
    """Получает и проверяет список медицинских объектов."""

    print("\nВведите названия медицинских объектов в формате JSON.")
    print('Пример: ["Варфарин", "Ибупрофен"]')

    while True:
        user_input = input("\n> ").strip()

        if not user_input:
            print("Ошибка: вы ничего не ввели. Попробуйте ещё раз.")
            continue

        try:
            payload = json.loads(user_input)
        except json.JSONDecodeError:
            print("Ошибка: некорректный формат JSON.")
            print('Пример правильного ввода: ["Варфарин", "Ибупрофен"]')
            continue

        if not isinstance(payload, list):
            print("Ошибка: необходимо ввести JSON-массив.")
            print('Пример: ["Парацетамол", "Ибупрофен"]')
            continue

        if not payload:
            print("Ошибка: список объектов не может быть пустым.")
            continue

        if any(not isinstance(item, str) for item in payload):
            print("Ошибка: все элементы списка должны быть строками.")
            continue

        if any(not item.strip() for item in payload):
            print("Ошибка: названия объектов не должны быть пустыми.")
            continue

        payload = [item.strip() for item in payload]

        return payload


def print_results(data: dict) -> None:
    """Выводит результаты проверки взаимодействий."""

    interactions = data.get("interactions")

    if not isinstance(interactions, list):
        print("Ошибка: сервер вернул данные в неожиданном формате.")
        return

    if not interactions:
        print("\nВ ответе API взаимодействий не найдено.")
        print("Это не гарантирует отсутствие риска.")
        return

    print(f"\nНайдено взаимодействий: {len(interactions)}\n")

    for number, item in enumerate(interactions, start=1):

        if not isinstance(item, dict):
            print(f"Взаимодействие №{number}: некорректные данные.")
            continue

        first = item.get("first_object", {})
        second = item.get("second_object", {})
        interaction = item.get("interaction", {})

        if not all(isinstance(obj, dict) for obj in
                   (first, second, interaction)):
            print(f"Взаимодействие №{number}: неполные данные.")
            continue

        print(f"Взаимодействие №{number}")
        print(f"Тип: {item.get('kind', 'не указан')}")
        print(f"Первый объект: {first.get('name', 'не указан')}")
        print(f"Второй объект: {second.get('name', 'не указан')}")
        print(f"Уровень опасности: {interaction.get('level', 'не указан')}")
        print(f"Комментарий: {interaction.get('comment', 'не указан')}")

        participants = item.get("participants", [])

        if isinstance(participants, list) and participants:
            names = [
                obj.get("name", "не указан")
                for obj in participants
                if isinstance(obj, dict)
            ]

            if names:
                print("Участники:", ", ".join(names))

        reasons = item.get("patient_reasons", [])

        if isinstance(reasons, list) and reasons:
            print("Причины:", "; ".join(map(str, reasons)))

        print("-" * 50)


def main():
    print("=" * 55)
    print("       СИСТЕМА ПРОВЕРКИ ВЗАИМОДЕЙСТВИЙ")
    print("=" * 55)

    while True:
        try:
            payload = get_user_input()

            print("\nОтправляем запрос к API...")

            result = check_interactions(payload)

            print("\nОтвет от API успешно получен!")
            print_results(result)

            print("\nПроверка завершена.")

        except APIError as error:
            print(f"\nОшибка при обращении к API: {error}")

        except ValueError as error:
            print(f"\nОшибка ввода: {error}")

        except KeyboardInterrupt:
            print("\n\nРабота программы остановлена.")
            break

        except EOFError:
            print("\n\nВвод завершён. Работа программы остановлена.")
            break

        print("\n" + "=" * 55)

        try:
            answer = input("Проверить другие препараты? (да/нет): ")
        except (KeyboardInterrupt, EOFError):
            print("\nРабота программы остановлена.")
            break

        if answer.strip().lower() not in ("да", "д", "yes", "y"):
            print("\nСпасибо за использование программы!")
            break


if __name__ == "__main__":
    main()
