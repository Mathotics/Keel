from collections.abc import Callable

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from keel.domain.access import Permission, RoleCode
from keel.services import access as access_service
from keel.services import projects as project_service
from keel.services import users as user_service

_SKIP = {"BEGIN", "BEGIN IMMEDIATE", "COMMIT", "ROLLBACK"}


def _statements(engine: Engine, run: Callable[[], object]) -> list[str]:
    statements: list[str] = []

    def capture(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement.strip().upper() in _SKIP:
            return
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        run()
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    return statements


def test_global_grant_queries_do_not_grow_with_people(
    session: Session,
    engine: Engine,
) -> None:
    ada = user_service.create_user(session, "Ada")
    access_service.replace_global_roles(session, ada.id, frozenset({RoleCode.ADMIN}))
    access_service.replace_global_direct(
        session,
        ada.id,
        frozenset({Permission.VIEW_LOG_TRACKER}),
    )
    few = _statements(engine, lambda: access_service.global_grants(session))
    for name in ("Grace", "Lin", "Kay"):
        user_service.create_user(session, name)
    many = _statements(engine, lambda: access_service.global_grants(session))
    assert len(few) == len(many) == 3

    grants = {row.display_name: row for row in access_service.global_grants(session)}
    assert grants["Ada"].roles == frozenset({RoleCode.ADMIN})
    assert grants["Ada"].direct == frozenset({Permission.VIEW_LOG_TRACKER})
    assert grants["Grace"].roles == frozenset({RoleCode.MEMBER})
    assert grants["Grace"].direct == frozenset()


def test_project_grant_queries_do_not_grow_with_people(
    session: Session,
    engine: Engine,
) -> None:
    ada = user_service.create_user(session, "Ada")
    grace = user_service.create_user(session, "Grace")
    owner = user_service.create_user(session, "Owner")
    project = project_service.create_project(session, "KEEL", "Keel")
    access_service.replace_global_roles(session, owner.id, frozenset({RoleCode.OWNER}))
    access_service.set_project_role(session, ada.id, project.id, RoleCode.CONTRIBUTOR)
    actor = access_service.load_access(session, owner.id)
    access_service.save_project_grant(
        session,
        actor,
        project.id,
        grace.id,
        role=RoleCode.VIEWER,
        submitted_direct=frozenset({Permission.VIEW_ISSUES}),
    )
    few = _statements(
        engine, lambda: access_service.project_grants(session, project.id)
    )
    for name in ("Lin", "Kay"):
        user_service.create_user(session, name)
    many = _statements(
        engine, lambda: access_service.project_grants(session, project.id)
    )
    assert len(few) == len(many) == 3

    listed = {
        row.user_id: row for row in access_service.project_grants(session, project.id)
    }
    assert listed[ada.id].role is RoleCode.CONTRIBUTOR
    assert listed[ada.id].direct == frozenset()
    assert listed[grace.id].role is RoleCode.VIEWER
    assert listed[grace.id].direct == access_service.project_direct(
        session, grace.id, project.id
    )
    assert listed[owner.id].role is None


def test_later_checks_on_one_project_do_not_query_again(
    session: Session,
    engine: Engine,
) -> None:
    ada = user_service.create_user(session, "Ada")
    project = project_service.create_project(session, "KEEL", "Keel")
    access_service.set_project_role(session, ada.id, project.id, RoleCode.CONTRIBUTOR)
    actor = access_service.load_access(session, ada.id)
    assert access_service.holds_project(
        session, actor, project.id, Permission.VIEW_ISSUES
    )

    def check_again() -> None:
        assert access_service.holds_project(
            session, actor, project.id, Permission.EDIT_ISSUES
        )
        assert not access_service.holds_project(
            session, actor, project.id, Permission.DELETE_ISSUES
        )

    assert _statements(engine, check_again) == []
