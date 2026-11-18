"""Схемы проверки лекарственных взаимодействий через POST /interaction/check.

Описания полей отображаются в Swagger (/docs).
Значение `null` в необязательном поле означает, что данные неизвестны.
Правила, которым нужны эти данные, пропускаются.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ICD10Code = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Z][0-9]{2}(\.[0-9]{1,2})?$"),
]


class DrugItem(BaseModel):
    """Один препарат, который пациент принимает или врач планирует назначить.

    Укажите ровно одно поле из двух: `substance_id` или `text`.
    """

    model_config = ConfigDict(extra="forbid")

    substance_id: int | None = Field(
        None,
        gt=0,
        description="Идентификатор действующего вещества (МНН, например «ибупрофен») "
        "при назначении без указания торгового наименования.",
    )
    text: str | None = Field(
        None,
        min_length=1,
        max_length=200,
        description="Название в свободной форме, например «нурофен 200». "
        "Если название не распознано, оно возвращается в `unmapped`.",
    )

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "DrugItem":
        """Reject items with zero or several identifiers."""
        if self.text is not None:
            self.text = self.text.strip()
        given = [self.substance_id is not None, bool(self.text)]
        if sum(given) != 1:
            raise ValueError("set exactly one of substance_id, text")
        return self


class Patient(BaseModel):
    """Клинические данные пациента. Все поля необязательны.

    Передавайте только перечисленные клинические данные. Имя, дата рождения,
    паспортные данные и номер полиса не требуются.
    """

    model_config = ConfigDict(extra="forbid")

    age_years: int | None = Field(
        None,
        ge=0,
        le=130,
        description="Возраст в годах.",
    )
    sex: Literal["M", "F"] | None = Field(
        None,
        description="Пол пациента (`M` — мужской, `F` — женский).",
    )
    weight_kg: float | None = Field(
        None,
        gt=0,
        le=400,
        description="Масса тела в килограммах.",
    )
    egfr: float | None = Field(
        None,
        ge=0,
        le=200,
        description="Расчётная скорость клубочковой фильтрации (рСКФ), мл/мин/1,73 м².",
    )
    potassium_mmol: float | None = Field(
        None,
        ge=1,
        le=10,
        description="Концентрация калия в крови, ммоль/л.",
    )
    qtc_ms: int | None = Field(
        None,
        ge=200,
        le=800,
        description="Корригированный интервал QT (QTc) по ЭКГ, мс.",
    )
    pregnant: bool | None = Field(
        None,
        description="Признак беременности.",
    )
    breastfeeding: bool | None = Field(
        None,
        description="Признак грудного вскармливания.",
    )
    icd10: list[ICD10Code] = Field(
        default_factory=list,
        max_length=50,
        description="Коды диагнозов по МКБ-10, например I50 и E11.9. "
        "Используются для проверки совместимости препаратов с диагнозами.",
    )
    allergies: list[str] = Field(
        default_factory=list,
        max_length=50,
        description="Вещества, на которые у пациента есть аллергия. Названия нормализуются "
        "так же, как `text`, и сопоставляются с препаратами.",
    )


class CheckRequest(BaseModel):
    """Препараты для проверки и необязательные клинические данные пациента.

    В `items` проверяется каждая пара препаратов. Если `patient` не передан,
    проверяются только взаимодействия между препаратами.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "items": [
                    {"substance_id": 1},
                    {"text": "кларитромицин 500"},
                ],
                "patient": {
                    "age_years": 78,
                    "sex": "F",
                    "egfr": 38,
                    "potassium_mmol": 3.4,
                    "icd10": ["I48", "E11.9"],
                },
            }
        },
    )

    items: list[DrugItem] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Список из 1–50 препаратов. Для N препаратов проверяется N × (N − 1) / 2 пар.",
    )
    patient: Patient | None = Field(
        None,
        description="Клинические данные. Если поле пропущено, проверяются только пары препаратов.",
    )


# ---------- responses ----------


class ObjectRead(BaseModel):
    """Объект справочника в результате проверки."""

    id: int = Field(description="Идентификатор объекта.")
    name: str = Field(description="Название объекта или код диагноза по МКБ-10.")
    type: str = Field(description="Тип объекта, например `substance`, `class` или `disease`.")


class InteractionRead(BaseModel):
    """Запись справочника о найденном взаимодействии."""

    id: int = Field(description="Идентификатор взаимодействия.")
    comment: str = Field(description="Комментарий к взаимодействию.")
    level: str = Field(description="Уровень значимости взаимодействия.")


class InteractionMatch(BaseModel):
    """Найденное взаимодействие между двумя препаратами или между препаратом и диагнозом."""

    kind: Literal["drug-drug", "drug-disease"] = Field(
        "drug-drug",
        description="`drug-drug` — взаимодействие двух препаратов. При `drug-disease` "
        "в `second_object` указан диагноз пациента.",
    )
    first_object: ObjectRead = Field(description="Первый объект проверенной пары.")
    second_object: ObjectRead = Field(description="Второй объект проверенной пары.")
    interaction: InteractionRead = Field(description="Найденное взаимодействие.")
    participants: list[ObjectRead] = Field(
        description="Объекты справочника, участвующие во взаимодействии."
    )
    patient_reasons: list[str] = Field(
        default_factory=list,
        description="Для `drug-disease` — данные, по которым выявлено состояние пациента, "
        "например `icd10 N18.5` или `egfr 38.0 < 60`.",
    )


class CheckResult(BaseModel):
    """Результат проверки по названиям объектов."""

    interactions: list[InteractionMatch] = Field(description="Найденные взаимодействия.")


class AllergyAlert(BaseModel):
    """Совпадение препарата с аллергеном пациента или его классом."""

    drug: ObjectRead = Field(description="Препарат, по которому выдано предупреждение.")
    allergen: ObjectRead = Field(description="Найденный аллерген или класс веществ.")


class Unmapped(BaseModel):
    """Входное значение, которое не удалось сопоставить с базой данных и проверить."""

    field: str = Field(description="Путь к полю запроса, например `items[2]`.")
    value: str = Field(description="Значение, которое не удалось сопоставить со справочником.")
    reason: str = Field(description="Причина, по которой значение не удалось распознать.")


class PatientCheckResult(BaseModel):
    """Результаты проверки препаратов с учётом данных пациента."""

    drugs: list[ObjectRead] = Field(description="Распознанные препараты, которые были проверены.")
    interactions: list[InteractionMatch] = Field(description="Найденные взаимодействия.")
    allergy_alerts: list[AllergyAlert] = Field(description="Предупреждения об аллергии.")
    unmapped: list[Unmapped] = Field(description="Нераспознанные препараты и аллергены.")
