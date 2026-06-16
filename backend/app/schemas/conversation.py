"""API schemas for conversations and messages."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArtifactRead(BaseModel):
    """An item an agent run produced, attached to an assistant message.

    `content` is present for light kinds (sql, thinking, query_result); for
    heavy kinds (figure, table) the payload lives on S3 and is fetched via the
    artifact content endpoint using `id`.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str  # thinking | sql | query_result | figure | table
    position: int
    content: str | None = None
    csv_file_id: UUID | None = None
    meta: dict | None = None


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    created_at: datetime
    artifacts: list[ArtifactRead] = []


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationRead):
    messages: list[MessageRead] = []
