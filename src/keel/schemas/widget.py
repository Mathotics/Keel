from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WidgetLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=1, ge=1, le=2)
    height: int = Field(default=1, ge=1, le=2)


class WidgetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    widget_type: str = "sql_table"
    title: str = Field(min_length=1, max_length=200)
    sql: str = Field(min_length=1)
    row_limit: int | None = Field(default=None, ge=1, le=500)
    refresh_seconds: int = Field(default=0, ge=0, le=3600)
    layout: WidgetLayout | None = None


class WidgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    sql: str | None = Field(default=None, min_length=1)
    row_limit: int | None = Field(default=None, ge=1, le=500)
    refresh_seconds: int | None = Field(default=None, ge=0, le=3600)
    layout: WidgetLayout | None = None
    position: int | None = Field(default=None, ge=0)


class WidgetOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int]


class WidgetRead(BaseModel):
    id: int
    widget_type: str
    title: str
    sql: str
    row_limit: int | None
    refresh_seconds: int
    position: int
    layout: dict[str, Any]
    created_at: datetime
    updated_at: datetime
