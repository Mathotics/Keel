from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1)


class QueryRead(BaseModel):
    columns: list[str]
    rows: list[list[object]]
    omitted: bool
    truncated: bool
