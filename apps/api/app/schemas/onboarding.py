from datetime import time
from uuid import UUID

from pydantic import BaseModel


# --- Step 2a: Business Details ---
class OnboardingStartIn(BaseModel):
    """First wizard step: creates dealer + owner user."""

    name: str
    brands: list[str] = []
    city: str | None = None
    district: str | None = None
    state: str | None = None
    business_type: str = "authorized"
    gst_number: str | None = None
    default_language: str = "mr"
    owner_name: str
    owner_phone: str


# --- Step 2b: Contact & Hours ---
class ContactHoursIn(BaseModel):
    whatsapp_number: str | None = None
    address: str | None = None
    business_hours: dict | None = None
    brief_time: time = time(8, 30)


# --- Step 2c: Team invite ---
class StaffInviteIn(BaseModel):
    name: str
    phone: str
    role: str = "sales"


# --- Step 2d: Service areas ---
class ServiceAreasIn(BaseModel):
    tehsil_codes: list[int]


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
