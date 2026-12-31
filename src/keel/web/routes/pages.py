from dataclasses import dataclass
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse

from keel.db.models import Project
from keel.domain.access import Permission
from keel.domain.chart import chart_error, chart_from_rows
from keel.domain.enums import (
    INITIAL_PRIORITY,
    IssuePriority,
    IssueStatus,
    IssueType,
    impacts_in_rank_order,
    priorities_in_rank_order,
    risk_assessments_in_rank_order,
    statuses_in_workflow_order,
    types_in_hierarchy_order,
)
from keel.domain.errors import NotFoundError, WidgetKeyError
from keel.domain.widget import (
    INBOX_WIDGET_TITLES,
    SQL_WIDGET_CHOICES,
    is_chart_widget,
    is_inbox_widget,
    is_sql_widget,
)
from keel.paths import license_text
from keel.services import access as access_service
from keel.services import calendar as calendar_service
from keel.services import gantt as gantt_service
from keel.services import home as home_service
from keel.services import issues as issue_service
from keel.services import linkmap as linkmap_service
from keel.services import lookup as lookup_service
from keel.services import projects as project_service
from keel.services import sprints as sprint_service
from keel.services import wbs as wbs_service
from keel.services import widgets as widget_service
from keel.settings import KeelSettings
from keel.web.chart import chart_svg
from keel.web.context import Chrome, ChromeDep, SessionDep, get_templates, page_context
from keel.web.filters import (
    FilterRequest,
    date_pairs,
    filter_context,
    filter_request,
    read_bar,
    sprint_menu,
)
from keel.web.inbox import INBOX_COOKIE, encode_toggle, parse_collapsed
from keel.web.widgets import home_cards, preview_card

router = APIRouter()


@dataclass(frozen=True)
class IssueDraft:
    """Values kept when Assign to me or Assign to active sprint redisplays Create."""

    type: IssueType = IssueType.STORY
    title: str = ""
    description: str = ""
    definition_of_done: str = ""
    location: str = ""
    target_release: str = ""
    status: IssueStatus = IssueStatus.TODO
    priority: IssuePriority = INITIAL_PRIORITY
    impact: str = ""
    risk_assessment: str = ""
    parent_label: str = ""
    assignee_label: str = ""
    approver_label: str = ""
    sprint_id: str = ""
    start_at: str = ""
    due_at: str = ""
    estimate: str = ""
    remaining: str = ""
    spent: str = ""
    points: str = ""
    business_value: str = ""
    planned_value: str = ""
    earned_value: str = ""
    actual_cost: str = ""
    labels: str = ""


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    error: str | None = None,
) -> HTMLResponse:
    """Personal inbox for the acting user; `/projects` stays the directory."""
    loaded = _load_home(request, chrome, session)
    return render_home(
        request,
        chrome,
        session,
        inbox=loaded["inbox"],  # type: ignore[arg-type]
        has_projects=bool(loaded["has_projects"]),
        collapsed=loaded["collapsed"],
        inbox_toggle=loaded["inbox_toggle"],
        error=error,
    )


