# medapp

FastAPI-сервис.

## Быстрый старт

```bash
uv sync                          # создать .venv и поставить зависимости
cp .env.example .env
uv run pre-commit install        # подключить git-хуки
uv run fastapi dev src/medapp/main.py   # dev-сервер с автоперезагрузкой
```

Документация API: http://127.0.0.1:8000/docs

## Docker

```bash
mkdir -p data && cp interactions.db data/   # БД монтируется в контейнер из ./data
```

| Режим | Команда | Что происходит |
|-------|---------|----------------|
| Разработка | `docker compose up -d --build` | `compose.yaml` + `compose.override.yaml`: `./src` смонтирован, `--reload` |
| Сервер (prod) | `docker compose -f compose.yaml up -d --build` | только `compose.yaml`: код из образа, без reload, пользователь `app` |

API: http://127.0.0.1:8000/docs (порт хоста меняется через `MEDAPP_PUBLISHED_PORT`).
Зависимости (`pyproject.toml`, `uv.lock`) меняются только через пересборку: `--build`.

## Команды

| Задача        | Команда                              |
|---------------|--------------------------------------|
| Тесты         | `uv run pytest`                      |
| Линтер        | `uv run ruff check .`                |
| Форматирование| `uv run ruff format .`               |
| Типы          | `uv run mypy`                        |
| Все хуки      | `uv run pre-commit run --all-files`  |
| Запуск (prod) | `uv run medapp`                       |

## Структура

```
src/medapp/
├── main.py            # create_app(), точка входа
├── core/config.py     # настройки (pydantic-settings, префикс MEDAPP_)
└── api/
    ├── router.py      # корневой роутер
    └── routes/        # эндпоинты
tests/
```
