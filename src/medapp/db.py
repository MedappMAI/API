from collections.abc import Iterator

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from medapp.config import get_settings


def configure_engine() -> Engine:
    sqlite_url = f"sqlite:///{get_settings().db_path}"

    connect_args = {"check_same_thread": False}
    return create_engine(sqlite_url, connect_args=connect_args)


engine = configure_engine()


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
