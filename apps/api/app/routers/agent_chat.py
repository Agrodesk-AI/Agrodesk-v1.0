"""Dealer-to-agent chatbox endpoint. RAG-powered, no side effects."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.db import get_session_tenant
from app.schemas.agent_chat import ChatMessageIn, ChatMessageOut
from app.services import chat_service

router = APIRouter(prefix="/v1/agent-chat", tags=["agent-chat"])


@router.post("", response_model=ChatMessageOut)
async def agent_chat(
    body: ChatMessageIn,
    user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    result = await chat_service.answer(
        session,
        dealer=user.dealer,
        agent_type=body.agent_type,
        message=body.message,
        history=body.history,
    )
    return result
