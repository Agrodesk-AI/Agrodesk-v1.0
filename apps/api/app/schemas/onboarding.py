from datetime import time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# --- Step 2a: Business Details ---
class OnboardingStartIn(BaseModel):
    """First wizard step: creates dealer + owner user."""

    name: str = Field(min_length=1, max_length=200)
    brands: list[str] = Field(min_length=1, max_length=100)
    city: str | None = None
    district: str | None = None
    state: str | None = None
    business_type: str = "authorized"
    gst_number: str | None = None
    default_language: str = "mr"
    owner_name: str = Field(min_length=1, max_length=200)
    owner_phone: str | None = None  # Legacy input. Identity comes from the verified account.


# --- Step 2b: Contact & Hours ---
class ContactHoursIn(BaseModel):
    whatsapp_number: str | None = None
    address: str | None = None
    business_hours: dict | None = None
    brief_time: time = time(8, 30)

    @field_validator("business_hours")
    @classmethod
    def valid_hours(cls, hours: dict | None) -> dict | None:
        from app.core.business_hours import DAYS

        if hours is None:
            return None
        if not any(hours.values()) or set(hours).difference(DAYS):
            raise ValueError("invalid_hours")
        for interval in hours.values():
            if interval is None:
                continue
            if (
                not isinstance(interval, list)
                or len(interval) != 2
                or not all(isinstance(x, str) and len(x) == 5 and x[2] == ":" for x in interval)
            ):
                raise ValueError("invalid_hours")
            if time.fromisoformat(interval[0]) >= time.fromisoformat(interval[1]):
                raise ValueError("invalid_hours")
        return hours


# --- Step 2c: Team invite ---
class StaffInviteIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str
    role: Literal["sales", "recovery", "service"] = "sales"


# --- Step 2d: Service areas ---
class ServiceAreasIn(BaseModel):
    tehsil_codes: list[int] = Field(min_length=1)


# --- Submission ---
class OnboardingSubmitOut(BaseModel):
    status: str
    message: str


# --- Onboarding status response ---
class OnboardingStatusOut(BaseModel):
    id: UUID
    name: str
    onboarding_status: str
    setup_checklist: dict


# --- Admin review ---
class AdminRejectIn(BaseModel):
    reason: str


class OnboardingListOut(BaseModel):
    id: UUID
    name: str
    brands: list[str]
    city: str | None
    state: str | None
    onboarding_status: str
    created_at: str
