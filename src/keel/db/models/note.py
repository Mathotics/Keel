from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from keel.db.base import Base

MAX_TITLE_LENGTH = 200


class NoteSection(Base):
    __tablename__ = "note_sections"
    __table_args__ = (
        Index("ix_note_sections_project_position", "project_id", "position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
    )
    title: Mapped[str] = mapped_column(String(MAX_TITLE_LENGTH))
    position: Mapped[int] = mapped_column(Integer, default=0)


class NotePage(Base):
    __tablename__ = "note_pages"
    __table_args__ = (
        Index("ix_note_pages_section_position", "section_id", "position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    section_id: Mapped[int] = mapped_column(
        ForeignKey("note_sections.id", ondelete="CASCADE"),
    )
    title: Mapped[str] = mapped_column(String(MAX_TITLE_LENGTH))
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
