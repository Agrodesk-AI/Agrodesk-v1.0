from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.schemas.farmer import _check_lang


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


class FarmerChatOut(BaseModel):
    reply: str
    sources: list[FarmerChatSource] = Field(default_factory=list)
    audio_url: HttpUrl | None = None
