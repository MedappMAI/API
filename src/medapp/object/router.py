from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from medapp.db import get_session

from .models import Object, ObjectClass

router = APIRouter(prefix="/object", tags=["object"])


@router.get("/all", status_code=200)
def all_objects(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Object]:
    statement = select(Object)
    return session.exec(statement).all()


@router.get("/class/", status_code=200)
def object_class(
    *, session: Annotated[Session, Depends(get_session)], object_id: int
) -> Sequence[Object]:
    statement = (
        select(Object)
        .join(ObjectClass, col(ObjectClass.class_id) == col(Object.id))
        .where(ObjectClass.object_id == object_id)
    )
    return session.exec(statement).all()


@router.get("", status_code=200)
def get_own_object(*, session: Annotated[Session, Depends(get_session)], object_id: int) -> Object:
    statement = select(Object).where(Object.id == object_id)

    return session.exec(statement).one()
