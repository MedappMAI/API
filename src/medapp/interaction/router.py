from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from medapp.db import get_session
from medapp.object.models import Object

from .models import Interaction, InteractionObject

router = APIRouter(prefix="/interaction", tags=["interaction"])


@router.get("/all", status_code=200)
def all_interactions(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Interaction]:
    statement = select(Interaction)
    return session.exec(statement).all()


@router.get("/objects/", status_code=200)
def interaction_objects(
    *, session: Annotated[Session, Depends(get_session)], interaction_id: int
) -> Sequence[Object]:
    statement = (
        select(Object)
        .join(InteractionObject, col(InteractionObject.object_id) == col(Object.id))
        .where(InteractionObject.interaction_id == interaction_id)
        .distinct()
    )
    return session.exec(statement).all()
