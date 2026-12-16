from typing import Literal

from pydantic import BaseModel, Field


class ChatMessageIn(BaseModel):
    agent_type: Literal["riva", "recovery", "service"]
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict] = Field(default_factory=list, max_length=20)


class SourceOut(BaseModel):
    title: str | None
    chunk_id: str


class ChatMessageOut(BaseModel):
    reply: str
    sources: list[SourceOut]
    model: str
