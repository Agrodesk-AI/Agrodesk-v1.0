"""USD per 1M tokens, Anthropic first-party rates (checked 2026-12-10).
Update when prices change; unknown models cost 0 and are logged by the caller."""

from __future__ import annotations

from decimal import Decimal

from packages.channels.llm.base import LLMUsage

# model id -> (input, output) per 1M tokens
PRICES: dict[str, tuple[Decimal, Decimal]] = {
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
    # possible server-side fallback targets
    "claude-opus-5": (Decimal("5"), Decimal("25")),
    "claude-opus-4-8": (Decimal("5"), Decimal("25")),
    "claude-sonnet-5": (Decimal("2"), Decimal("10")),
}
CACHE_READ_FACTOR = Decimal("0.1")
CACHE_WRITE_FACTOR = Decimal("1.25")
MILLION = Decimal(1_000_000)


def known(model: str) -> bool:
    return model in PRICES


def cost_usd(model: str, usage: LLMUsage) -> Decimal:
    if model not in PRICES:
        return Decimal("0")
    inp, out = PRICES[model]
    total = (
        Decimal(usage.input_tokens) * inp
        + Decimal(usage.cache_read_tokens) * inp * CACHE_READ_FACTOR
        + Decimal(usage.cache_write_tokens) * inp * CACHE_WRITE_FACTOR
        + Decimal(usage.output_tokens) * out
    ) / MILLION
    return total.quantize(Decimal("0.000001"))