def render_home(
    request: Request,
    chrome: Chrome,
    session: SessionDep,
    *,
    inbox: home_service.HomeInbox,
    has_projects: bool,
    collapsed: object,
    inbox_toggle: object,
    error: str | None = None,
    preview: dict[str, object] | None = None,
) -> HTMLResponse:
    settings = request.app.state.settings
    assert isinstance(settings, KeelSettings)
    widget_form = _widget_form(request, chrome, session, settings)
    collapsed_keys = collapsed if isinstance(collapsed, frozenset) else frozenset()
    cards = home_cards(
        session,
        chrome.access,
        settings,
        request,
        inbox,
        collapsed_keys,
    )
    preview_result = None
    preview_error = ""
    preview_rows: tuple[tuple[object, ...], ...] = ()
    preview_chart = ""
    if preview is not None:
        raw_limit = preview.get("row_limit")
        preview_limit = raw_limit if isinstance(raw_limit, int) else None
        preview_result, preview_error, preview_rows = preview_card(
            session,
            chrome.access,
            settings,
            str(preview.get("sql") or ""),
            preview_limit,
        )
        preview_kind = str(preview.get("widget_type") or "")
        if (
            preview_result is not None
            and not preview_error
            and is_chart_widget(preview_kind)
            and preview_rows
        ):
            try:
                preview_chart = chart_svg(
                    chart_from_rows(
                        preview_kind,
                        preview_result.columns,
                        preview_rows,
                    ),
                    str(preview.get("title") or "Chart"),
                )
            except ValueError as exc:
                preview_error = chart_error(str(exc))
        if widget_form is None:
            widget_form = {}
        widget_form = {**widget_form, **preview}
        widget_form.setdefault("sql_choices", SQL_WIDGET_CHOICES)
    return get_templates().TemplateResponse(
        request,
        "home.html",
        page_context(
            request,
            chrome,
            inbox=inbox,
            has_projects=has_projects,
            statuses=statuses_in_workflow_order(),
            collapsed_inbox=collapsed,
            inbox_toggle=inbox_toggle,
            error=error,
            widget_cards=cards,
            widget_form=widget_form,
            can_add_widget=chrome.current_user is not None,
            can_add_sql=chrome.access.allows(Permission.RUN_QUERY.value),
            preview_result=preview_result,
            preview_error=preview_error,
            preview_rows=preview_rows,
            preview_chart=preview_chart,
        ),
    )


def _widget_form(
    request: Request,
    chrome: Chrome,
    session: SessionDep,
    settings: KeelSettings,
) -> dict[str, object] | None:
    wanted = request.query_params.get("widget")
    if not wanted:
        return None
    if chrome.current_user is None:
        return None
    missing = widget_service.missing_inbox_types(session, chrome.current_user.id)
    can_sql = chrome.access.allows(Permission.RUN_QUERY.value)
    if wanted == "new":
        if not missing and not can_sql:
            return None
        chosen = request.query_params.get("type") or (
            "sql_table" if can_sql else missing[0][0]
        )
        inbox = is_inbox_widget(chosen)
        kind = chosen if inbox or is_sql_widget(chosen) else "sql_table"
        chart = is_chart_widget(kind)
        return {
            "id": "",
            "widget_type": kind,
            "title": INBOX_WIDGET_TITLES.get(chosen, ""),
            "sql": "",
            "row_limit": "",
            "refresh_seconds": 0,
            "width": 2 if inbox or chart else 1,
            "height": 2 if chart else 1,
            "inbox": inbox,
            "missing_inbox": missing,
            "can_add_sql": can_sql,
            "sql_choices": SQL_WIDGET_CHOICES,
        }
    if not wanted.isdigit():
        return None
    try:
        widget = widget_service.get_widget(
            session,
            chrome.current_user.id,
            int(wanted),
            settings,
        )
    except (NotFoundError, WidgetKeyError):
        return None
    inbox = is_inbox_widget(widget.widget_type)
    return {
        "id": widget.id,
        "widget_type": widget.widget_type,
        "title": widget.title,
        "sql": widget.sql,
        "row_limit": "" if widget.row_limit is None else widget.row_limit,
        "refresh_seconds": widget.refresh_seconds,
        "width": widget.layout["width"],
        "height": widget.layout["height"],
        "inbox": inbox,
        "missing_inbox": missing,
        "can_add_sql": can_sql,
        "sql_choices": SQL_WIDGET_CHOICES,
    }


