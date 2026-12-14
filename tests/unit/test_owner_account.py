"""An Admin must not take over an Owner by password reset or rename."""

import pytest
from sqlalchemy.orm import Session

from keel.domain.access import Permission, RoleCode
from keel.domain.errors import GlobalGrantDeniedError, OwnerChangeDeniedError
from keel.services import access as access_service
from keel.services import users as user_service
from keel.services.access import Access
from keel.services.passwords import verify_password

NEW_PASSWORD = "replacement-secret"


def _person(session: Session, name: str, role: RoleCode) -> Access:
    user = user_service.create_user(session, name, name, "person-password-1")
    access_service.replace_global_roles(session, user.id, frozenset({role}))
    return access_service.load_access(session, user.id)


def test_an_admin_cannot_reset_an_owner_password(session: Session) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    admin = _person(session, "Admin", RoleCode.ADMIN)
    assert owner.user_id is not None
    person = user_service.get_user(session, owner.user_id)
    before = person.password_hash

    with pytest.raises(OwnerChangeDeniedError):
        access_service.reset_user_password(
            session,
            admin,
            owner.user_id,
            NEW_PASSWORD,
            NEW_PASSWORD,
        )

    assert person.password_hash == before
    assert person.password_hash is not None
    assert verify_password(person.password_hash, "person-password-1")


def test_an_admin_can_reset_another_admins_password(session: Session) -> None:
    admin = _person(session, "Admin", RoleCode.ADMIN)
    other = _person(session, "Other", RoleCode.ADMIN)
    assert other.user_id is not None

    access_service.reset_user_password(
        session,
        admin,
        other.user_id,
        NEW_PASSWORD,
        NEW_PASSWORD,
    )

    person = user_service.get_user(session, other.user_id)
    assert person.password_hash is not None
    assert verify_password(person.password_hash, NEW_PASSWORD)


def test_an_owner_can_reset_another_owners_password(session: Session) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    other = _person(session, "Other", RoleCode.OWNER)
    assert other.user_id is not None

    access_service.reset_user_password(
        session,
        owner,
        other.user_id,
        NEW_PASSWORD,
        NEW_PASSWORD,
    )

    person = user_service.get_user(session, other.user_id)
    assert person.password_hash is not None
    assert verify_password(person.password_hash, NEW_PASSWORD)


def test_an_admin_cannot_rename_an_owner(session: Session) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    admin = _person(session, "Admin", RoleCode.ADMIN)
    assert owner.user_id is not None

    with pytest.raises(OwnerChangeDeniedError):
        access_service.assert_may_rename_user(session, admin, owner.user_id)

    assert user_service.get_user(session, owner.user_id).display_name == "Owner"


def test_an_admin_can_rename_another_admin(session: Session) -> None:
    admin = _person(session, "Admin", RoleCode.ADMIN)
    other = _person(session, "Other", RoleCode.ADMIN)
    assert other.user_id is not None

    access_service.assert_may_rename_user(session, admin, other.user_id)
    renamed = user_service.rename_user(session, other.user_id, "Other Admin")

    assert renamed.display_name == "Other Admin"


def test_an_owner_can_rename_another_owner(session: Session) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    other = _person(session, "Other", RoleCode.OWNER)
    assert other.user_id is not None

    access_service.assert_may_rename_user(session, owner, other.user_id)
    renamed = user_service.rename_user(session, other.user_id, "Other Owner")

    assert renamed.display_name == "Other Owner"


def _save(session: Session, actor: Access, user_id: int, *, admin: bool) -> None:
    access_service.save_global_grant(
        session,
        actor,
        user_id,
        requested_owner=False,
        requested_admin=admin,
        requested_editor=False,
        requested_custom=False,
        requested_no_access=False,
        submitted_direct=frozenset(),
    )


def test_only_an_owner_or_admin_can_grant_admin(session: Session) -> None:
    owner = _person(session, "Owner", RoleCode.OWNER)
    manager_user = user_service.create_user(
        session,
        "Manager",
        "Manager",
        "person-password-1",
    )
    access_service.replace_global_roles(
        session,
        manager_user.id,
        frozenset({RoleCode.CUSTOM}),
    )
    access_service.replace_global_direct(
        session,
        manager_user.id,
        frozenset(
            {
                Permission.DISPLAY_ADMIN_MENU,
                Permission.VIEW_GLOBAL_RBAC,
                Permission.MANAGE_GLOBAL_RBAC,
            }
        ),
    )
    manager = access_service.load_access(session, manager_user.id)
    target = _person(session, "Bea", RoleCode.MEMBER)
    assert target.user_id is not None
    with pytest.raises(GlobalGrantDeniedError):
        _save(session, manager, target.user_id, admin=True)
    with pytest.raises(GlobalGrantDeniedError):
        _save(session, manager, manager_user.id, admin=False)
    granted = access_service.save_global_grant(
        session,
        owner,
        target.user_id,
        requested_owner=False,
        requested_admin=True,
        requested_editor=False,
        requested_custom=False,
        requested_no_access=False,
        submitted_direct=frozenset(),
    )
    assert RoleCode.ADMIN in granted.roles
    admin = access_service.load_access(session, target.user_id)
    other = _person(session, "Cara", RoleCode.MEMBER)
    assert other.user_id is not None
    access_service.save_global_grant(
        session,
        admin,
        other.user_id,
        requested_owner=False,
        requested_admin=True,
        requested_editor=False,
        requested_custom=False,
        requested_no_access=False,
        submitted_direct=frozenset(),
    )
    with pytest.raises(GlobalGrantDeniedError):
        _save(session, admin, target.user_id, admin=True)
