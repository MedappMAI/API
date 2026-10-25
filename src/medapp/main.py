from fastapi import APIRouter, FastAPI

from medapp import __version__
from medapp.config import get_settings
from medapp.interactions import router as interactions


def get_api_router() -> APIRouter:
    api_router = APIRouter()
    api_router.include_router(interactions.router)
    return api_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=__version__, debug=settings.debug)
    app.include_router(get_api_router(), prefix=settings.api_prefix)
    return app


app = create_app()


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("medapp.main:app", host=settings.host, port=settings.port, reload=settings.debug)
