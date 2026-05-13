from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.models import Conversation, ConversationMessage, User
from app.api.routes.auth import get_current_user
from app.providers.base import ChatMessage
from app.providers.factory import get_llm_provider
from app.rag.search import keyword_search
from app.security.rbac import require_permissions


router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    top_k: int = 6
    conversation_id: int | None = None


class ConversationCreateResponse(BaseModel):
    conversation_id: int


def _cutoff_180_days() -> datetime:
    return datetime.utcnow() - timedelta(days=180)


async def _purge_old_conversations(db: AsyncSession, user_id: int) -> None:
    cutoff = _cutoff_180_days()
    rows = (await db.execute(select(Conversation).where(Conversation.user_id == user_id, Conversation.created_at < cutoff))).scalars().all()
    for r in rows:
        await db.delete(r)
    if rows:
        await db.commit()


@router.post("/conversations/new", response_model=ConversationCreateResponse)
async def create_conversation(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _purge_old_conversations(db, current_user.id)
    c = Conversation(user_id=current_user.id, title="新对话")
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return ConversationCreateResponse(conversation_id=c.id)


@router.get("/conversations")
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _purge_old_conversations(db, current_user.id)
    rows = (
        await db.execute(
            select(Conversation)
            .where(Conversation.user_id == current_user.id, Conversation.created_at >= _cutoff_180_days())
            .order_by(Conversation.updated_at.desc())
            .limit(200)
        )
    ).scalars().all()
    return [
        {"id": r.id, "title": r.title or "新对话", "created_at": r.created_at, "updated_at": r.updated_at}
        for r in rows
    ]


@router.get("/conversations/{conversation_id}/messages")
async def conversation_messages(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c = (
        await db.execute(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == current_user.id))
    ).scalar_one_or_none()
    if not c:
        return []
    msgs = (
        await db.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.created_at.asc())
            .limit(500)
        )
    ).scalars().all()
    return [{"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at} for m in msgs]


@router.post("", dependencies=[Depends(require_permissions("chat_doc"))])
async def chat(
    req: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # fallback to latest or auto-create
    conversation_id = req.conversation_id
    if conversation_id is None:
        latest = (
            await db.execute(
                select(Conversation)
                .where(Conversation.user_id == current_user.id, Conversation.created_at >= _cutoff_180_days())
                .order_by(Conversation.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest:
            conversation_id = latest.id
        else:
            c = Conversation(user_id=current_user.id, title="新对话")
            db.add(c)
            await db.commit()
            await db.refresh(c)
            conversation_id = c.id

    conv = (
        await db.execute(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == current_user.id))
    ).scalar_one_or_none()
    if not conv:
        return {"error": "conversation not found"}

    contexts = await keyword_search(db, req.question, limit=req.top_k)
    context_text = "\n\n".join(
        [f"[{c['document_id']}:{c['chunk_id']}] {c.get('section_path') or ''}\n{c['content']}" for c in contexts]
    ).strip()

    messages = [
        ChatMessage(role="system", content="你是钢铁行业知识库助手。回答时尽量引用给定上下文，无法确定就说明不确定。"),
        ChatMessage(role="system", content=f"可用上下文：\n{context_text}" if context_text else "可用上下文：<empty>"),
        ChatMessage(role="user", content=req.question),
    ]
    llm = get_llm_provider()
    answer = await llm.chat(messages)
    db.add(ConversationMessage(conversation_id=conversation_id, role="user", content=req.question))
    db.add(ConversationMessage(conversation_id=conversation_id, role="assistant", content=answer))
    conv.updated_at = datetime.utcnow()
    if (conv.title or "新对话") == "新对话":
        conv.title = req.question[:30]
    await db.commit()
    return {"question": req.question, "answer": answer, "contexts": contexts, "conversation_id": conversation_id}
