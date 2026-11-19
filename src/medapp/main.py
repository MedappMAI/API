from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from medapp import __version__
from medapp.config import get_settings
from medapp.database import router as database
from medapp.db import create_db_and_tables
from medapp.interaction import router as interaction
from medapp.object import router as object


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    yield


def configure_routers() -> APIRouter:
    api_router = APIRouter()
    api_router.include_router(object.router)
    api_router.include_router(interaction.router)
    api_router.include_router(database.router)
    return api_router


def configure_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Справочник объектов и проверка лекарственных взаимодействий и аллергий.",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.include_router(configure_routers(), prefix=settings.api_prefix)
    ui_directory = Path(__file__).with_name("ui")
    index = (ui_directory / "index.html").read_text(encoding="utf-8")
    app.mount("/ui-assets", StaticFiles(directory=ui_directory), name="ui-assets")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def checker_ui(request: Request) -> str:
        endpoint = request.url_for("check_with_patient").path
        catalog = request.url_for("all_objects").path
        return index.replace("__CHECK_URL__", escape(endpoint, quote=True)).replace(
            "__CATALOG_URL__", escape(catalog, quote=True)
        )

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
