"""Routes for conversations and their messages (sidebar history)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.conversation import Conversation
from app.models.message import Message, conversation_messages
from app.schemas.conversation import ConversationDetail, ConversationRead, MessageRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/conversations", tags=["conversations"])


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
    return conversation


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
        items=list(result.scalars().all()),
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: UUID, db: AsyncSession = Depends(get_db)):
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    await db.delete(conversation)
    await db.commit()
