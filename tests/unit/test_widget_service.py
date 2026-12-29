import pytest
from sqlalchemy.orm import Session

from keel.domain.access import RoleCode
from keel.domain.errors import InvalidWidgetError, NotFoundError, PermissionDeniedError
from keel.services import access as access_service
from keel.services import users as user_service
from keel.services import widgets as widget_service
from keel.services.access import Access
from keel.settings import KeelSettings


def _person(session: Session, name: str, role: RoleCode) -> Access:
    user = user_service.create_user(
        session,
        name,
        name,
        "person-password-1",
        email=f"{name.lower()}@example.com",
    )
    access_service.replace_global_roles(session, user.id, frozenset({role}))
    return access_service.load_access(session, user.id)


def test_create_update_reorder_and_delete(
    session: Session,
    settings: KeelSettings,
) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    assert owner.user_id is not None
    first = widget_service.create_widget(
        session,
        owner,
        settings,
        widget_type="sql_table",
        title="One",
        sql="SELECT 1 AS n",
        row_limit=5,
        refresh_seconds=30,
        layout={"width": 2, "height": 1},
    )
    second = widget_service.create_widget(
        session,
        owner,
        settings,
        widget_type="sql_table",
        title="Two",
        sql="SELECT 2 AS n",
    )
    updated = widget_service.update_widget(
        session,
        owner,
        settings,
        first.id,
        title="Uno",
        sql="SELECT 3 AS n",
        row_limit=None,
        refresh_seconds=0,
        layout={"width": 1, "height": 2},
    )
    assert updated.title == "Uno"
    assert updated.sql == "SELECT 3 AS n"
    assert updated.row_limit is None
    moved = widget_service.move_widget(
        session,
        owner.user_id,
        second.id,
        "up",
        settings,
    )
    assert [item.id for item in moved] == [second.id, first.id]
    resized = widget_service.resize_widget(
        session,
        owner,
        settings,
        first.id,
        width=2,
        height=1,
    )
    assert resized.layout == {"width": 2, "height": 1}
    widget_service.delete_widget(session, owner.user_id, second.id)
    remaining = widget_service.list_widgets(session, owner.user_id, settings)
    assert [item.title for item in remaining] == ["Uno"]
    assert remaining[0].position == 0


def test_invalid_widget_and_missing_owner_are_refused(
    session: Session,
    settings: KeelSettings,
) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    member = _person(session, "Member", RoleCode.MEMBER)
    with pytest.raises(InvalidWidgetError):
        widget_service.create_widget(
            session,
            owner,
            settings,
            widget_type="chart",
            title="Nope",
            sql="SELECT 1",
        )
    with pytest.raises(PermissionDeniedError):
        widget_service.create_widget(
            session,
            member,
            settings,
            widget_type="sql_table",
            title="Hidden",
            sql="SELECT 1",
        )
    created = widget_service.create_widget(
        session,
        owner,
        settings,
        widget_type="sql_table",
        title="Mine",
        sql="SELECT 1",
    )
    assert member.user_id is not None
    with pytest.raises(NotFoundError):
        widget_service.get_widget(session, member.user_id, created.id, settings)
    with pytest.raises(InvalidWidgetError):
        widget_service.reorder_widgets(session, owner.user_id or 0, [], settings)
