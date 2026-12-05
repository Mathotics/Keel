"""Limit and offset for JSON collections.

The body stays a JSON array so existing callers keep parsing it. The page
is described in headers. A caller that omits ``limit`` still receives at
most ``DEFAULT_LIMIT`` rows.
"""

from typing import Annotated

from fastapi import Depends, Query, Response
from pydantic import BaseModel, Field

DEFAULT_LIMIT = 100
MAX_LIMIT = 200


class Page(BaseModel):
    limit: int = Field(ge=1, le=MAX_LIMIT)
    offset: int = Field(ge=0)


def page_params(
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page:
    return Page(limit=limit, offset=offset)


PageDep = Annotated[Page, Depends(page_params)]


def set_page_headers(response: Response, *, total: int, page: Page) -> None:
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Limit"] = str(page.limit)
    response.headers["X-Offset"] = str(page.offset)
