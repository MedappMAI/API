from sqlmodel import Field, SQLModel


class Object(SQLModel, table=True):
    """Запись справочника, например действующее вещество, класс или диагноз."""

    __tablename__ = "objects"

    id: int | None = Field(default=None, primary_key=True, description="Идентификатор объекта.")
    name: str = Field(description="Название объекта или код диагноза по МКБ-10.")
    type: str = Field(description="Тип объекта, например `substance`, `class` или `disease`.")


class ObjectClass(SQLModel, table=True):
    __tablename__ = "object_classes"

    object_id: int = Field(
        foreign_key="objects.id", primary_key=True, sa_column_kwargs={"name": "id_object"}
    )
    class_id: int = Field(
        foreign_key="objects.id", primary_key=True, sa_column_kwargs={"name": "id_class"}
    )
