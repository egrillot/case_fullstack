"""MessageArtifact model — a single thing an agent run produced.

An assistant Message carries 0..N artifacts (reasoning, SQL, query result,
figure, table) in order. Light payloads (sql, thinking) are stored inline in
`content`; heavy payloads (figure JSON, generated CSV) live on S3 and are
referenced by `s3_key`. A generated table also links to the CsvFile created
for it via `csv_file_id`.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Allowed artifact kinds (kept as a plain tuple — validated at the API layer).
ARTIFACT_KINDS = ("thinking", "sql", "query_result", "figure", "table")


class MessageArtifact(Base):
    __tablename__ = "message_artifact"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("message.id", ondelete="CASCADE"), index=True
    )
    # One of ARTIFACT_KINDS.
    kind: Mapped[str] = mapped_column(String(32))
    # Order of this artifact within its message.
    position: Mapped[int] = mapped_column(Integer, default=0)

    # Light payloads stored inline (SQL text, thinking text, result preview).
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Heavy payloads on S3 (figure JSON, generated CSV).
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # For a generated `table`, the CsvFile row created for it.
    csv_file_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("csv_file.id", ondelete="SET NULL"), nullable=True
    )
    # Free-form metadata: title, description, shape, etc.
    meta: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    message: Mapped["Message"] = relationship(back_populates="artifacts")  # noqa: F821
    # The CsvFile created for a generated `table` artifact (if any).
    csv_file: Mapped["CsvFile | None"] = relationship()  # noqa: F821
