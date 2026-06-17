"""Chat orchestration: bridge the DB/persistence world and the agent runner.

This is where the database lives (the agent package stays DB-free). It loads the
datasets, builds the agent + conversation history, streams the run, and persists
the assistant message together with its artifacts (figures/tables on S3, a
CsvFile row for each generated table).
"""

from __future__ import annotations

import io
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pandas as pd
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.conversation import Conversation
from app.models.csv_file import CsvFile
from app.models.message import Message
from app.models.message_artifact import MessageArtifact
from app.services import storage
from app.services.agent import AgentContext, create_agent
from app.services.agent import events as agent_events
from app.services.agent.datasets import describe, load_datasets
from app.services.agent.events import Event
from app.services.agent.runner import stream_run
from app.services.agent.title import generate_title

settings = get_settings()


def serialize_artifact(artifact: MessageArtifact) -> dict:
    """Build the API representation of an artifact, inlining figure JSON.

    Figures are small enough to embed (so a conversation loads in one request);
    their Plotly JSON is fetched from S3 here. Tables are left for on-demand
    download via the artifact content endpoint.
    """
    figure_json = None
    if artifact.kind == "figure" and artifact.s3_key:
        try:
            figure_json = storage.download_object(artifact.s3_key).decode()
        except Exception as exc:  # noqa: BLE001 - a missing figure shouldn't 500
            print(f"[chat] could not load figure {artifact.id}: {exc}")
    return {
        "id": artifact.id,
        "kind": artifact.kind,
        "position": artifact.position,
        "content": artifact.content,
        "figure_json": figure_json,
        "csv_file_id": artifact.csv_file_id,
        "meta": artifact.meta,
    }


def serialize_message(message: Message) -> dict:
    """Build the API representation of a message including its artifacts."""
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at,
        "artifacts": [serialize_artifact(a) for a in message.artifacts],
    }


async def _load_dataset_context() -> AgentContext:
    """Fetch every uploaded CSV from the DB + S3 and build the agent context."""
    # A fresh short-lived session: dataset loading is read-only and independent
    # of the request/stream session lifecycle.
    from app.db.session import new_session

    async with new_session() as session:
        rows = (
            await session.execute(select(CsvFile.filename, CsvFile.s3_key))
        ).all()
    refs = [(filename, s3_key) for filename, s3_key in rows]
    datasets = load_datasets(refs)
    info = describe(datasets)
    return AgentContext(datasets=datasets, dataset_info=info)


def _build_history(messages: list[Message]) -> list[ModelMessage]:
    """Turn stored messages (oldest→newest) into pydantic-ai message history."""
    history: list[ModelMessage] = []
    for msg in messages:
        if msg.role == "user":
            history.append(ModelRequest(parts=[UserPromptPart(content=msg.content)]))
        else:
            history.append(ModelResponse(parts=[TextPart(content=msg.content)]))
    return history


