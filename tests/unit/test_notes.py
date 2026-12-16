import pytest
from sqlalchemy.orm import Session

from keel.domain.errors import InvalidNoteError, NotFoundError
from keel.services import notes as note_service
from keel.services import projects as project_service


def test_sections_and_pages_keep_the_order_they_were_added(session: Session) -> None:
    project = project_service.create_project(session, "NOTE", "Notes")
    design = note_service.create_section(session, project.id, "  Design  ")
    ops = note_service.create_section(session, project.id, "Ops")
    colors = note_service.create_page(session, design.id, " Colors ", "  Blue  ")
    typeface = note_service.create_page(session, design.id, "Type", "Sans")

    tree = note_service.list_tree(session, project.id)

    assert [section.title for section, _pages in tree] == ["Design", "Ops"]
    assert [page.title for page in tree[0][1]] == ["Colors", "Type"]
    assert colors.body == "Blue"
    assert typeface.position == 1
    assert ops.position == 1


def test_a_blank_title_is_refused(session: Session) -> None:
    project = project_service.create_project(session, "NOTE", "Notes")
    with pytest.raises(InvalidNoteError):
        note_service.create_section(session, project.id, "  ")
    section = note_service.create_section(session, project.id, "Design")
    with pytest.raises(InvalidNoteError):
        note_service.create_page(session, section.id, "")


def test_deleting_a_section_removes_its_pages(session: Session) -> None:
    project = project_service.create_project(session, "NOTE", "Notes")
    section = note_service.create_section(session, project.id, "Design")
    page = note_service.create_page(session, section.id, "Colors", "Blue")
    note_service.delete_section(session, section.id)

    assert note_service.list_tree(session, project.id) == []
    with pytest.raises(NotFoundError):
        note_service.get_page(session, page.id)


def test_a_page_update_leaves_an_omitted_field_alone(session: Session) -> None:
    project = project_service.create_project(session, "NOTE", "Notes")
    section = note_service.create_section(session, project.id, "Design")
    page = note_service.create_page(session, section.id, "Colors", "Blue")

    updated = note_service.update_page(session, page.id, body="  Green  ")

    assert updated.title == "Colors"
    assert updated.body == "Green"
