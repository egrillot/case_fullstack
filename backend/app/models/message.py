"""Message model + the association table linking it to conversations (M2M)."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Association table for the Conversation <-> Message many-to-many relation.
conversation_messages = Table(
    "conversation_messages",
    Base.metadata,
    Column(
        "conversation_id",
        ForeignKey("conversation.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "message_id",
        ForeignKey("message.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Message(Base):
    __tablename__ = "message"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # "user" | "assistant"
    role: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    conversations: Mapped[list["Conversation"]] = relationship(  # noqa: F821
        secondary=conversation_messages,
        back_populates="messages",
    )

    # Things an agent run produced for this (assistant) message, in order.
    artifacts: Mapped[list["MessageArtifact"]] = relationship(  # noqa: F821
        back_populates="message",
        cascade="all, delete-orphan",
        order_by="MessageArtifact.position",
    )
