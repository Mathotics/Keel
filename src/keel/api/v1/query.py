from fastapi import APIRouter, Request

from keel.api.v1.deps import SessionDep
from keel.api.v1.guards import AccessDep
from keel.domain.access import Permission
from keel.schemas.query import (
    QueryColumnRead,
    QueryRead,
    QueryRequest,
    QuerySchemaRead,
    QueryTableRead,
)
from keel.services import access as access_service
from keel.services import query as query_service
from keel.settings import KeelSettings

router = APIRouter(tags=["query"])


@router.get("/query/schema", response_model=QuerySchemaRead)
def query_schema(
    session: SessionDep,
    access: AccessDep,
) -> QuerySchemaRead:
    access_service.require(access, Permission.RUN_QUERY)
    tables = query_service.visible_schema(session, access)
    return QuerySchemaRead(
        tables=[
            QueryTableRead(
                name=table.name,
                columns=[
                    QueryColumnRead(name=column.name, type=column.type)
                    for column in table.columns
                ],
            )
            for table in tables
        ],
    )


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
