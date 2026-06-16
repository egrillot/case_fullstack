"""API schemas for CSV files."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CsvFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    source: str  # "upload" | "generated"
    size_bytes: int
    row_count: int | None
    column_count: int | None
    uploaded_at: datetime
