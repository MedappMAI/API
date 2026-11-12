from typing import Any

from httpx import AsyncClient

from medapp.config import get_settings

URL = f"{get_settings().api_prefix}/interaction/check"


async def post_check(client: AsyncClient, body: dict[str, Any]) -> dict[str, Any]:
    response = await client.post(URL, json=body)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    assert set(result) == {"drugs", "interactions", "allergy_alerts", "unmapped"}
    return result


def interaction_ids(result: dict[str, Any]) -> list[int]:
    return [m["interaction"]["id"] for m in result["interactions"]]


async def test_drug_drug_by_id_and_text(client: AsyncClient) -> None:
    result = await post_check(
        client, {"items": [{"substance_id": 2}, {"text": "  варфарин 5 мг "}]}
    )

    assert [d["name"] for d in result["drugs"]] == ["Ибупрофен", "Варфарин"]
    assert interaction_ids(result) == [1, 2]
    assert {m["kind"] for m in result["interactions"]} == {"drug-drug"}
    assert result["allergy_alerts"] == []
    assert result["unmapped"] == []


async def test_drug_disease_from_icd10(client: AsyncClient) -> None:
    result = await post_check(
        client,
        {
            "items": [{"text": "Ибупрофен"}, {"text": "Метформин"}],
            # 'N18.5' matches the parent category 'N18'
            "patient": {"icd10": ["K25", "N18.5", "I10"]},
        },
    )

    matches = {
        (m["first_object"]["name"], m["second_object"]["name"]): m for m in result["interactions"]
    }
    assert set(matches) == {("Ибупрофен", "K25"), ("Метформин", "N18")}
    assert {m["kind"] for m in matches.values()} == {"drug-disease"}
    assert matches[("Метформин", "N18")]["interaction"]["level"] == "contraindicated"


async def test_without_patient_diseases_are_skipped(client: AsyncClient) -> None:
    result = await post_check(client, {"items": [{"text": "Ибупрофен"}]})
    assert result["interactions"] == []


async def test_allergy_to_substance_and_class(client: AsyncClient) -> None:
    result = await post_check(
        client,
        {
            "items": [{"text": "Ибупрофен"}, {"text": "Парацетамол"}],
            "patient": {"allergies": ["нпвс", "парацетамол", "пенициллин"]},
        },
    )

    alerts = {(a["drug"]["name"], a["allergen"]["name"]) for a in result["allergy_alerts"]}
    assert alerts == {("Ибупрофен", "НПВС"), ("Парацетамол", "Парацетамол")}
    assert result["unmapped"] == [
        {"field": "patient.allergies[2]", "value": "пенициллин", "reason": "not recognized"}
    ]


async def test_unmapped_items_do_not_fail_request(client: AsyncClient) -> None:
    result = await post_check(
        client,
        {
            "items": [
                {"product_id": 12},
                {"substance_id": 999},
                {"substance_id": 7},  # a disease, not a drug
                {"text": "нурофен 200"},
                {"text": "Амиодарон"},
                {"text": "Галоперидол"},
            ]
        },
    )

    assert [u["field"] for u in result["unmapped"]] == [
        "items[0]",
        "items[1]",
        "items[2]",
        "items[3]",
    ]
    assert interaction_ids(result) == [3]


async def test_duplicate_drugs_are_checked_once(client: AsyncClient) -> None:
    result = await post_check(client, {"items": [{"substance_id": 2}, {"text": "ибупрофен"}]})
    assert [d["id"] for d in result["drugs"]] == [2]
    assert result["interactions"] == []


async def test_validation(client: AsyncClient) -> None:
    bad_bodies: list[dict[str, Any]] = [
        {"items": []},
        {"items": [{}]},
        {"items": [{"substance_id": 2, "text": "Ибупрофен"}]},
        {"items": [{"text": "Ибупрофен"}], "patient": {"icd10": ["k25"]}},
        {"items": [{"text": "Ибупрофен"}], "patient": {"full_name": "Иванов"}},
    ]
    for body in bad_bodies:
        response = await client.post(URL, json=body)
        assert response.status_code == 422, body


async def test_conditions_from_patient_rules(client: AsyncClient) -> None:
    result = await post_check(
        client,
        {
            "items": [{"text": "Метформин"}, {"text": "Спиронолактон"}],
            "patient": {"egfr": 38, "potassium_mmol": 5.6},
        },
    )

    reasons = {
        (m["first_object"]["name"], m["second_object"]["name"]): m["patient_reasons"]
        for m in result["interactions"]
    }
    assert reasons == {
        ("Метформин", "N18"): ["egfr 38.0 < 60"],
        ("Спиронолактон", "E87.5"): ["potassium_mmol 5.6 > 5.0"],
    }


async def test_rule_and_icd10_reasons_are_combined(client: AsyncClient) -> None:
    result = await post_check(
        client,
        {"items": [{"text": "Метформин"}], "patient": {"egfr": 20, "icd10": ["N18.4"]}},
    )
    [match] = result["interactions"]
    assert match["patient_reasons"] == ["icd10 N18.4", "egfr 20.0 < 60"]


async def test_rules_not_triggered(client: AsyncClient) -> None:
    for patient in [{}, {"egfr": 60}, {"egfr": None, "potassium_mmol": 4.5}]:
        result = await post_check(
            client,
            {"items": [{"text": "Метформин"}, {"text": "Спиронолактон"}], "patient": patient},
        )
        assert result["interactions"] == [], patient
