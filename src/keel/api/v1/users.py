from fastapi import APIRouter, Response, status

from keel.api.paging import PageDep, set_page_headers
from keel.api.v1.deps import ActingUserDep, SessionDep
from keel.api.v1.guards import AccessDep
from keel.domain.access import Permission
from keel.domain.errors import CannotDeleteSelfError
from keel.schemas.access import PasswordReset
from keel.schemas.user import UserCreate, UserRead, UserUpdate
from keel.services import access as access_service
from keel.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserRead])
def list_users(
    session: SessionDep,
    response: Response,
    page: PageDep,
) -> list[UserRead]:
    set_page_headers(
        response,
        total=user_service.count_users(session),
        page=page,
    )
    return [
        UserRead.model_validate(user)
        for user in user_service.list_users(
            session,
            limit=page.limit,
            offset=page.offset,
        )
    ]


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    session: SessionDep,
    access: AccessDep,
) -> UserRead:
    access_service.require(access, Permission.CREATE_USERS)
    user = user_service.create_user(
        session,
        payload.display_name,
        payload.username,
        payload.password,
        require_password=True,
        email=payload.email,
    )
    return UserRead.model_validate(user)


@router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: int, session: SessionDep) -> UserRead:
    return UserRead.model_validate(user_service.get_user(session, user_id))


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    session: SessionDep,
    access: AccessDep,
) -> UserRead:
    access_service.assert_may_rename_user(session, access, user_id)
    user = user_service.rename_user(session, user_id, payload.display_name)
    return UserRead.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    session: SessionDep,
    acting: ActingUserDep,
    access: AccessDep,
) -> None:
    if acting is not None and acting.id == user_id:
        raise CannotDeleteSelfError(
            "Sign in as someone else before deleting this account.",
        )
    access_service.assert_may_delete_user(session, access, user_id)
    user_service.delete_user(session, user_id)


@router.post("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: int,
    payload: PasswordReset,
    session: SessionDep,
    access: AccessDep,
) -> None:
    access_service.reset_user_password(
        session,
        access,
        user_id,
        payload.password,
        payload.confirm,
    )
