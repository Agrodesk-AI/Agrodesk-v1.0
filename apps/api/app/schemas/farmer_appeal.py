from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints


class AppealIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]


class AppealDecisionIn(BaseModel):
    decision: Literal["reinstate", "uphold"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class AppealOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reason: str
    farmer_status: str
    decision: Literal["reinstate", "uphold"] | None
    review_note: str | None
    reviewed_at: datetime | None
    created_at: datetime


class AdminAppealOut(AppealOut):
    farmer_name: str


class AppealReceipt(BaseModel):
    status: str
    appeal_received: Literal[True] = True
