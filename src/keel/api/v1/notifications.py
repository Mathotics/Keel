from fastapi import APIRouter, Response, status

from keel.api.paging import PageDep, set_page_headers
from keel.api.v1.deps import ActingUserDep, SessionDep
from keel.db.models import Notice
from keel.domain.enums import NotificationType
from keel.domain.errors import NotFoundError
from keel.schemas.notification import (
    NoticeRead,
    PhoneSetupRead,
    PhoneTokenWrite,
    PreferenceRead,
    PreferenceReplace,
)
from keel.services import notifications as notification_service
from keel.services import phone as phone_service
from keel.services.notifications import PreferenceChoice

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _user(acting: ActingUserDep) -> int:
    if acting is None:
        raise NotFoundError("Sign in.")
    return acting.id


def _notice(notice: Notice) -> NoticeRead:
    return NoticeRead(
        id=notice.id,
        type=NotificationType(notice.notice_type),
        actor_id=notice.actor_id,
        actor_name=notice.actor_name,
        issue_id=notice.issue_id,
        issue_key=notice.issue_key,
        issue_title=notice.issue_title,
        body=notice.body,
        read_at=notice.read_at,
        created_at=notice.created_at,
        deliver_at=notice.deliver_at,
    )


def _preference(choice: PreferenceChoice) -> PreferenceRead:
    return PreferenceRead(
        type=choice.type,
        email=choice.email,
        phone=choice.phone,
        bell=choice.bell,
    )


@router.get("", response_model=list[NoticeRead])
def list_notifications(
    session: SessionDep,
    acting: ActingUserDep,
    response: Response,
    page: PageDep,
) -> list[NoticeRead]:
    recipient_id = _user(acting)
    set_page_headers(
        response,
        total=notification_service.count_notices(session, recipient_id),
        page=page,
    )
    response.headers["X-Has-Unread"] = (
        "1" if notification_service.has_unread(session, recipient_id) else "0"
    )
    notices = notification_service.list_notices(
        session,
        recipient_id,
        limit=page.limit,
        offset=page.offset,
    )
    return [_notice(notice) for notice in notices]


@router.get("/preferences", response_model=list[PreferenceRead])
def read_preferences(
    session: SessionDep,
    acting: ActingUserDep,
) -> list[PreferenceRead]:
    choices = notification_service.effective_preferences(session, _user(acting))
    return [_preference(choice) for choice in choices]


@router.put("/preferences", response_model=list[PreferenceRead])
def replace_preferences(
    payload: PreferenceReplace,
    session: SessionDep,
    acting: ActingUserDep,
) -> list[PreferenceRead]:
    choices = notification_service.replace_preferences(
        session,
        _user(acting),
        [
            PreferenceChoice(
                type=item.type,
                email=item.email,
                phone=item.phone,
                bell=item.bell,
            )
            for item in payload.preferences
        ],
    )
    return [_preference(choice) for choice in choices]


@router.get("/phone", response_model=PhoneSetupRead)
def read_phone(session: SessionDep, acting: ActingUserDep) -> PhoneSetupRead:
    provider, url = phone_service.setup(session, _user(acting))
    return PhoneSetupRead(provider=provider, subscribe_url=url)


@router.put("/phone/token", status_code=status.HTTP_204_NO_CONTENT)
def save_phone_token(
    payload: PhoneTokenWrite,
    session: SessionDep,
    acting: ActingUserDep,
) -> Response:
    phone_service.register_token(session, _user(acting), payload.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/phone/token", status_code=status.HTTP_204_NO_CONTENT)
def delete_phone_token(
    payload: PhoneTokenWrite,
    session: SessionDep,
    acting: ActingUserDep,
) -> Response:
    phone_service.forget_token(session, _user(acting), payload.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{notice_id}/read", response_model=NoticeRead)
def mark_notification_read(
    notice_id: int,
    session: SessionDep,
    acting: ActingUserDep,
) -> NoticeRead:
    notice = notification_service.mark_read(session, _user(acting), notice_id)
    return _notice(notice)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_notifications(
    session: SessionDep,
    acting: ActingUserDep,
) -> Response:
    notification_service.delete_all_notices(session, _user(acting))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notification(
    notice_id: int,
    session: SessionDep,
    acting: ActingUserDep,
) -> Response:
    notification_service.delete_notice(session, _user(acting), notice_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
