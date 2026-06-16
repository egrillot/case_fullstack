"""API schemas for conversations and messages."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArtifactRead(BaseModel):
    """An item an agent run produced, attached to an assistant message.

    Payload delivery by kind:
    - sql / thinking / query_result: inline in `content`.
    - figure: the Plotly JSON is inlined in `figure_json` (loading a
      conversation needs no per-figure request).
    - table: NOT inlined (can be large); the frontend previews from `meta` and
      downloads via `GET /artifacts/{id}/content`.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str  # thinking | sql | query_result | figure | table
    position: int
    content: str | None = None
    figure_json: str | None = None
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
