from sqlmodel import Field, SQLModel


class Interaction(SQLModel, table=True):
    __tablename__ = "interactions"

    id: int | None = Field(default=None, primary_key=True)
    comment: str
    level: str


class InteractionObject(SQLModel, table=True):
    __tablename__ = "interactions_objects"

    interaction_id: int = Field(foreign_key="interactions.id", primary_key=True)
    object_id: int = Field(foreign_key="objects.id", primary_key=True)
