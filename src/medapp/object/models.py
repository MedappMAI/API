from sqlmodel import Field, SQLModel


class Object(SQLModel, table=True):
    __tablename__ = "objects"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    type: str


class ObjectClass(SQLModel, table=True):
    __tablename__ = "object_classes"

    object_id: int = Field(
        foreign_key="objects.id", primary_key=True, sa_column_kwargs={"name": "id_object"}
    )
    class_id: int = Field(
        foreign_key="objects.id", primary_key=True, sa_column_kwargs={"name": "id_class"}
    )
