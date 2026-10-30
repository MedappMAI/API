from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from medapp.object.models import Object, ObjectClass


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


def get_object_context(*, session: Session, objects: list[Object]) -> dict[int, list[Object]]:
    Class = aliased(Object)
    statement = (
        select(ObjectClass.object_id, Class)
        .join(Class, col(Class.id) == col(ObjectClass.class_id))
        .where(col(ObjectClass.object_id).in_([obj.id for obj in objects]))
    )

    result: dict[int, list[Object]] = defaultdict(list)
    for object_id, object_class in session.exec(statement).all():
        result[object_id].append(object_class)

    for obj in objects:
        assert obj.id is not None
        result[obj.id].append(obj)

    return result


def find_matches(*, session: Session, substances: list[str]) -> dict[int, list[Object]]:
    objects = get_objects(session=session, objects_names=substances)
    return get_object_context(session=session, objects=objects)
