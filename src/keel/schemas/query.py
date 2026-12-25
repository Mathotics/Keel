from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1)


class QueryRead(BaseModel):
    columns: list[str]
    rows: list[list[object]]
    omitted: bool
    truncated: bool


class QueryColumnRead(BaseModel):
    name: str
    type: str


class QueryTableRead(BaseModel):
    name: str
    columns: list[QueryColumnRead]


class QuerySchemaRead(BaseModel):
    tables: list[QueryTableRead]
