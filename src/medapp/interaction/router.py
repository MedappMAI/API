from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, col, select

from medapp.db import get_session
from medapp.object.models import Object

from .models import Interaction, InteractionObject
from .service import ObjectsNotFoundError, check_with_context, find_matches
from .shemas import CheckRequest, CheckResult, PatientCheckResult

router = APIRouter(prefix="/interaction", tags=["interaction"])


@router.get("/all", status_code=200)
def all_interactions(*, session: Annotated[Session, Depends(get_session)]) -> Sequence[Interaction]:
    statement = select(Interaction)
    return session.exec(statement).all()


@router.get("/check", status_code=200)
def check(
    *,
    session: Annotated[Session, Depends(get_session)],
    objects: Annotated[list[str], Query(min_length=1)],
) -> CheckResult:
    """Quick check by names; every name must exist."""
    try:
        return find_matches(session=session, substances=objects)
    except ObjectsNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={"message": "Objects not found", "missing": e.missing_names},
        ) from e


@router.post("/check", status_code=200)
def check_with_patient(
    *,
    session: Annotated[Session, Depends(get_session)],
    req: CheckRequest,
) -> PatientCheckResult:
    """Drug-drug, drug-disease (ICD-10) and allergy checks with optional patient context.

    Unrecognized drugs and allergens are returned in `unmapped` instead of failing.
    """
    return check_with_context(session=session, req=req)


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


@router.get("")
def get_own_interaction(
    *, session: Annotated[Session, Depends(get_session)], interaction_id: int
) -> Interaction:
    statement = select(Interaction).where(Interaction.id == interaction_id)

    return session.exec(statement).one()
