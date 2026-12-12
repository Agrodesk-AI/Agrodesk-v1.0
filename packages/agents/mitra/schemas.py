"""Structured outputs Mitra asks Claude for. Field descriptions are part of the
JSON schema the model sees, so they double as instructions."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal[
    "greeting",
    "product_question",  # specs, features, models, availability, comparison
    "price",  # on-road / ex-showroom price, rate, quotation, EMI amount
    "discount",  # discount, offer, scheme, negotiation
    "delivery",  # delivery date, stock arrival, when can I get it
    "finance_question",  # loan process, documents, down payment (not amounts)
    "complaint",  # unhappy, problem with dealer / product / service
    "service",  # repair or service of a tractor they own
    "visit_request",  # wants to visit, demo, test drive, call back
    "qualification_info",  # answering our question (village, timeline, ...)
    "other",
]
Timeline = Literal["now", "within_1_month", "1_3_months", "later", "unknown"]


class Facts(BaseModel):
    """Facts the customer has stated. Null when not stated; never guess."""

    customer_name: str | None = Field(None, description="Name the customer gave, if any")
    model_interest: str | None = Field(
        None, description="Tractor / implement brand or model they are interested in"
    )
    village: str | None = Field(None, description="Village or town they mentioned")
    purchase_timeline: Timeline | None = Field(
        None, description="When they plan to buy, only if they said so"
    )
    finance_needed: bool | None = Field(None, description="True if they want a loan / finance")
    trade_in: bool | None = Field(None, description="True if they want to exchange an old tractor")
    land_acres: float | None = Field(None, description="Land size in acres, if stated")


class Understanding(BaseModel):
    intent: Intent
    secondary_intents: list[Intent] = Field(
        default_factory=list, description="Other intents in the same messages"
    )
    language: Literal["en", "mr", "hi", "other"] = Field(
        description="Language of the customer's latest messages (Hinglish counts as hi)"
    )
    confidence: float = Field(ge=0, le=1, description="How sure you are about the intent")
    wants_human: bool = Field(
        description="True if the customer asks for a person, a call, or seems upset"
    )
    search_query: str = Field(
        description="Short English query to search the dealer's product documents"
    )
    facts: Facts


class Draft(BaseModel):
    reply: str = Field(description="The WhatsApp reply to send, plain text, no markdown")
    confidence: float = Field(ge=0, le=1, description="How well the documents support this reply")
    used_document_ids: list[str] = Field(
        default_factory=list, description="IDs of the documents the reply relies on"
    )
    asked_field: str | None = Field(
        None, description="Which missing fact the reply asks about, if any"
    )
