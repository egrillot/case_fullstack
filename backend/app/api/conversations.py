"""Routes for conversations and their messages (sidebar history)."""

from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import session as db_session
from app.db.session import get_db
from app.models.conversation import Conversation
from app.models.message import Message, conversation_messages
from app.schemas.conversation import ConversationDetail, ConversationRead, MessageRead
from app.schemas.pagination import Page
from app.services import chat
from app.services.agent import events as agent_events

router = APIRouter(prefix="/conversations", tags=["conversations"])


class SendMessageBody(BaseModel):
    message: str


@router.get("", response_model=Page[ConversationRead])
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    total = await db.scalar(select(func.count()).select_from(Conversation))
    result = await db.execute(
        select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit).offset(offset)
    )
    return Page(
        items=list(result.scalars().all()),
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=ConversationRead, status_code=201)
async def create_conversation(db: AsyncSession = Depends(get_db)):
    conversation = Conversation()
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.artifacts))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [chat.serialize_message(m) for m in conversation.messages],
    }


@router.get("/{conversation_id}/messages", response_model=Page[MessageRead])
async def list_messages(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    if await db.get(Conversation, conversation_id) is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    where_conv = conversation_messages.c.conversation_id == conversation_id
    total = await db.scalar(
        select(func.count())
        .select_from(conversation_messages)
        .where(where_conv)
    )
    result = await db.execute(
        select(Message)
        .join(conversation_messages, conversation_messages.c.message_id == Message.id)
        .where(where_conv)
        .options(selectinload(Message.artifacts))
        .order_by(Message.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return Page(
        items=[chat.serialize_message(m) for m in result.scalars().all()],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.post("/{conversation_id}/messages")
async def send_message(conversation_id: UUID, body: SendMessageBody):
    """Send a user message and stream the agent's reply as Server-Sent Events.

    The conversation existence is checked up front (so a missing id fails with a
    clean 404), then the run streams. Persistence (user message, assistant
    message + artifacts) happens inside the stream via the chat service.
    """
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="Message must not be empty.")

    # Verify the conversation exists before committing to a streaming response,
    # using a short-lived session (the stream owns its own session below).
    async with db_session.new_session() as session:
        if await session.get(Conversation, conversation_id) is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

    async def event_stream() -> AsyncIterator[str]:
        # A dedicated session for the whole stream: the request-scoped session
        # from Depends() is already closed by the time this body runs.
        async with db_session.new_session() as session:
            conversation = await session.get(
                Conversation,
                conversation_id,
                options=[selectinload(Conversation.messages)],
            )
            if conversation is None:  # deleted between the check and now
                yield agent_events.to_sse(agent_events.error("Conversation not found."))
                yield agent_events.to_sse(agent_events.done())
                return
            try:
                async for event in chat.run_chat(session, conversation, body.message):
                    yield agent_events.to_sse(event)
                yield agent_events.to_sse(agent_events.done())
            except Exception as exc:  # surface failures to the client, then end
                yield agent_events.to_sse(agent_events.error(str(exc)))
                yield agent_events.to_sse(agent_events.done())

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: UUID, db: AsyncSession = Depends(get_db)):
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    await db.delete(conversation)
    await db.commit()
