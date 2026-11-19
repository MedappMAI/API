from datetime import datetime

from sqlmodel import Field, SQLModel


class Source(SQLModel, table=True):
    __tablename__ = "source"

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(unique=True)
    license: str | None = None
    version: str | None = None
    loaded_at: datetime | None = Field(default=None)
