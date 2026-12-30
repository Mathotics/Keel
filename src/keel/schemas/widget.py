from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from keel.domain.widget import WIDGET_SQL_TABLE, is_inbox_widget


class WidgetLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=1, ge=1, le=2)
    height: int = Field(default=1, ge=1, le=2)


class WidgetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    widget_type: str = "sql_table"
    title: str = Field(default="", max_length=200)
    sql: str = ""
    row_limit: int | None = Field(default=None, ge=1, le=500)
    refresh_seconds: int = Field(default=0, ge=0, le=3600)
    layout: WidgetLayout | None = None

    @model_validator(mode="after")
    def _sql_table_needs_command(self) -> WidgetCreate:
        if self.widget_type == WIDGET_SQL_TABLE:
            if not self.title.strip():
                raise ValueError("Give the widget a title of at most 200 characters.")
            if not self.sql.strip():
                raise ValueError("Enter one SQL command for this widget.")
        elif not is_inbox_widget(self.widget_type):
            raise ValueError("Choose a supported widget type.")
        return self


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
