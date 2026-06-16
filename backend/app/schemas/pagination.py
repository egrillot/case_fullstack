"""Generic pagination envelope shared by list endpoints."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """A page of results plus the metadata a client needs to load more."""

    items: list[T]
    total: int
    limit: int
    offset: int
