from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, col, select

from medapp.db import get_session
from medapp.object.models import Object

from .models import Interaction, InteractionObject
from .service import ObjectsNotFoundError, check_with_context, find_matches
from .shemas import CheckRequest, CheckResult, PatientCheckResult

router = APIRouter(prefix="/interaction", tags=["Взаимодействия"])


@router.get("/all", status_code=200, summary="Список взаимодействий")
def all_interactions(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Interaction]:
    """Возвращает все взаимодействия из справочника."""
    statement = select(Interaction)
    return session.exec(statement).all()


@router.get(
    "/check",
    status_code=200,
    summary="Проверить взаимодействия по названиям",
    responses={
        404: {
            "description": "Одно или несколько названий отсутствуют в справочнике.",
            "content": {
                "application/json": {
                    "example": {
                        "detail": {
                            "message": "Objects not found",
                            "missing": ["неизвестное вещество"],
                        }
                    }
                }
            },
        }
    },
)
def check(
    *,
    session: Annotated[Session, Depends(get_session)],
    objects: Annotated[
        list[str],
        Query(
            min_length=1, description="Названия объектов. Укажите параметр для каждого названия."
        ),
    ],
) -> CheckResult:
    """Проверяет взаимодействия между объектами. Все названия должны быть в справочнике."""
    try:
        return find_matches(session=session, substances=objects)
    except ObjectsNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={"message": "Objects not found", "missing": e.missing_names},
        ) from e


@router.post("/check", status_code=200, summary="Проверить препараты с учётом данных пациента")
def check_with_patient(
    *,
    session: Annotated[Session, Depends(get_session)],
    req: CheckRequest,
) -> PatientCheckResult:
    """Проверяет взаимодействия препаратов между собой и с диагнозами по МКБ-10,
    а также совпадения с аллергенами. Данные пациента передаются по желанию.

    Нераспознанные препараты и аллергены возвращаются в `unmapped`.
    """
    return check_with_context(session=session, req=req)


@router.get("/objects/", status_code=200, summary="Объекты взаимодействия")
def interaction_objects(
    *,
    session: Annotated[Session, Depends(get_session)],
    interaction_id: Annotated[int, Query(description="Идентификатор взаимодействия")],
) -> Sequence[Object]:
    """Возвращает объекты, участвующие в указанном взаимодействии."""
    statement = (
        select(Object)
        .join(InteractionObject, col(InteractionObject.object_id) == col(Object.id))
        .where(InteractionObject.interaction_id == interaction_id)
        .distinct()
    )
    return session.exec(statement).all()


@router.get("", summary="Получить взаимодействие")
def get_own_interaction(
    *,
    session: Annotated[Session, Depends(get_session)],
    interaction_id: Annotated[int, Query(description="Идентификатор взаимодействия")],
) -> Interaction:
    """Возвращает взаимодействие по его идентификатору."""
    statement = select(Interaction).where(Interaction.id == interaction_id)

    return session.exec(statement).one()
