from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class UserOut(BaseModel):
    id: UUID
    dealer_id: UUID | None
    name: str
    phone: str
    role: str
    active: bool


class UserInviteIn(BaseModel):
    name: str
    phone: str
    role: str  # sales | recovery | service | owner


StaffRole = Literal["owner", "sales", "recovery", "service"]


class StaffOut(UserOut):
    open_leads: int
    pending_tasks: int
    open_dues: int
    active_jobs: int


class UserUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    role: StaffRole | None = None
    active: bool | None = None
    # Where this person's open leads / tasks / dues / jobs go when deactivated.
    # Defaults to the owner making the change.
    reassign_to: UUID | None = None
