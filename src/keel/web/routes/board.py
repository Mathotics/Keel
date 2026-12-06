from dataclasses import dataclass, replace
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from keel.domain.access import Permission
from keel.domain.enums import label
from keel.services import access as access_service
from keel.services import auto_sprint
from keel.services import boards as board_service
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services.boards import BoardLane
from keel.web.board_filters import BOARD_FILTERS_COOKIE
from keel.web.board_filters import encode_toggle as encode_filter_toggle
from keel.web.board_filters import parse_collapsed as parse_board_filters
from keel.web.board_lanes import (
    COLLAPSED_COOKIE,
    HIDDEN_COOKIE,
    encode_toggle,
    lane_key,
    parse_lanes,
)
from keel.web.context import ChromeDep, SessionDep, get_templates, page_context
from keel.web.filters import (
    FilterRequest,
    filter_context,
    filter_request,
    layout_pairs,
    read_bar,
    sprint_menu,
)
from keel.web.guards import require_project_key

router = APIRouter()
project_router = APIRouter(prefix="/projects")


@dataclass(frozen=True)
class LaneRow:
    """One sprint row, plus the cookie key the Minimize and Remove controls post."""

    key: str
    title: str
    count: int
    lane: BoardLane


def _lane_rows(
    lanes: tuple[BoardLane, ...],
    project_id: int | None,
    hidden: frozenset[str],
) -> tuple[tuple[LaneRow, ...], tuple[LaneRow, ...]]:
    shown: list[LaneRow] = []
    removed: list[LaneRow] = []
    for lane in lanes:
        key = lane_key(lane.sprint_id, project_id=project_id)
        title = lane.name
        if lane.state is not None:
            title = f"{title} ({label(lane.state)})"
        count = sum(len(column.cards) for column in lane.columns)
        row = LaneRow(key=key, title=title, count=count, lane=lane)
        if key in hidden:
            removed.append(row)
        else:
            shown.append(row)
    return tuple(shown), tuple(removed)


def _render(
    request: Request,
    chrome: ChromeDep,
    session: Session,
    raw: FilterRequest,
    *,
    action: str,
    project_id: int | None,
    show_project: bool,
    prefix: bool,
    by: list[str],
    error: str | None,
    project: object,
    has_projects: bool,
) -> HTMLResponse:
    grouping = board_service.parse_board_grouping(by)
    bar = read_bar(
        session,
        raw,
        base=action,
        include_projects=show_project,
        extra=layout_pairs(grouping),
        access=chrome.access,
    )
    criteria = replace(bar.criteria, hide_closed_in_completed_sprints=True)
    if project_id is None:
        criteria = issue_service.limit_projects(
            criteria,
            access_service.project_ids_holding(
                session, chrome.access, Permission.VIEW_BOARD
            ),
        )
    if project_id is None:
        board = board_service.master_board(session, filters=criteria)
        projects = list(project_service.list_projects(session))
        project_keys = {item.id: item.key for item in projects}
        has_projects = bool(projects)
    else:
        board = board_service.project_board(session, project_id, filters=criteria)
        project_keys = {}
    sprints = sprint_menu(
        session,
        project_id=project_id,
        project_ids=criteria.project_ids,
        limited=criteria.projects_limited,
    )
    prefs = parse_lanes(
        request.cookies.get(COLLAPSED_COOKIE),
        request.cookies.get(HIDDEN_COOKIE),
    )
    collapsed_filters = parse_board_filters(request.cookies.get(BOARD_FILTERS_COOKIE))
    shown, removed = _lane_rows(board.lanes, project_id, prefs.hidden)
    board_return = request.url.path
    if request.url.query:
        board_return = f"{board_return}?{request.url.query}"

    def board_lane_toggle(key: str) -> str:
        return encode_toggle(prefs.collapsed, key)

    return get_templates().TemplateResponse(
        request,
        "board.html",
        page_context(
            request,
            chrome,
            project=project,
            board=board,
            has_projects=has_projects,
            card_count=board_service.card_count(board),
            board_lanes=shown,
            hidden_board_lanes=removed,
            collapsed_board_lanes=prefs.collapsed,
            board_lane_toggle=board_lane_toggle,
            collapsed_board_filters=collapsed_filters,
            board_filters_toggle=encode_filter_toggle(collapsed_filters, "filters"),
            board_return=board_return,
            **filter_context(
                bar,
                action=action,
                show_project=show_project,
                show_layout=True,
                sprints=sprints,
                project_keys=project_keys,
                prefix=prefix,
                separate=grouping == "sprint",
                preserve=(),
                error=error,
            ),
        ),
    )


@router.get("/board", response_class=HTMLResponse)
def master_board_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
    by: list[str] = Query(default=[]),
    error: str | None = None,
) -> HTMLResponse:
    return _render(
        request,
        chrome,
        session,
        raw,
        action="/board",
        project_id=None,
        show_project=True,
        prefix=True,
        by=by,
        error=error,
        project=None,
        has_projects=False,
    )


@project_router.get(
    "/{key}/board",
    response_class=HTMLResponse,
    dependencies=[Depends(require_project_key(Permission.VIEW_BOARD))],
)
def board_page(
    key: str,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
    by: list[str] = Query(default=[]),
    error: str | None = None,
) -> HTMLResponse:
    project = project_service.get_project_by_key(session, key)
    auto_sprint.ensure_open(session, project.id)
    return _render(
        request,
        chrome,
        session,
        raw,
        action=f"/projects/{project.key}/board",
        project_id=project.id,
        show_project=False,
        prefix=False,
        by=by,
        error=error,
        project=project,
        has_projects=True,
    )
