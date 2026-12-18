from pydantic import BaseModel


class CounterOut(BaseModel):
    """Single usage counter with current/limit/percentage."""

    current: int
    limit: int
    pct: float


class LedgerMetricOut(BaseModel):
    quantity: int
    limit_soft: int | None
    limit_hard: int | None
    soft_limit_reached: bool
    hard_limit_reached: bool


class UsageSummaryOut(BaseModel):
    """Full usage dashboard for dealer."""

    period: str
    counters: dict[str, CounterOut]
    features: dict[str, bool]
    ledger: dict[str, LedgerMetricOut]
