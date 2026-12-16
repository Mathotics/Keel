from pydantic import BaseModel, ConfigDict, Field

from keel.db.models import NotePage, NoteSection


class NoteSectionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class NoteSectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)


class NotePageCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = ""


class NotePageUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = None


class NotePageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_id: int
    title: str
    body: str
    position: int

    @classmethod
    def of(cls, page: NotePage) -> "NotePageRead":
        return cls.model_validate(page)


class NoteSectionRead(BaseModel):
    id: int
    project_id: int
    title: str
    position: int
    pages: list[NotePageRead]

    @classmethod
    def of(cls, section: NoteSection, pages: list[NotePage]) -> "NoteSectionRead":
        return cls(
            id=section.id,
            project_id=section.project_id,
            title=section.title,
            position=section.position,
            pages=[NotePageRead.of(page) for page in pages],
        )


class NoteTreeRead(BaseModel):
    project_id: int
    sections: list[NoteSectionRead]
