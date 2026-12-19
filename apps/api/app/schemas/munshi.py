from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MunshiTopic = Literal["overdue", "leads_this_week", "staff_workload", "service_jobs", "dues"]


class MunshiAskIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=600)


class MunshiAnswerOut(BaseModel):
    status: Literal["answered", "unsupported", "disabled", "budget_exceeded"]
    topic: MunshiTopic | None = None
    answer: str
    facts: dict[str, int | str | list[str]] = Field(default_factory=dict)
