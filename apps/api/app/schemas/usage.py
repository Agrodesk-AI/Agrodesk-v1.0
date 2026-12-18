from pydantic import BaseModel


class CounterOut(BaseModel):
    """Single usage counter with current/limit/percentage."""

    current: int
    limit: int
    pct: float


class UsageSummaryOut(BaseModel):
    """Full usage dashboard for dealer."""

    period: str
    counters: dict[str, CounterOut]
    features: dict[str, bool]