def _load_home(
    request: Request,
    chrome: Chrome,
    session: SessionDep,
) -> dict[str, object]:
    inbox = home_service.HomeInbox()
    visible_projects = access_service.project_ids_holding(
        session, chrome.access, Permission.VIEW_ISSUES
    )
    if chrome.current_user is not None:
        inbox = home_service.personal_inbox(
            session,
            chrome.current_user.id,
            project_ids=visible_projects,
        )
    collapsed = parse_collapsed(request.cookies.get(INBOX_COOKIE))

    def inbox_toggle(key: str) -> str:
        return encode_toggle(collapsed, key)

    return {
        "inbox": inbox,
        "has_projects": _has_visible_projects(session, visible_projects),
        "collapsed": collapsed,
        "inbox_toggle": inbox_toggle,
    }


def _has_visible_projects(
    session: SessionDep,
    project_ids: frozenset[int] | None,
) -> bool:
    if project_ids is None:
        return bool(project_service.list_projects(session))
    return bool(project_ids)


def _query_int(request: Request, name: str, default: int) -> int:
    """A query integer, or the default when the name is absent."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RequestValidationError(
            [
                {
                    "type": "int_parsing",
                    "loc": ("query", name),
                    "msg": "Input should be a valid integer",
                    "input": raw,
                }
            ]
        ) from exc


@router.get("/calendar", response_class=HTMLResponse)
def calendar_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
    month: str | None = None,
    year: int | None = None,
    month_num: int | None = None,
    view: str | None = None,
    week: str | None = None,
    day: str | None = None,
    day_num: int | None = None,
    when: str | None = None,
) -> HTMLResponse:
    """Month, week, or day of issues assigned to the acting user."""
    return _calendar_page(
        request,
        chrome,
        session,
        raw,
        project=None,
        assignee_id=None if chrome.current_user is None else chrome.current_user.id,
        month=month,
        year=year,
        month_num=month_num,
        view=view,
        week=week,
        day=day,
        day_num=day_num,
        when=when,
        base="/calendar",
    )


def _calendar_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: FilterRequest,
    *,
    project: Project | None,
    assignee_id: int | None,
    month: str | None,
    year: int | None,
    month_num: int | None,
    view: str | None,
    week: str | None,
    day: str | None,
    day_num: int | None,
    when: str | None,
    base: str,
) -> HTMLResponse:
    mode = calendar_service.parse_mode(when)
    kept = tuple(pair for pair in date_pairs(request) if pair[0] != "when")
    if mode != "start":
        kept = (*kept, ("when", mode))
    bar = read_bar(
        session,
        raw,
        base=base,
        include_projects=project is None,
        extra=kept,
        access=chrome.access,
    )
    criteria = bar.criteria
    if project is None:
        criteria = issue_service.limit_projects(
            criteria,
            access_service.project_ids_holding(
                session, chrome.access, Permission.VIEW_CALENDAR
            ),
        )
    shown = calendar_service.open_calendar(
        session,
        assignee_id,
        view=view,
        month=month,
        week=week,
        day=day,
        year=year,
        month_num=month_num,
        day_num=day_num,
        today=date.today(),
        project_id=None if project is None else project.id,
        base=base,
        filters=criteria,
        mode=mode,
    )
    projects = list(project_service.list_projects(session))
    scope = None if project is None else project.id
    return get_templates().TemplateResponse(
        request,
        "calendar.html",
        page_context(
            request,
            chrome,
            project=project,
            calendar=shown,
            **filter_context(
                bar,
                action=base,
                show_project=project is None,
                show_layout=False,
                sprints=sprint_menu(
                    session,
                    project_id=scope,
                    project_ids=criteria.project_ids,
                    limited=criteria.projects_limited,
                ),
                project_keys={item.id: item.key for item in projects},
                prefix=project is None,
                separate=False,
                preserve=kept,
                error=None,
            ),
        ),
    )


@router.get("/gantt", response_class=HTMLResponse)
def gantt_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
    month: str | None = None,
    year: int | None = None,
    month_num: int | None = None,
    view: str | None = None,
) -> HTMLResponse:
    """Month, quarter, or year of issues assigned to the acting user."""
    return _gantt_page(
        request,
        chrome,
        session,
        raw,
        project=None,
        assignee_id=None if chrome.current_user is None else chrome.current_user.id,
        month=month,
        year=year,
        month_num=month_num,
        view=view,
        base="/gantt",
    )


def _gantt_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: FilterRequest,
    *,
    project: Project | None,
    assignee_id: int | None,
    month: str | None,
    year: int | None,
    month_num: int | None,
    view: str | None,
    base: str,
) -> HTMLResponse:
    kept = _gantt_kept(request)
    bar = read_bar(
        session,
        raw,
        base=base,
        include_projects=project is None,
        extra=kept,
        access=chrome.access,
    )
    criteria = bar.criteria
    if project is None:
        criteria = issue_service.limit_projects(
            criteria,
            access_service.project_ids_holding(
                session, chrome.access, Permission.VIEW_GANTT
            ),
        )
    shown = gantt_service.open_gantt(
        session,
        assignee_id,
        view=view,
        month=month,
        year=year,
        month_num=month_num,
        today=date.today(),
        project_id=None if project is None else project.id,
        base=base,
        filters=criteria,
    )
    projects = list(project_service.list_projects(session))
    scope = None if project is None else project.id
    return get_templates().TemplateResponse(
        request,
        "gantt.html",
        page_context(
            request,
            chrome,
            project=project,
            gantt=shown,
            **filter_context(
                bar,
                action=base,
                show_project=project is None,
                show_layout=False,
                sprints=sprint_menu(
                    session,
                    project_id=scope,
                    project_ids=criteria.project_ids,
                    limited=criteria.projects_limited,
                ),
                project_keys={item.id: item.key for item in projects},
                prefix=project is None,
                separate=False,
                preserve=kept,
                error=None,
            ),
        ),
    )


@router.get("/wbs", response_class=HTMLResponse)
def wbs_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
) -> HTMLResponse:
    """Issues assigned to the acting user, arranged as a work breakdown."""
    return _wbs_page(
        request,
        chrome,
        session,
        raw,
        project=None,
        assignee_id=None if chrome.current_user is None else chrome.current_user.id,
        base="/wbs",
    )


def _wbs_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: FilterRequest,
    *,
    project: Project | None,
    assignee_id: int | None,
    base: str,
) -> HTMLResponse:
    layout = wbs_service.parse_layout(request.query_params.get("layout"))
    breakdown = wbs_service.parse_breakdown(request.query_params.get("by"))
    explicit = request.query_params.get("fields") == "1" or bool(
        request.query_params.getlist("show")
    )
    chosen = wbs_service.chosen_fields(
        request.query_params.getlist("show"),
        explicit=explicit,
    )
    kept = wbs_service.kept_pairs(
        layout,
        chosen,
        explicit=explicit,
        breakdown=breakdown,
    )
    bar = read_bar(
        session,
        raw,
        base=base,
        include_projects=project is None,
        extra=kept,
        access=chrome.access,
    )
    criteria = bar.criteria
    if project is None:
        criteria = issue_service.limit_projects(
            criteria,
            access_service.project_ids_holding(
                session, chrome.access, Permission.VIEW_WBS
            ),
        )
    shown = wbs_service.open_wbs(
        session,
        assignee_id,
        project_id=None if project is None else project.id,
        base=base,
        filters=criteria,
        layout=layout,
        show=tuple(chosen),
        explicit=explicit,
        breakdown=breakdown,
    )
    projects = list(project_service.list_projects(session))
    scope = None if project is None else project.id
    return get_templates().TemplateResponse(
        request,
        "wbs.html",
        page_context(
            request,
            chrome,
            project=project,
            wbs=shown,
            **filter_context(
                bar,
                action=base,
                show_project=project is None,
                show_layout=False,
                sprints=sprint_menu(
                    session,
                    project_id=scope,
                    project_ids=criteria.project_ids,
                    limited=criteria.projects_limited,
                ),
                project_keys={item.id: item.key for item in projects},
                prefix=project is None,
                separate=False,
                preserve=kept,
                error=None,
            ),
        ),
    )


@router.get("/links", response_class=HTMLResponse)
def links_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
) -> HTMLResponse:
    """Issues assigned to the acting user, with parent and dependency lines."""
    return _links_page(
        request,
        chrome,
        session,
        raw,
        project=None,
        assignee_id=None if chrome.current_user is None else chrome.current_user.id,
        base="/links",
    )


def _links_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: FilterRequest,
    *,
    project: Project | None,
    assignee_id: int | None,
    base: str,
) -> HTMLResponse:
    bar = read_bar(
        session,
        raw,
        base=base,
        include_projects=project is None,
        extra=(),
        access=chrome.access,
    )
    criteria = bar.criteria
    if project is None:
        criteria = issue_service.limit_projects(
            criteria,
            access_service.project_ids_holding(
                session, chrome.access, Permission.VIEW_LINKS
            ),
        )
    shown = linkmap_service.open_linkmap(
        session,
        assignee_id,
        project_id=None if project is None else project.id,
        filters=criteria,
    )
    projects = list(project_service.list_projects(session))
    scope = None if project is None else project.id
    return get_templates().TemplateResponse(
        request,
        "links.html",
        page_context(
            request,
            chrome,
            project=project,
            chart=shown,
            **filter_context(
                bar,
                action=base,
                show_project=project is None,
                show_layout=False,
                sprints=sprint_menu(
                    session,
                    project_id=scope,
                    project_ids=criteria.project_ids,
                    limited=criteria.projects_limited,
                ),
                project_keys={item.id: item.key for item in projects},
                prefix=project is None,
                separate=False,
                preserve=(),
                error=None,
            ),
        ),
    )


def _gantt_kept(request: Request) -> tuple[tuple[str, str], ...]:
    """Keep the gantt scale and dropdowns. Other date params belong to the calendar."""
    kept: list[tuple[str, str]] = []
    for key, value in date_pairs(request):
        if key not in {"view", "month", "year", "month_num"}:
            continue
        if key == "view" and value not in {"quarter", "year"}:
            continue
        kept.append((key, value))
    return tuple(kept)


def render_create_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    *,
    project: str | None = None,
    error: str | None = None,
    draft: IssueDraft | None = None,
) -> HTMLResponse:
    filled = draft or IssueDraft()
    projects = project_service.list_projects(session)
    chosen = None
    project_label = ""
    project_error = None
    if project and project.strip():
        chosen, project_label, project_error = lookup_service.interpret_project(
            session,
            project,
        )
    elif len(projects) == 1:
        chosen = projects[0]
        project_label = lookup_service.project_field_value(chosen)
    sprints = []
    if chosen is not None:
        sprints = list(sprint_service.list_assignable_sprints(session, chosen.id))
    return get_templates().TemplateResponse(
        request,
        "create.html",
        page_context(
            request,
            chrome,
            projects=projects,
            project=chosen,
            project_label=project_label,
            error=error or project_error,
            issue_types=types_in_hierarchy_order(),
            default_type=filled.type,
            statuses=statuses_in_workflow_order(),
            default_status=filled.status,
            priorities=priorities_in_rank_order(),
            default_priority=filled.priority,
            impacts=impacts_in_rank_order(),
            risk_assessments=risk_assessments_in_rank_order(),
            sprints=sprints,
            draft=filled,
            client_key=issue_service.new_client_key(),
        ),
    )


@router.get("/create", response_class=HTMLResponse)
def create_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    project: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    return render_create_page(
        request,
        chrome,
        session,
        project=project,
        error=error,
    )


@router.get("/license", response_class=HTMLResponse)
def license_page(request: Request, chrome: ChromeDep) -> HTMLResponse:
    return get_templates().TemplateResponse(
        request,
        "license.html",
        page_context(request, chrome, license_text=license_text()),
    )
