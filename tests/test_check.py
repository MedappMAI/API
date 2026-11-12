from httpx import AsyncClient

from medapp.config import get_settings

URL = f"{get_settings().api_prefix}/interaction/check"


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