async def _recent_messages(session: AsyncSession, conversation_id: UUID) -> list[Message]:
    """The most recent N messages of a conversation, returned oldest→newest."""
    from app.models.message import conversation_messages

    window = settings.chat_history_window
    result = await session.execute(
        select(Message)
        .join(conversation_messages, conversation_messages.c.message_id == Message.id)
        .where(conversation_messages.c.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(window)
    )
    return list(reversed(result.scalars().all()))


@dataclass
class _ArtifactSpec:
    """An artifact to persist, collected from the event stream in order.

    `payload` holds heavy content (figure JSON / generated CSV) for figure/table
    kinds; `content` holds light inline text (sql / thinking / query_result).
    """

    kind: str
    title: str = ""
    content: str | None = None
    payload: str | None = None


async def _persist_assistant(
    session: AsyncSession,
    conversation: Conversation,
    text: str,
    specs: list[_ArtifactSpec],
) -> Message:
    """Persist the assistant message + its artifacts (S3 + CsvFile as needed)."""
    assistant = Message(role="assistant", content=text)
    conversation.messages.append(assistant)
    await session.flush()  # assign assistant.id

    for position, spec in enumerate(specs):
        ma = MessageArtifact(
            message_id=assistant.id,
            kind=spec.kind,
            position=position,
            content=spec.content,
            meta={"title": spec.title} if spec.title else None,
        )
        if spec.kind == "figure" and spec.payload is not None:
            # Heavy payload (Plotly JSON) → S3.
            key = f"artifacts/{assistant.id}/{uuid4()}.json"
            storage.upload_object(key, spec.payload.encode(), "application/json")
            ma.s3_key = key
        elif spec.kind == "table" and spec.payload is not None:
            # Generated CSV → S3 + a CsvFile row (source=generated), reusable.
            body = spec.payload.encode()
            filename = f"{spec.title or 'table'}.csv"
            key = f"artifacts/{assistant.id}/{uuid4()}.csv"
            storage.upload_object(key, body, "text/csv")
            ma.s3_key = key
            try:
                df = pd.read_csv(io.BytesIO(body))
                rows, cols = int(df.shape[0]), int(df.shape[1])
            except Exception:
                rows = cols = None
            ma.meta = {"title": spec.title, "shape": f"{rows}×{cols}" if rows is not None else None}
            csv_file = CsvFile(
                filename=filename,
                source="generated",
                s3_key=key,
                size_bytes=len(body),
                row_count=rows,
                column_count=cols,
            )
            session.add(csv_file)
            await session.flush()
            ma.csv_file_id = csv_file.id
        session.add(ma)

    await session.commit()
    return assistant


async def run_chat(
    session: AsyncSession,
    conversation: Conversation,
    user_message: str,
) -> AsyncIterator[Event]:
    """Persist the user message, stream the agent run, persist the assistant reply.

    Yields structured events for SSE; the caller serializes them. The user
    message is persisted before streaming so a dropped connection still records
    the question.
    """
    # A brand-new conversation (no prior messages) gets an auto-generated title.
    is_new = len(conversation.messages) == 0

    # 1. Persist the user message.
    user_msg = Message(role="user", content=user_message)
    conversation.messages.append(user_msg)
    await session.commit()

    # 1b. For a new conversation, generate + persist a title and announce it.
    if is_new:
        new_title = await generate_title(user_message)
        conversation.title = new_title
        await session.commit()
        yield agent_events.title(new_title)

    # 2. Build context: datasets + recent history (excludes the message we just
    #    added — it becomes the prompt).
    ctx = await _load_dataset_context()
    recent = await _recent_messages(session, conversation.id)
    history = _build_history([m for m in recent if m.id != user_msg.id])
    agent = create_agent(ctx.dataset_info)

    # 3. Stream the run, accumulating the final answer text AND the ordered
    #    timeline of artifacts to persist (reasoning, SQL, query results,
    #    figures, tables) so a reloaded conversation shows the same steps.
    final_text_parts: list[str] = []
    specs: list[_ArtifactSpec] = []
    artifact_cursor = 0  # next unconsumed entry in ctx.artifacts (figures/tables)

    async for event in stream_run(agent, user_message, ctx, message_history=history or None):
        etype = event["type"]
        if etype == "reasoning":
            # Coalesce consecutive reasoning deltas into one thinking artifact.
            if specs and specs[-1].kind == "thinking":
                specs[-1].content = (specs[-1].content or "") + event.get("delta", "")
            else:
                specs.append(_ArtifactSpec(kind="thinking", content=event.get("delta", "")))
        elif etype == "tool_call":
            if event.get("tool") == "query_data":
                specs.append(_ArtifactSpec(kind="sql", content=str(event["args"].get("sql", ""))))
        elif etype == "tool_result":
            if event.get("tool") == "query_data" and event.get("summary"):
                specs.append(_ArtifactSpec(kind="query_result", content=event["summary"]))
        elif etype == "artifact":
            # Pull the real payload from ctx.artifacts (events omit CSV bytes).
            if artifact_cursor < len(ctx.artifacts):
                art = ctx.artifacts[artifact_cursor]
                artifact_cursor += 1
                specs.append(
                    _ArtifactSpec(kind=art.kind, title=art.title, payload=art.payload)
                )
        elif etype == "text":
            final_text_parts.append(event.get("delta", ""))
        yield event

    # 4. Persist the assistant message + its full artifact timeline.
    await _persist_assistant(session, conversation, "".join(final_text_parts), specs)
