from fastapi import APIRouter, Request

from keel.api.v1.deps import SessionDep
from keel.api.v1.guards import AccessDep
from keel.domain.access import Permission
from keel.schemas.query import QueryRead, QueryRequest
from keel.services import access as access_service
from keel.services import query as query_service
from keel.settings import KeelSettings

router = APIRouter(tags=["query"])


@router.post("/query", response_model=QueryRead)
def run_query(
    payload: QueryRequest,
    request: Request,
    session: SessionDep,
    access: AccessDep,
) -> QueryRead:
    access_service.require(access, Permission.RUN_QUERY)
    settings = request.app.state.settings
    assert isinstance(settings, KeelSettings)
    result = query_service.run_query(session, access, payload.sql, settings)
    return QueryRead(
        columns=list(result.columns),
        rows=[list(row) for row in result.rows],
        omitted=result.omitted,
        truncated=result.truncated,
    )
