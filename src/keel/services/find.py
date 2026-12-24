"""Lookup from the top-bar find field: exact jumps, then a short list per kind."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, String, cast, false, func, literal, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from keel.db import search
from keel.db.models import Comment, Issue, NotePage, NoteSection, Project, Sprint, User
from keel.domain.enums import IssueType
from keel.domain.errors import NotFoundError
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services.projects import KEY_PATTERN

PER_KIND = 10
SNIPPET_RADIUS = 40


@dataclass(frozen=True)
class FindJump:
    url: str
    target: str
    issue_id: int | None = None
    project_id: int | None = None
    project_key: str | None = None
    sprint_id: int | None = None
    key: str | None = None
    display_name: str | None = None


@dataclass(frozen=True)
class IssueHit:
    id: int
    key: str
    title: str
    type: IssueType
    project_key: str
    snippet: str | None


@dataclass(frozen=True)
class ProjectHit:
    id: int
    key: str
    name: str
    snippet: str | None


@dataclass(frozen=True)
class SprintHit:
    id: int
    name: str
    project_id: int
    project_key: str
    snippet: str | None


@dataclass(frozen=True)
class UserHit:
    display_name: str


@dataclass(frozen=True)
class NoteHit:
    id: int
    title: str
    section_title: str
    project_id: int
    project_key: str
    snippet: str | None


@dataclass(frozen=True)
class FindResults:
    query: str
    issues: Sequence[IssueHit]
    issues_more: bool
    projects: Sequence[ProjectHit]
    projects_more: bool
    sprints: Sequence[SprintHit]
    sprints_more: bool
    notes: Sequence[NoteHit]
    notes_more: bool
    users: Sequence[UserHit]
    users_more: bool

    @property
    def empty(self) -> bool:
        return not (
            self.issues or self.projects or self.sprints or self.notes or self.users
        )


def find(
    session: Session,
    query: str,
    project_id: int | None = None,
    *,
    allowed: frozenset[int] | None = None,
    notes_allowed: frozenset[int] | None = None,
) -> FindJump | FindResults:
    needle = query.strip()
    if not needle:
        return FindResults(
            query=needle,
            issues=(),
            issues_more=False,
            projects=(),
            projects_more=False,
            sprints=(),
            sprints_more=False,
            notes=(),
            notes_more=False,
            users=(),
            users_more=False,
        )
    jump = _exact_jump(session, needle, project_id, allowed=allowed)
    if jump is not None:
        return jump
    return _list_matches(
        session,
        needle,
        project_id,
        allowed=allowed,
        notes_allowed=allowed if notes_allowed is None else notes_allowed,
    )


def lookup_jump(
    session: Session,
    query: str,
    project_id: int | None = None,
    *,
    allowed: frozenset[int] | None = None,
) -> FindJump | None:
    """An exact key or unique name, when the find field should leave the list."""
    return _exact_jump(session, query.strip(), project_id, allowed=allowed)


def _exact_jump(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
) -> FindJump | None:
    try:
        issue = issue_service.get_issue_by_key(session, needle)
    except NotFoundError:
        issue = None
    if issue is not None and not _keeps(issue.project_id, allowed):
        issue = None
    if issue is not None:
        project = project_service.get_project(session, issue.project_id)
        key = issue_service.issue_key(issue, project)
        return FindJump(
            url=f"/issues/{key}",
            target="issue",
            issue_id=issue.id,
            project_id=project.id,
            project_key=project.key,
            key=key,
        )
    if KEY_PATTERN.fullmatch(needle.upper()):
        try:
            named = project_service.get_project_by_key(session, needle)
        except NotFoundError:
            named = None
        if named is not None and _keeps(named.id, allowed):
            return FindJump(
                url=f"/projects/{named.key}",
                target="project",
                project_id=named.id,
                project_key=named.key,
                key=named.key,
            )
    users = session.scalars(
        select(User).where(func.lower(User.display_name) == needle.lower()),
    ).all()
    if len(users) == 1:
        return FindJump(
            url="/users",
            target="user",
            display_name=users[0].display_name,
        )
    sprints = _sprints_named(session, needle, project_id, allowed=allowed)
    if len(sprints) == 1:
        sprint = sprints[0]
        project = project_service.get_project(session, sprint.project_id)
        return FindJump(
            url=f"/projects/{project.key}/sprints/{sprint.id}",
            target="sprint",
            project_id=project.id,
            project_key=project.key,
            sprint_id=sprint.id,
        )
    return None


def _sprints_named(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
) -> Sequence[Sprint]:
    query = select(Sprint).where(func.lower(Sprint.name) == needle.lower())
    if project_id is not None:
        query = query.where(Sprint.project_id == project_id)
    query = _limit(query, Sprint.project_id, allowed)
    return session.scalars(query.order_by(Sprint.id)).all()


def match_totals(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None = None,
    notes_allowed: frozenset[int] | None = None,
) -> tuple[int, int, int, int, int]:
    """How many issues, projects, sprints, notes, and users match."""
    notes_allowed = allowed if notes_allowed is None else notes_allowed
    return (
        _count(session, _issue_stmt(needle, project_id, allowed=allowed)),
        _count(session, _project_stmt(needle, allowed=allowed)),
        _count(session, _sprint_stmt(needle, project_id, allowed=allowed)),
        _count(
            session,
            _note_stmt(needle, project_id, allowed=notes_allowed),
        ),
        _count(session, _user_stmt(needle)),
    )


def load_issue_hits(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    limit: int,
    offset: int,
    allowed: frozenset[int] | None = None,
) -> list[IssueHit]:
    rows = session.execute(
        _issue_stmt(needle, project_id, allowed=allowed)
        .order_by(Project.key, Issue.number)
        .offset(offset)
        .limit(limit),
    ).all()
    hits = []
    for issue, project in rows:
        hits.append(
            IssueHit(
                id=issue.id,
                key=issue_service.issue_key(issue, project),
                title=issue.title,
                type=issue.type,
                project_key=project.key,
                snippet=_issue_snippet(session, issue, project, needle),
            ),
        )
    return hits


def load_project_hits(
    session: Session,
    needle: str,
    *,
    limit: int,
    offset: int,
    allowed: frozenset[int] | None = None,
) -> list[ProjectHit]:
    rows = session.scalars(
        _project_stmt(needle, allowed=allowed)
        .order_by(Project.key)
        .offset(offset)
        .limit(limit),
    ).all()
    hits = []
    for project in rows:
        snippet = None
        if not _contains(project.key, needle) and not _contains(project.name, needle):
            snippet = _snippet(project.description, needle) or _snippet(
                project.readme,
                needle,
            )
        hits.append(
            ProjectHit(
                id=project.id, key=project.key, name=project.name, snippet=snippet
            ),
        )
    return hits


def load_sprint_hits(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    limit: int,
    offset: int,
    allowed: frozenset[int] | None = None,
) -> list[SprintHit]:
    rows = session.execute(
        _sprint_stmt(needle, project_id, allowed=allowed)
        .order_by(Project.key, Sprint.id)
        .offset(offset)
        .limit(limit),
    ).all()
    hits = []
    for sprint, project in rows:
        snippet = None
        if not _contains(sprint.name, needle):
            snippet = _snippet(sprint.goal, needle)
        hits.append(
            SprintHit(
                id=sprint.id,
                name=sprint.name,
                project_id=project.id,
                project_key=project.key,
                snippet=snippet,
            ),
        )
    return hits


def load_note_hits(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    limit: int,
    offset: int,
    allowed: frozenset[int] | None = None,
) -> list[NoteHit]:
    rows = session.execute(
        _note_stmt(needle, project_id, allowed=allowed)
        .order_by(Project.key, NoteSection.position, NotePage.position, NotePage.id)
        .offset(offset)
        .limit(limit),
    ).all()
    hits = []
    for page, section, project in rows:
        snippet = None
        if not _contains(page.title, needle):
            snippet = _snippet(page.body, needle) or _snippet(section.title, needle)
        hits.append(
            NoteHit(
                id=page.id,
                title=page.title,
                section_title=section.title,
                project_id=project.id,
                project_key=project.key,
                snippet=snippet,
            ),
        )
    return hits


def load_user_hits(
    session: Session,
    needle: str,
    *,
    limit: int,
    offset: int,
) -> list[UserHit]:
    rows = session.scalars(
        _user_stmt(needle).order_by(User.display_name).offset(offset).limit(limit),
    ).all()
    return [UserHit(display_name=user.display_name) for user in rows]


def _list_matches(
    session: Session,
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
    notes_allowed: frozenset[int] | None,
) -> FindResults:
    issues = load_issue_hits(
        session,
        needle,
        project_id,
        limit=PER_KIND + 1,
        offset=0,
        allowed=allowed,
    )
    projects = load_project_hits(
        session,
        needle,
        limit=PER_KIND + 1,
        offset=0,
        allowed=allowed,
    )
    sprints = load_sprint_hits(
        session,
        needle,
        project_id,
        limit=PER_KIND + 1,
        offset=0,
        allowed=allowed,
    )
    notes = load_note_hits(
        session,
        needle,
        project_id,
        limit=PER_KIND + 1,
        offset=0,
        allowed=notes_allowed,
    )
    users = load_user_hits(session, needle, limit=PER_KIND + 1, offset=0)
    return FindResults(
        query=needle,
        issues=issues[:PER_KIND],
        issues_more=len(issues) > PER_KIND,
        projects=projects[:PER_KIND],
        projects_more=len(projects) > PER_KIND,
        sprints=sprints[:PER_KIND],
        sprints_more=len(sprints) > PER_KIND,
        notes=notes[:PER_KIND],
        notes_more=len(notes) > PER_KIND,
        users=users[:PER_KIND],
        users_more=len(users) > PER_KIND,
    )


def _count(session: Session, stmt: Select[Any]) -> int:
    return int(session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)


def _like_pattern(needle: str) -> str:
    escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _issue_key_expr() -> ColumnElement[str]:
    return Project.key.concat(literal("-")).concat(cast(Issue.number, String))


def _keeps(project_id: int, allowed: frozenset[int] | None) -> bool:
    return allowed is None or project_id in allowed


def _limit[Row: tuple[Any, ...]](
    stmt: Select[Row],
    column: Any,
    allowed: frozenset[int] | None,
) -> Select[Row]:
    if allowed is None:
        return stmt
    if not allowed:
        return stmt.where(false())
    return stmt.where(column.in_(tuple(allowed)))


def _issue_stmt(
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
) -> Select[tuple[Issue, Project]]:
    matched = search.issue_text_match(needle)
    if matched is None:
        pattern = _like_pattern(needle)
        comment_ids = select(Comment.issue_id).where(
            Comment.body.ilike(pattern, escape="\\"),
        )
        matched = or_(
            Issue.title.ilike(pattern, escape="\\"),
            Issue.description.ilike(pattern, escape="\\"),
            Issue.definition_of_done.ilike(pattern, escape="\\"),
            Issue.location.ilike(pattern, escape="\\"),
            Issue.target_release.ilike(pattern, escape="\\"),
            _issue_key_expr().ilike(pattern, escape="\\"),
            Issue.id.in_(comment_ids),
        )
    stmt = (
        select(Issue, Project)
        .join(Project, Issue.project_id == Project.id)
        .where(matched)
    )
    if project_id is not None:
        stmt = stmt.where(Issue.project_id == project_id)
    return _limit(stmt, Issue.project_id, allowed)


def _issue_snippet(
    session: Session,
    issue: Issue,
    project: Project,
    needle: str,
) -> str | None:
    key = issue_service.issue_key(issue, project)
    if _contains(key, needle) or _contains(issue.title, needle):
        return None
    snippet = _snippet(issue.description, needle)
    if snippet is not None:
        return snippet
    snippet = _snippet(issue.definition_of_done, needle)
    if snippet is not None:
        return snippet
    snippet = _snippet(issue.location, needle)
    if snippet is not None:
        return snippet
    snippet = _snippet(issue.target_release, needle)
    if snippet is not None:
        return snippet
    comments = session.scalars(
        select(Comment).where(Comment.issue_id == issue.id).order_by(Comment.id),
    )
    for comment in comments:
        snippet = _snippet(comment.body, needle)
        if snippet is not None:
            return snippet
    return None


def _project_stmt(
    needle: str,
    *,
    allowed: frozenset[int] | None,
) -> Select[tuple[Project]]:
    matched = search.id_in_fts(
        "projects.id",
        "project_search",
        needle,
        ("key", "name", "description", "readme"),
    )
    if matched is None:
        pattern = _like_pattern(needle)
        matched = or_(
            Project.key.ilike(pattern, escape="\\"),
            Project.name.ilike(pattern, escape="\\"),
            Project.description.ilike(pattern, escape="\\"),
            Project.readme.ilike(pattern, escape="\\"),
        )
    stmt = select(Project).where(matched)
    return _limit(stmt, Project.id, allowed)


def _sprint_stmt(
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
) -> Select[tuple[Sprint, Project]]:
    matched = search.id_in_fts(
        "sprints.id",
        "sprint_search",
        needle,
        ("name", "goal"),
    )
    if matched is None:
        pattern = _like_pattern(needle)
        matched = or_(
            Sprint.name.ilike(pattern, escape="\\"),
            Sprint.goal.ilike(pattern, escape="\\"),
        )
    stmt = (
        select(Sprint, Project)
        .join(Project, Sprint.project_id == Project.id)
        .where(matched)
    )
    if project_id is not None:
        stmt = stmt.where(Sprint.project_id == project_id)
    return _limit(stmt, Sprint.project_id, allowed)


def _note_stmt(
    needle: str,
    project_id: int | None,
    *,
    allowed: frozenset[int] | None,
) -> Select[tuple[NotePage, NoteSection, Project]]:
    pattern = _like_pattern(needle)
    matched = or_(
        NotePage.title.ilike(pattern, escape="\\"),
        NotePage.body.ilike(pattern, escape="\\"),
        NoteSection.title.ilike(pattern, escape="\\"),
    )
    stmt = (
        select(NotePage, NoteSection, Project)
        .join(NoteSection, NotePage.section_id == NoteSection.id)
        .join(Project, NoteSection.project_id == Project.id)
        .where(matched)
    )
    if project_id is not None:
        stmt = stmt.where(NoteSection.project_id == project_id)
    return _limit(stmt, NoteSection.project_id, allowed)


def _user_stmt(needle: str) -> Select[tuple[User]]:
    matched = search.id_in_fts(
        "users.id",
        "user_search",
        needle,
        ("display_name",),
    )
    if matched is None:
        matched = User.display_name.ilike(_like_pattern(needle), escape="\\")
    return select(User).where(matched)


def _contains(haystack: str, needle: str) -> bool:
    return needle.casefold() in haystack.casefold()


def _snippet(text: str, needle: str) -> str | None:
    if not text:
        return None
    index = text.casefold().find(needle.casefold())
    if index < 0:
        return None
    start = max(0, index - SNIPPET_RADIUS)
    end = min(len(text), index + len(needle) + SNIPPET_RADIUS)
    excerpt = text[start:end].strip()
    if start > 0:
        excerpt = "…" + excerpt
    if end < len(text):
        excerpt = excerpt + "…"
    return excerpt
