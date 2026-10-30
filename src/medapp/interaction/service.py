from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy.orm import aliased
from sqlmodel import Session, SQLModel, col, select

from medapp.interaction.models import Interaction, InteractionObject
from medapp.object.models import Object, ObjectClass

ObjectContext = dict[int, dict[int, list[Interaction]]]


class InteractionMatch(SQLModel):  # DTO Object
    first_object_id: int
    second_object_id: int
    interaction: Interaction


class ObjectsNotFoundError(Exception):
    def __init__(self, missing_names: Iterable[str]) -> None:
        self.missing_names = sorted(missing_names)

        super().__init__(f"Objects not found: {self.missing_names}")


def get_objects(*, session: Session, objects_names: list[str]) -> list[Object]:
    statement = select(Object).where(col(Object.name).in_(objects_names))
    objects = list(session.exec(statement).all())

    missing_names = set(objects_names) - {obj.name for obj in objects}
    if missing_names:
        raise ObjectsNotFoundError(missing_names)

    return objects


def get_interactions(*, session: Session, object_id: int) -> list[Interaction]:
    statement = (
        select(Interaction)
        .join(InteractionObject, col(InteractionObject.interaction_id) == col(Interaction.id))
        .where(col(InteractionObject.object_id) == object_id)
    )
    return list(session.exec(statement).all())


def get_object_context(*, session: Session, objects: list[Object]) -> ObjectContext:
    Class = aliased(Object)
    statement = (
        select(ObjectClass.object_id, Class)
        .join(Class, col(Class.id) == col(ObjectClass.class_id))
        .where(col(ObjectClass.object_id).in_([obj.id for obj in objects]))
    )

    result: ObjectContext = defaultdict(dict)
    for object_id, object_class in session.exec(statement).all():
        assert object_class.id is not None
        result[object_id][object_class.id] = get_interactions(
            session=session, object_id=object_class.id
        )

    for obj in objects:
        assert obj.id is not None
        result[obj.id][obj.id] = get_interactions(session=session, object_id=obj.id)

    return result


def get_interaction_participants(
    *, session: Session, interaction_ids: Iterable[int]
) -> dict[int, set[int]]:
    statement = select(InteractionObject).where(
        col(InteractionObject.interaction_id).in_(list(interaction_ids))
    )

    participants: dict[int, set[int]] = defaultdict(set)
    for row in session.exec(statement).all():
        participants[row.interaction_id].add(row.object_id)
    return participants


def unique_interactions(object_context: ObjectContext) -> dict[int, Interaction]:
    result: dict[int, Interaction] = {}
    for context in object_context.values():
        for interactions in context.values():
            for interaction in interactions:
                assert interaction.id is not None
                result[interaction.id] = interaction
    return result


def match_interactions(
    object_context: ObjectContext, participants: dict[int, set[int]]
) -> list[InteractionMatch]:
    matches: list[InteractionMatch] = []
    items = list(object_context.items())

    for i, (first_id, first_context) in enumerate(items):
        first_interactions = unique_interactions({first_id: first_context})

        for second_id, second_context in items[i + 1 :]:
            for interaction_id, interaction in first_interactions.items():
                members = participants.get(interaction_id, set())
                first_side = members & first_context.keys()
                second_side = members & second_context.keys()
                if any(a != b for a in first_side for b in second_side):
                    matches.append(
                        InteractionMatch(
                            first_object_id=first_id,
                            second_object_id=second_id,
                            interaction=interaction,
                        )
                    )

    return matches


def find_matches(*, session: Session, substances: list[str]) -> list[InteractionMatch]:
    objects = get_objects(session=session, objects_names=substances)
    object_context = get_object_context(session=session, objects=objects)
    participants = get_interaction_participants(
        session=session, interaction_ids=unique_interactions(object_context).keys()
    )
    return match_interactions(object_context, participants)
