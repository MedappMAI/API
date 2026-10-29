from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from medapp.db import get_session

from .models import Object, ObjectClass

router = APIRouter(prefix="/interaction", tags=["interaction"])


@router.get("/all-objects", status_code=200)
def all_objects(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Object]:
    statement = select(Object)
    return session.exec(statement).all()


@router.get("/object-class/", status_code=200)
def object_class(
    *, session: Annotated[Session, Depends(get_session)], object_id: int
) -> Sequence[Object]:
    statement = (
        select(Object)
        .join(ObjectClass, col(ObjectClass.class_id) == col(Object.id))
        .where(ObjectClass.object_id == object_id)
    )
    return session.exec(statement).all()
