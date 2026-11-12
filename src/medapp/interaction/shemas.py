"""Request schemas for POST /v1/interaction/check (medapp drug interaction checker).

Field descriptions are shown in Swagger (/docs) via Field(description=...).
`None` in any optional field means "unknown": rules that need it are skipped.
Never replace None with a default like 0 or False.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ICD10Code = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Z][0-9]{2}(\.[0-9]{1,2})?$"),
]


class DrugItem(BaseModel):
    """One drug the patient takes or the doctor is about to prescribe.

    Exactly one of `product_id`, `substance_id`, `text` must be set:
    they are three ways to say which drug is meant, from most to least precise.
    """

    model_config = ConfigDict(extra="forbid")

    product_id: int | None = Field(
        None,
        gt=0,
        description="ID of a trade product (e.g. 'Нурофен 200 мг') picked from autocomplete. "
        "Most precise: composition is known, including combination products.",
    )
    substance_id: int | None = Field(
        None,
        gt=0,
        description="ID of an active substance (INN, e.g. 'ибупрофен') "
        "when prescribed without a brand.",
    )
    text: str | None = Field(
        None,
        min_length=1,
        max_length=200,
        description="Free text when nothing was picked, e.g. 'нурофен 200'. "
        "If it can't be recognized, it is returned in `unmapped`.",
    )
    route: Literal["oral", "topical", "iv"] | None = Field(
        None,
        description="Route of administration. Topical forms act mostly locally, so systemic "
        "interactions may be downgraded. Empty = unknown, treated as systemic.",
    )
    daily_dose_mg: float | None = Field(
        None,
        gt=0,
        description="Daily dose in mg. Optional; used later for dose-dependent rules "
        "and summing duplicates.",
    )

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "DrugItem":
        """Reject items with zero or several identifiers."""
        if self.text is not None:
            self.text = self.text.strip()
        given = [self.product_id is not None, self.substance_id is not None, bool(self.text)]
        if sum(given) != 1:
            raise ValueError("set exactly one of product_id, substance_id, text")
        return self


class Patient(BaseModel):
    """Clinical context of the patient. All fields are optional.

    Contains no personal identifiers (name, birth date, passport, policy):
    the service does not need them and must not receive them.
    """

    model_config = ConfigDict(extra="forbid")

    age_years: int | None = Field(
        None,
        ge=0,
        le=130,
        description="Age in years. Older patients have higher bleeding and CNS risks.",
    )
    sex: Literal["M", "F"] | None = Field(
        None,
        description="Sex. Affects QT-arrhythmia risk and pregnancy-related rules.",
    )
    weight_kg: float | None = Field(
        None,
        gt=0,
        le=400,
        description="Body weight in kg. For dose checks and kidney function estimates.",
    )
    egfr: float | None = Field(
        None,
        ge=0,
        le=200,
        description="Kidney function, eGFR in ml/min/1.73 m². Low values mean slower drug "
        "elimination and higher hyperkalemia risk.",
    )
    potassium_mmol: float | None = Field(
        None,
        ge=1,
        le=10,
        description="Blood potassium, mmol/L. Low raises QT risk; high makes "
        "potassium-raising combinations more dangerous.",
    )
    qtc_ms: int | None = Field(
        None,
        ge=200,
        le=800,
        description="QTc interval from ECG, ms. If already long, QT-prolonging drugs are riskier.",
    )
    pregnant: bool | None = Field(
        None,
        description="Pregnancy. Triggers alerts for drugs contraindicated in pregnancy.",
    )
    breastfeeding: bool | None = Field(
        None,
        description="Breastfeeding. Triggers alerts for drugs not compatible with lactation.",
    )
    icd10: list[ICD10Code] = Field(
        default_factory=list,
        max_length=50,
        description="Diagnoses as ICD-10 codes, e.g. ['I50', 'E11.9']. "
        "Used for drug-disease rules (e.g. NSAIDs in heart failure).",
    )
    allergies: list[str] = Field(
        default_factory=list,
        max_length=50,
        description="Substances the patient is allergic to. Normalized like `text` "
        "and matched against drug ingredients.",
    )


class CheckRequest(BaseModel):
    """Body of POST /v1/interaction/check: drugs to check and optional patient context.

    Every pair of drugs in `items` is checked. Without `patient`,
    only drug-drug checks run; patient rules are skipped.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "items": [
                    {"product_id": 12},
                    {"substance_id": 1},
                    {"text": "кларитромицин 500", "route": "oral"},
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
        description="Drugs to check, 1-50. N drugs give N*(N-1)/2 pairs.",
    )
    patient: Patient | None = Field(
        None,
        description="Clinical context. Optional; without it only drug-drug checks run.",
    )


# ---------- responses ----------


class ObjectRead(BaseModel):
    id: int
    name: str
    type: str


class InteractionRead(BaseModel):
    id: int
    comment: str
    level: str


class InteractionMatch(BaseModel):
    """A dangerous combination of two objects (drug + drug or drug + disease)."""

    kind: Literal["drug-drug", "drug-disease"] = Field(
        "drug-drug",
        description="'drug-drug' for two drugs, 'drug-disease' when `second_object` "
        "is one of the patient's diagnoses.",
    )
    first_object: ObjectRead
    second_object: ObjectRead
    interaction: InteractionRead
    participants: list[ObjectRead]
    patient_reasons: list[str] = Field(
        default_factory=list,
        description="For 'drug-disease': why the patient has this condition, "
        "e.g. ['icd10 N18.5', 'egfr 38.0 < 60'].",
    )


class CheckResult(BaseModel):
    interactions: list[InteractionMatch]


class AllergyAlert(BaseModel):
    """A drug that is, or belongs to the class of, a substance the patient is allergic to."""

    drug: ObjectRead
    allergen: ObjectRead


class Unmapped(BaseModel):
    """Input that could not be matched to the database and was left out of the checks."""

    field: str = Field(description="Where the value came from, e.g. 'items[2]'.")
    value: str
    reason: str


class PatientCheckResult(BaseModel):
    """Body of the POST /check response."""

    drugs: list[ObjectRead] = Field(description="Recognized drugs that were checked.")
    interactions: list[InteractionMatch]
    allergy_alerts: list[AllergyAlert]
    unmapped: list[Unmapped]
