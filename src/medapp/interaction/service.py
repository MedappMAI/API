from collections import defaultdict
from collections.abc import Iterable
from itertools import combinations

from sqlmodel import Session, SQLModel, col, func, select

from medapp.interaction.models import Interaction, InteractionObject
from medapp.object.models import Object, ObjectClass


class ObjectRead(SQLModel):
    id: int
    name: str
    type: str


class InteractionMatch(SQLModel):
    """A dangerous combination of two requested objects."""

    first_object: ObjectRead
    second_object: ObjectRead
    interaction: Interaction
    participants: list[ObjectRead]


class CheckResult(SQLModel):
    interactions: list[InteractionMatch]


class ObjectsNotFoundError(Exception):
    def __init__(self, missing_names: Iterable[str]) -> None:
        self.missing_names = sorted(missing_names)

        super().__init__(f"Objects not found: {self.missing_names}")


def to_read(obj: Object) -> ObjectRead:
    assert obj.id is not None
    return ObjectRead(id=obj.id, name=obj.name, type=obj.type)


def get_objects(*, session: Session, objects_names: list[str]) -> list[Object]:
    """Case-insensitive lookup; result keeps the order of the request, without duplicates."""
    requested = {name.strip().casefold(): name for name in objects_names}

    statement = select(Object).where(func.casefold(Object.name).in_(requested.keys()))
    by_name: dict[str, list[Object]] = defaultdict(list)
    for obj in session.exec(statement).all():
        by_name[obj.name.casefold()].append(obj)

    missing = [original for key, original in requested.items() if key not in by_name]
    if missing:
        raise ObjectsNotFoundError(missing)

    return [obj for key in requested for obj in by_name[key]]


def get_object_keys(*, session: Session, objects: list[Object]) -> dict[int, set[int]]:
    """Each object maps to itself plus all classes it belongs to."""
    keys: dict[int, set[int]] = {}
    for obj in objects:
        assert obj.id is not None
        keys[obj.id] = {obj.id}

    statement = select(ObjectClass).where(col(ObjectClass.object_id).in_(keys.keys()))
    for row in session.exec(statement).all():
        keys[row.object_id].add(row.class_id)

    return keys


def get_participants(*, session: Session, object_ids: Iterable[int]) -> dict[int, set[int]]:
    """All participants of every interaction that involves at least one of object_ids."""
    related = select(InteractionObject.interaction_id).where(
        col(InteractionObject.object_id).in_(list(object_ids))
    )
    statement = select(InteractionObject).where(col(InteractionObject.interaction_id).in_(related))

    participants: dict[int, set[int]] = defaultdict(set)
    for row in session.exec(statement).all():
        participants[row.interaction_id].add(row.object_id)
    return participants


def is_triggered(members: set[int], first_keys: set[int], second_keys: set[int]) -> bool:
    """
    The pair triggers the interaction when both objects contribute to it and together
    they cover all its participants. A single-participant interaction (e.g. a class)
    means two different members of that participant are dangerous together.
    """
    first_side = members & first_keys
    second_side = members & second_keys
    return bool(first_side) and bool(second_side) and members <= first_side | second_side


def find_matches(*, session: Session, substances: list[str]) -> CheckResult:
    objects = get_objects(session=session, objects_names=substances)
    if len(objects) < 2:
        return CheckResult(interactions=[])

    keys = get_object_keys(session=session, objects=objects)
    all_keys = set().union(*keys.values())
    participants = get_participants(session=session, object_ids=all_keys)

    interactions = {
        interaction.id: interaction
        for interaction in session.exec(
            select(Interaction).where(col(Interaction.id).in_(participants.keys()))
        ).all()
    }
    member_ids = set().union(*participants.values()) if participants else set()
    members = {
        obj.id: to_read(obj)
        for obj in session.exec(select(Object).where(col(Object.id).in_(member_ids))).all()
    }

    matches: list[InteractionMatch] = []
    for first, second in combinations(objects, 2):
        assert first.id is not None and second.id is not None
        for interaction_id, interaction_members in sorted(participants.items()):
            if is_triggered(interaction_members, keys[first.id], keys[second.id]):
                matches.append(
                    InteractionMatch(
                        first_object=to_read(first),
                        second_object=to_read(second),
                        interaction=interactions[interaction_id],
                        participants=[members[i] for i in sorted(interaction_members)],
                    )
                )

    return CheckResult(interactions=matches)
