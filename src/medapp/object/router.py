from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from medapp.db import get_session

from .models import Object, ObjectClass

router = APIRouter(prefix="/object", tags=["Объекты"])


@router.get("/all", status_code=200, summary="Список объектов")
def all_objects(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Object]:
    """Возвращает все объекты из справочника."""
    statement = select(Object)
    return session.exec(statement).all()


@router.get("/class/", status_code=200, summary="Классы объекта")
def object_class(
    *,
    session: Annotated[Session, Depends(get_session)],
    object_id: Annotated[int, Query(description="Идентификатор объекта")],
) -> Sequence[Object]:
    """Возвращает классы, к которым относится указанный объект."""
    statement = (
        select(Object)
        .join(ObjectClass, col(ObjectClass.class_id) == col(Object.id))
        .where(ObjectClass.object_id == object_id)
    )
    return session.exec(statement).all()


@router.get("", status_code=200, summary="Получить объект")
def get_own_object(
    *,
    session: Annotated[Session, Depends(get_session)],
    object_id: Annotated[int, Query(description="Идентификатор объекта")],
) -> Object:
    """Возвращает объект по его идентификатору."""
    statement = select(Object).where(Object.id == object_id)

    return session.exec(statement).one()
