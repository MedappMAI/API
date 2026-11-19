from datetime import datetime

from pydantic import BaseModel, Field


class DatabaseInfoResponse(BaseModel):
    version: str = Field(description="Текущая версия базы данных")
    loaded_at: datetime = Field(description="Когда была загружена эта версия")
