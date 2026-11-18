from sqlmodel import Field, SQLModel


class Interaction(SQLModel, table=True):
    """Запись справочника о взаимодействии объектов."""

    __tablename__ = "interactions"

    id: int | None = Field(
        default=None, primary_key=True, description="Идентификатор взаимодействия."
    )
    comment: str = Field(description="Комментарий к взаимодействию.")
    level: str = Field(description="Уровень значимости взаимодействия.")


class InteractionObject(SQLModel, table=True):
    __tablename__ = "interactions_objects"

    object_id: int = Field(foreign_key="objects.id", primary_key=True)
    interaction_id: int = Field(foreign_key="interactions.id", primary_key=True)


class PatientRule(SQLModel, table=True):
    """Maps a patient parameter to a condition object, e.g. egfr < 60 -> 'N18'.

    The condition then takes part in the usual interactions (drug + disease),
    so clinical thresholds live in the database, not in the code.
    """

    __tablename__ = "patient_rules"

    id: int | None = Field(default=None, primary_key=True)
    parameter: str  # a Patient field: egfr, potassium_mmol, qtc_ms, age_years, pregnant, ...
    operator: str  # lt | le | gt | ge | eq
    value: str  # compared as number, bool ('1'/'true') or text, depending on the parameter
    object_id: int = Field(foreign_key="objects.id")
    comment: str | None = None
