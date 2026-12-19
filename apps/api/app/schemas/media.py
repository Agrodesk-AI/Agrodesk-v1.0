from pydantic import BaseModel, ConfigDict, Field


class MediaUploadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    size: int = Field(gt=0)


class MediaUploadOut(BaseModel):
    ticket: str
    url: str
    headers: dict[str, str]
