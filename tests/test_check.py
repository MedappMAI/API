from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from medapp.db import get_session, register_sqlite_functions
from medapp.interaction.models import Interaction, InteractionObject
from medapp.main import configure_app
from medapp.object.models import Object, ObjectClass

URL = "/api/v1/interaction/check"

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
}
CLASSES = [(2, 1), (5, 4), (6, 4)]  # (object_id, class_id)
# id: (comment, level, participants)
INTERACTIONS = {
    1: ("риск ЖКТ-кровотечения", "major", [1, 3]),
    2: ("кровотечение", "major", [2, 3]),
    3: ("torsades de pointes", "major", [4]),
    4: ("перфорация", "major", [7, 2]),
}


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
        session.commit()

    def override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app = configure_app()
    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def check(client: AsyncClient, *names: str) -> list[dict]:  # type: ignore[type-arg]
    response = await client.get(URL, params=[("objects", n) for n in names])
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"interactions"}
    return body["interactions"]  # type: ignore[no-any-return]


async def test_direct_and_class_interactions(client: AsyncClient) -> None:
    result = await check(client, "Ибупрофен", "Варфарин")

    assert [m["interaction"]["id"] for m in result] == [1, 2]
    match = result[0]
    assert match["first_object"] == {"id": 2, "name": "Ибупрофен", "type": "substance"}
    assert match["second_object"] == {"id": 3, "name": "Варфарин", "type": "substance"}
    assert match["interaction"] == {
        "id": 1,
        "comment": "риск ЖКТ-кровотечения",
        "level": "major",
    }
    assert [p["name"] for p in match["participants"]] == ["НПВС", "Варфарин"]


async def test_single_participant_class(client: AsyncClient) -> None:
    result = await check(client, "Амиодарон", "Галоперидол")
    assert [m["interaction"]["id"] for m in result] == [3]


async def test_disease(client: AsyncClient) -> None:
    result = await check(client, "K25", "Ибупрофен")
    assert [m["interaction"]["id"] for m in result] == [4]


async def test_no_interactions(client: AsyncClient) -> None:
    assert await check(client, "Парацетамол", "Варфарин") == []
    assert await check(client, "Амиодарон") == []
    assert await check(client, "Амиодарон", "амиодарон") == []


async def test_case_insensitive(client: AsyncClient) -> None:
    result = await check(client, "ибупрофен", "ВАРФАРИН")
    assert len(result) == 2


async def test_not_found(client: AsyncClient) -> None:
    response = await client.get(URL, params=[("objects", "Ибупрофен"), ("objects", "Нет")])
    assert response.status_code == 404
    assert response.json()["detail"]["missing"] == ["Нет"]


async def test_empty_request(client: AsyncClient) -> None:
    response = await client.get(URL)
    assert response.status_code == 422
