import json
import socket

from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


# Настройки API
API_URL = "http://185.246.118.249:8000"
CHECK_ENDPOINT = "/v1/interaction/check"

TIMEOUT = 15


class APIError(Exception):
    """Ошибка при обращении к API."""


def validate_objects(object_names: list[str]) -> list[str]:
    """
    Проверяет и нормализует список медицинских объектов.
    """

    if not isinstance(object_names, list):
        raise ValueError("Ожидается список медицинских объектов")

    if not object_names:
        raise ValueError("Список медицинских объектов не может быть пустым")

    if any(not isinstance(name, str) for name in object_names):
        raise ValueError("Все названия объектов должны быть строками")

    normalized_names = [name.strip() for name in object_names]

    if any(not name for name in normalized_names):
        raise ValueError("Названия медицинских объектов не могут быть пустыми")

    return normalized_names


def parse_error_response(error_body: str, status_code: int) -> str:
    """
    Анализирует тело HTTP-ошибки и формирует понятное сообщение.
    """

    try:
        error_data = json.loads(error_body)
    except json.JSONDecodeError:
        return f"Сервер вернул HTTP {status_code}: {error_body}"

    if not isinstance(error_data, dict):
        return f"Сервер вернул HTTP {status_code}: {error_body}"

    detail = error_data.get("detail", {})

    if isinstance(detail, dict):

        # Обработка отсутствующих объектов
        missing = detail.get("missing", [])

        if status_code == 404 and isinstance(missing, list) and missing:
            missing_names = ", ".join(
                str(name) for name in missing
            )

            return (
                "Следующие медицинские объекты не найдены "
                f"в базе данных: {missing_names}"
            )

        # Сообщение, предоставленное сервером
        message = detail.get("message")

        if isinstance(message, str) and message.strip():
            return f"Ошибка API: {message}"

    elif isinstance(detail, str) and detail.strip():
        return f"Ошибка API: {detail}"

    # Стандартные сообщения для HTTP-статусов
    status_messages = {
        400: "Некорректный запрос к серверу",
        401: "Необходима авторизация",
        403: "Доступ к ресурсу запрещён",
        404: "Запрашиваемый ресурс не найден",
        405: "Метод запроса не поддерживается",
        422: "Сервер не смог обработать переданные данные",
        429: "Слишком много запросов. Попробуйте позже",
        500: "Внутренняя ошибка сервера",
        502: "Сервер временно недоступен",
        503: "Сервис временно не работает",
        504: "Сервер не дождался ответа от другого сервиса"
    }

    message = status_messages.get(
        status_code,
        f"Неизвестная HTTP-ошибка: {status_code}"
    )

    return f"{message} (HTTP {status_code})"


def check_interactions(object_names: list[str]) -> dict:
    """
    Отправляет названия объектов в API
    и возвращает результат проверки взаимодействий.
    """

    # 1. Проверка входных данных
    object_names = validate_objects(object_names)

    # 2. Формирование GET-параметров
    params = urlencode([
        ("objects", name)
        for name in object_names
    ])

    url = f"{API_URL}{CHECK_ENDPOINT}?{params}"

    # 3. Создание HTTP-запроса
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "MedicalInteractionClient/1.0"
        },
        method="GET"
    )

    # 4. Отправка запроса и получение ответа
    try:
        with urlopen(request, timeout=TIMEOUT) as response:

            response_body = response.read().decode("utf-8")

            data = json.loads(response_body)

    except HTTPError as error:
        error_body = error.read().decode(
            "utf-8",
            errors="replace"
        )

        message = parse_error_response(
            error_body,
            error.code
        )

        raise APIError(message) from error

    except URLError as error:
        raise APIError(
            f"Не удалось подключиться к API: {error.reason}"
        ) from error

    except (TimeoutError, socket.timeout) as error:
        raise APIError(
            f"Превышено время ожидания ответа API ({TIMEOUT} секунд)"
        ) from error

    except UnicodeDecodeError as error:
        raise APIError(
            "Сервер вернул данные в неподдерживаемой кодировке"
        ) from error

    except json.JSONDecodeError as error:
        raise APIError(
            "Сервер вернул некорректный JSON"
        ) from error

    except ValueError as error:
        raise APIError(
            f"Некорректный HTTP-запрос: {error}"
        ) from error

    # 5. Проверка структуры ответа
    if not isinstance(data, dict):
        raise APIError(
            "Сервер вернул данные в неожиданном формате"
        )

    if "interactions" not in data:
        raise APIError(
            "В ответе сервера отсутствует поле interactions"
        )

    if not isinstance(data["interactions"], list):
        raise APIError(
            "Поле interactions должно содержать список"
        )

    # 6. Возвращение результата
    return data
