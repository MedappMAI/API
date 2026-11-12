from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from medapp.db import get_session, register_sqlite_functions
from medapp.interaction.models import Interaction, InteractionObject, PatientRule
from medapp.main import configure_app
from medapp.object.models import Object, ObjectClass

# id: (name, type)
OBJECTS = {
    1: ("НПВС", "class"),
    2: ("Ибупрофен", "substance"),
    3: ("Варфарин", "substance"),
    4: ("QT-пролонгирующие", "class"),
    5: ("Амиодарон", "substance"),
    6: ("Галоперидол", "substance"),
    7: ("K25", "disease"),
    8: ("Парацетамол", "substance"),
    9: ("Метформин", "substance"),
    10: ("N18", "disease"),
    11: ("E87.5", "disease"),
    12: ("Спиронолактон", "substance"),
}
CLASSES = [(2, 1), (5, 4), (6, 4)]  # (object_id, class_id)
# id: (comment, level, participants)
INTERACTIONS = {
    1: ("риск ЖКТ-кровотечения", "major", [1, 3]),
    2: ("кровотечение", "major", [2, 3]),
    3: ("torsades de pointes", "major", [4]),
    4: ("перфорация", "major", [7, 2]),
    5: ("лактатацидоз", "contraindicated", [10, 9]),
    6: ("усиление гиперкалиемии", "major", [11, 12]),
}
# (parameter, operator, value, object_id); the last two are malformed and must be ignored
PATIENT_RULES = [
    ("egfr", "lt", "60", 10),
    ("potassium_mmol", "gt", "5.0", 11),
    ("unknown_field", "lt", "1", 10),
    ("egfr", "lt", "not-a-number", 11),
]


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    register_sqlite_functions(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all(Object(id=i, name=n, type=t) for i, (n, t) in OBJECTS.items())
        session.add_all(ObjectClass(object_id=o, class_id=c) for o, c in CLASSES)
        for i, (comment, level, members) in INTERACTIONS.items():
            session.add(Interaction(id=i, comment=comment, level=level))
            session.add_all(InteractionObject(interaction_id=i, object_id=m) for m in members)
        session.add_all(
            PatientRule(parameter=p, operator=op, value=v, object_id=o)
            for p, op, v, o in PATIENT_RULES
        )
        session.commit()

    def override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app = configure_app()
    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
