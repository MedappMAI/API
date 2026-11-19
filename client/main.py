
import json

from backend import check_interactions, APIError


def print_results(data: dict) -> None:
    interactions = data["interactions"]

    if not interactions:
        print("\nОпасных взаимодействий не найдено.")
        return

    print(f"\nНайдено взаимодействий: {len(interactions)}\n")

    for number, item in enumerate(interactions, start=1):
        first = item["first_object"]
        second = item["second_object"]
        interaction = item["interaction"]

        print(f"Взаимодействие №{number}")
        print(f"Тип: {item.get('kind', 'не указан')}")
        print(f"Первый объект: {first['name']}")
        print(f"Второй объект: {second['name']}")
        print(f"Уровень опасности: {interaction['level']}")
        print(f"Комментарий: {interaction['comment']}")

        participants = item.get("participants", [])
        if participants:
            names = [obj["name"] for obj in participants]
            print("Участники:", ", ".join(names))

        reasons = item.get("patient_reasons", [])
        if reasons:
            print("Причины:", "; ".join(reasons))

        print("-" * 50)


def main():
    print("Введите JSON-массив медицинских объектов:")
    print('Например: ["Варфарин", "Ибупрофен"]')

    try:
        user_input = input("\n> ")
        payload = json.loads(user_input)

        if not isinstance(payload, list):
            raise ValueError("Ожидается JSON-массив")

        print("\nОтправляем запрос к API...")

        result = check_interactions(payload)

        print("\nПолучен ответ от API!")
        print_results(result)

    except json.JSONDecodeError as error:
        print(f"Ошибка JSON: {error}")

    except (ValueError, APIError) as error:
        print(f"Ошибка: {error}")

    except KeyboardInterrupt:
        print("\nПрограмма остановлена.")


if __name__ == "__main__":
    main()
