from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from keel.domain.access import Permission
from keel.services import auto_sprint
from keel.services import backlog as backlog_service
from keel.services import projects as project_service
from keel.services import sprints as sprint_service
from keel.services import users as user_service
from keel.web.context import ChromeDep, SessionDep, get_templates, page_context
from keel.web.filters import (
    FilterRequest,
    filter_context,
    filter_request,
    read_bar,
    sprint_menu,
)
from keel.web.guards import require_project_key
from keel.web.paging import DEFAULT_PAGE_SIZE, PagerRequest, one_pager, page_rows

router = APIRouter(prefix="/projects")


@router.get(
    "/{key}/backlog",
    response_class=HTMLResponse,
    dependencies=[Depends(require_project_key(Permission.VIEW_BACKLOG))],
)
def backlog_page(
    key: str,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    raw: Annotated[FilterRequest, Depends(filter_request)],
    error: str | None = None,
    page: int = 1,
    size: int = DEFAULT_PAGE_SIZE,
) -> HTMLResponse:
    project = project_service.get_project_by_key(session, key)
    auto_sprint.ensure_open(session, project.id)
    action = f"/projects/{project.key}/backlog"
    bar = read_bar(
        session,
        raw,
        base=action,
        include_projects=False,
        access=chrome.access,
    )
    backlog = backlog_service.project_backlog(
        session,
        project.id,
        filters=bar.criteria,
    )
    pager = one_pager(
        action,
        PagerRequest(
            label="Issues per page",
            field_id="backlog-issue-size",
            aria_label="Backlog pages",
            empty="0 issues",
            total=len(backlog),
            page=page,
            size=size,
            keep=bar.fields,
        ),
    )
    visible = page_rows(backlog, pager.window)
    names = user_service.display_names(
        session, (item.issue.assignee_id for item in visible)
    )
    return get_templates().TemplateResponse(
        request,
        "backlog.html",
        page_context(
            request,
            chrome,
            project=project,
            issues=visible,
            names=names,
            schedule_sprints=sprint_service.list_assignable_sprints(
                session, project.id
            ),
            pager=pager,
            **filter_context(
                bar,
                action=action,
                show_project=False,
                show_layout=False,
                sprints=sprint_menu(
                    session,
                    project_id=project.id,
                    project_ids=(),
                ),
                project_keys={},
                prefix=False,
                separate=False,
                preserve=(),
                error=error,
            ),
        ),
    )
