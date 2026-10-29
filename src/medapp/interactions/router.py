from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from medapp.db import get_session

from .models import Objects

router = APIRouter(prefix="/interaction", tags=["interaction"])


@router.get("/status", status_code=200)
async def interaction() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/all_objects", status_code=200)
def all_objects(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Objects]:
    statement = select(Objects)
    return session.exec(statement).all()
