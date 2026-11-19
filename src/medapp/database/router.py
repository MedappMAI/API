from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, col, select

from medapp.db import get_session

from .models import Source
from .schemas import DatabaseInfoResponse

router = APIRouter(prefix="/database", tags=["База Данных"])


@router.get("/version", status_code=200, summary="Получить текущую версию базы данных")
def get_db_version(
    session: Annotated[Session, Depends(get_session)],
) -> DatabaseInfoResponse:
    statement = select(Source).order_by(col(Source.id).desc()).limit(1)
    last_item = session.exec(statement).first()

    if last_item is None:
        raise HTTPException(status_code=404, detail="No items found")
    if last_item.version is None or last_item.loaded_at is None:
        raise HTTPException(status_code=404, detail="Database version metadata is incomplete")
    return DatabaseInfoResponse(version=last_item.version, loaded_at=last_item.loaded_at)
