
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "http://185.246.118.249:8000"
CHECK_ENDPOINT = "/v1/interaction/check"


class APIError(Exception):
    """Ошибка при обращении к API."""


def check_interactions(object_names: list[str]) -> dict:
    """
    Отправляет названия объектов в API
    и возвращает результат проверки.
    """

    if not isinstance(object_names, list) or not object_names:
        raise ValueError("Нужно передать непустой список объектов")

    if any(
        not isinstance(name, str) or not name.strip()
        for name in object_names
    ):
        raise ValueError("Названия объектов должны быть непустыми строками")

    # FastAPI ожидает повторяющийся параметр objects:
    # ?objects=Варфарин&objects=Ибупрофен
    params = urlencode([
        ("objects", name.strip())
        for name in object_names
    ])

    url = f"{API_URL}{CHECK_ENDPOINT}?{params}"

    request = Request(
        url,
        headers={"Accept": "application/json"},
        method="GET"
    )

    try:
        with urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))

    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise APIError(
            f"Сервер вернул HTTP {error.code}: {error_body}"
        ) from error

    except URLError as error:
        raise APIError(
            f"Не удалось подключиться к API: {error.reason}"
        ) from error

    except TimeoutError as error:
        raise APIError("Превышено время ожидания ответа API") from error

    except json.JSONDecodeError as error:
        raise APIError("Сервер вернул некорректный JSON") from error

    if not isinstance(data, dict) or "interactions" not in data:
        raise APIError("Неожиданный формат ответа API")

    return data
