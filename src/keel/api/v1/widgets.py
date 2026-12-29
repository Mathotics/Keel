from fastapi import APIRouter, Request, Response, status

from keel.api.v1.deps import SessionDep
from keel.api.v1.guards import AccessDep
from keel.domain.errors import PermissionDeniedError
from keel.schemas.widget import WidgetCreate, WidgetOrder, WidgetRead, WidgetUpdate
from keel.services import widgets as widget_service
from keel.services.access import DENIED, Access
from keel.services.widgets import WidgetView
from keel.settings import KeelSettings

router = APIRouter(tags=["widgets"])


@router.get("/widgets", response_model=list[WidgetRead])
def list_widgets(
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> list[WidgetRead]:
    return [
        _read(widget)
        for widget in widget_service.list_widgets(
            session,
            _user_id(access),
            _settings(request),
        )
    ]


@router.post("/widgets", response_model=WidgetRead, status_code=status.HTTP_201_CREATED)
def create_widget(
    payload: WidgetCreate,
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> WidgetRead:
    created = widget_service.create_widget(
        session,
        access,
        _settings(request),
        widget_type=payload.widget_type,
        title=payload.title,
        sql=payload.sql,
        row_limit=payload.row_limit,
        refresh_seconds=payload.refresh_seconds,
        layout=None if payload.layout is None else payload.layout.model_dump(),
    )
    return _read(created)


@router.put("/widgets/order", response_model=list[WidgetRead])
def reorder_widgets(
    payload: WidgetOrder,
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> list[WidgetRead]:
    ordered = widget_service.reorder_widgets(
        session,
        _user_id(access),
        payload.ids,
        _settings(request),
    )
    return [_read(widget) for widget in ordered]


@router.get("/widgets/{widget_id}", response_model=WidgetRead)
def read_widget(
    widget_id: int,
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> WidgetRead:
    return _read(
        widget_service.get_widget(
            session,
            _user_id(access),
            widget_id,
            _settings(request),
        ),
    )


@router.patch("/widgets/{widget_id}", response_model=WidgetRead)
def update_widget(
    widget_id: int,
    payload: WidgetUpdate,
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> WidgetRead:
    changes = payload.model_dump(exclude_unset=True)
    layout = changes.pop("layout", None)
    updated = widget_service.update_widget(
        session,
        access,
        _settings(request),
        widget_id,
        title=changes.get("title"),
        sql=changes.get("sql"),
        row_limit=changes["row_limit"] if "row_limit" in changes else ...,
        refresh_seconds=changes.get("refresh_seconds"),
        layout=layout,
        position=changes.get("position"),
    )
    return _read(updated)


@router.delete("/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget(
    widget_id: int,
    session: SessionDep,
    access: AccessDep,
) -> Response:
    widget_service.delete_widget(session, _user_id(access), widget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _read(widget: WidgetView) -> WidgetRead:
    created = widget.created_at
    updated = widget.updated_at
    return WidgetRead(
        id=widget.id,
        widget_type=widget.widget_type,
        title=widget.title,
        sql=widget.sql,
        row_limit=widget.row_limit,
        refresh_seconds=widget.refresh_seconds,
        position=widget.position,
        layout=widget.layout,
        created_at=created,
        updated_at=updated,
    )


def _settings(request: Request) -> KeelSettings:
    settings = request.app.state.settings
    assert isinstance(settings, KeelSettings)
    return settings


def _user_id(access: Access) -> int:
    if access.user_id is None:
        raise PermissionDeniedError(DENIED)
    return access.user_id
