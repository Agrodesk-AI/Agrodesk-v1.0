"""Dealer-to-agent chatbox: KB retrieve + LLM, no guards or side effects."""

from packages.llm import get_llm_provider
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.chat_prompts import CHAT_SCHEMA, AgentType, chat_system_prompt
from app.agent.graph import choose_model
from app.models.dealer import Dealer
from app.services import kb_service


async def answer(
    session: AsyncSession,
    *,
    dealer: Dealer,
    agent_type: AgentType,
    message: str,
    history: list[dict],
) -> dict:
    hits = await kb_service.search(session, query=message, k=4)
    kb_snippets = [h["text"] for h in hits]

    system = chat_system_prompt(
        agent_type=agent_type,
        dealer_name=dealer.name,
        language=dealer.default_language or "English",
        kb_snippets=kb_snippets,
    )

    top = max((h["score"] for h in hits), default=0.0)
    model = choose_model(top)

    llm = get_llm_provider()
    res = await llm.complete_json(
        model=model,
        system=system,
        messages=history + [{"role": "user", "content": message}],
        schema=CHAT_SCHEMA,
    )

    return {
        "reply": res.data["reply"],
        "sources": [
            {"title": h["title"], "chunk_id": h["chunk_id"]} for h in hits[:3]
        ],
        "model": model,
    }
