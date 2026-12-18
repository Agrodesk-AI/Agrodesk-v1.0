from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.schemas.farmer import _check_lang
from app.schemas.routing import Timeline


class FarmerChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=2000)


class FarmerChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=1000)
    language: str
    history: list[FarmerChatTurn] = Field(default_factory=list, max_length=8)

    _language = field_validator("language")(_check_lang)


class FarmerChatSource(BaseModel):
    title: str
    url: HttpUrl


class FarmerChatInterest(BaseModel):
    id: UUID
    model: str
    timeline: Timeline
    consent_text: str
    consent_version: str
    consent_language: str


class FarmerChatOut(BaseModel):
    reply: str
    sources: list[FarmerChatSource] = Field(default_factory=list)
    audio_url: HttpUrl | None = None
    buying_interest: FarmerChatInterest | None = None
