from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI

from medapp import __version__
from medapp.config import get_settings
from medapp.db import create_db_and_tables
from medapp.interaction import router as interaction
from medapp.object import router as object


class MedApp(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is not None:
            return self.openapi_schema
        schema = super().openapi()
        for path in schema["paths"].values():
            for operation in path.values():
                for response in operation.get("responses", {}).values():
                    match response.get("description"):
                        case "Successful Response":
                            response["description"] = "Успешный ответ"
                        case "Validation Error":
                            response["description"] = "Ошибка проверки данных запроса"
        schemas = schema.get("components", {}).get("schemas", {})
        if "HTTPValidationError" in schemas:
            error = schemas["HTTPValidationError"]
            error["title"] = "Ошибки проверки запроса"
            error["properties"]["detail"]["title"] = "Подробности"
        if "ValidationError" in schemas:
            error = schemas["ValidationError"]
            error["title"] = "Ошибка проверки"
            for field, title in {
                "loc": "Место ошибки",
                "msg": "Сообщение",
                "type": "Тип ошибки",
                "input": "Входное значение",
                "ctx": "Контекст",
            }.items():
                if field in error["properties"]:
                    error["properties"][field]["title"] = title
        return schema


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    yield


def configure_routers() -> APIRouter:
    api_router = APIRouter()
    api_router.include_router(object.router)
    api_router.include_router(interaction.router)
    return api_router


def configure_app() -> FastAPI:
    settings = get_settings()
    app = MedApp(
        title=settings.app_name,
        version=__version__,
        description="Справочник объектов и проверка лекарственных взаимодействий и аллергий.",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.include_router(configure_routers(), prefix=settings.api_prefix)
    return app


app = configure_app()


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "medapp.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
