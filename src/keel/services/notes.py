"""Project notes: sections that hold Markdown pages."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from keel.db.models import NotePage, NoteSection, Project
from keel.db.models.note import MAX_TITLE_LENGTH
from keel.domain.errors import InvalidNoteError, NotFoundError
from keel.services import projects as project_service


def list_tree(
    session: Session,
    project_id: int,
) -> list[tuple[NoteSection, list[NotePage]]]:
    project_service.get_project(session, project_id)
    sections = session.scalars(
        select(NoteSection)
        .where(NoteSection.project_id == project_id)
        .order_by(NoteSection.position, NoteSection.id),
    ).all()
    pages = session.scalars(
        select(NotePage)
        .join(NoteSection, NotePage.section_id == NoteSection.id)
        .where(NoteSection.project_id == project_id)
        .order_by(NotePage.position, NotePage.id),
    ).all()
    by_section: dict[int, list[NotePage]] = {section.id: [] for section in sections}
    for page in pages:
        by_section[page.section_id].append(page)
    return [(section, by_section[section.id]) for section in sections]


def get_section(session: Session, section_id: int) -> NoteSection:
    section = session.get(NoteSection, section_id)
    if section is None:
        raise NotFoundError(f"No note section with id {section_id}.")
    return section


def get_page(session: Session, page_id: int) -> NotePage:
    page = session.get(NotePage, page_id)
    if page is None:
        raise NotFoundError(f"No note page with id {page_id}.")
    return page


def project_of_section(session: Session, section_id: int) -> int:
    return get_section(session, section_id).project_id


def project_of_page(session: Session, page_id: int) -> int:
    page = get_page(session, page_id)
    return get_section(session, page.section_id).project_id


def create_section(session: Session, project_id: int, title: str) -> NoteSection:
    project_service.get_project(session, project_id)
    section = NoteSection(
        project_id=project_id,
        title=_clean_title(title, "A section needs a title."),
        position=_next_section_position(session, project_id),
    )
    session.add(section)
    session.flush()
    return section


def rename_section(session: Session, section_id: int, title: str) -> NoteSection:
    section = get_section(session, section_id)
    section.title = _clean_title(title, "A section needs a title.")
    session.flush()
    return section


def delete_section(session: Session, section_id: int) -> None:
    section = get_section(session, section_id)
    session.execute(delete(NotePage).where(NotePage.section_id == section.id))
    session.delete(section)
    session.flush()


def create_page(
    session: Session,
    section_id: int,
    title: str,
    body: str = "",
) -> NotePage:
    section = get_section(session, section_id)
    page = NotePage(
        section_id=section.id,
        title=_clean_title(title, "A page needs a title."),
        body=body.strip(),
        position=_next_page_position(session, section.id),
    )
    session.add(page)
    session.flush()
    return page


def update_page(
    session: Session,
    page_id: int,
    *,
    title: str | None = None,
    body: str | None = None,
) -> NotePage:
    page = get_page(session, page_id)
    if title is not None:
        page.title = _clean_title(title, "A page needs a title.")
    if body is not None:
        page.body = body.strip()
    session.flush()
    return page


def delete_page(session: Session, page_id: int) -> None:
    page = get_page(session, page_id)
    session.delete(page)
    session.flush()


def first_page_id(session: Session, project_id: int) -> int | None:
    for _section, pages in list_tree(session, project_id):
        if pages:
            return pages[0].id
    return None


def page_in_project(session: Session, project: Project, page_id: int) -> NotePage:
    page = get_page(session, page_id)
    if project_of_page(session, page.id) != project.id:
        raise NotFoundError(f"No note page with id {page_id}.")
    return page


def _clean_title(title: str, message: str) -> str:
    cleaned = title.strip()
    if not cleaned:
        raise InvalidNoteError(message)
    return cleaned[:MAX_TITLE_LENGTH]


def _next_section_position(session: Session, project_id: int) -> int:
    current = session.scalar(
        select(func.max(NoteSection.position)).where(
            NoteSection.project_id == project_id,
        ),
    )
    return 0 if current is None else int(current) + 1


def _next_page_position(session: Session, section_id: int) -> int:
    current = session.scalar(
        select(func.max(NotePage.position)).where(NotePage.section_id == section_id),
    )
    return 0 if current is None else int(current) + 1
