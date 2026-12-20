"""Agent tracing (AGT-07): `Tracer` interface + Langfuse ingestion adapter.

Tracing is configuration-driven: with `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY` and
`LANGFUSE_SECRET_KEY` set (and `TRACING_ENABLED=true`), every Riva run is sent to Langfuse
as a `trace-create` event carrying the prompt version, model, outcome and token/cost
numbers. Without credentials a no-op tracer is used, so local and test runs stay offline.

Privacy: no phone numbers, names, message bodies or replies are sent. The dealer id is
the trace `userId`; the customer id is hashed into a stable pseudonymous `sessionId`.
A tracing failure never fails the agent run.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

import httpx
from app.core.config import settings

log = logging.getLogger("observability.tracer")


def hash_customer(customer_id: str) -> str:
    """Stable pseudonymous id; the raw customer UUID never leaves the API."""
    return "c_" + hashlib.sha256(customer_id.encode("utf-8")).hexdigest()[:16]


@dataclass
class TraceEvent:
    """One completed agent run. Contains no PII."""

    name: str
    dealer_id: str
    customer_id: str | None
    prompt_version: str
    environment: str = ""
    model: str | None = None
    outcome: str = ""
    reason: str | None = None
    intent: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    trace: list[str] = field(default_factory=list)
    trace_id: str | None = None


@runtime_checkable
class Tracer(Protocol):
    name: str

    async def trace_agent_run(self, event: TraceEvent) -> None:
        """Record one agent run. Must never raise into the caller."""
        ...


class NoOpTracer:
    name = "noop"

    async def trace_agent_run(self, event: TraceEvent) -> None:
        return None


class LangfuseTracer:
    """Minimal Langfuse ingestion client (`POST /api/public/ingestion`)."""

    name = "langfuse"

    def __init__(
        self,
        *,
        host: str,
        public_key: str,
        secret_key: str,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = f"{host.rstrip('/')}/api/public/ingestion"
        token = base64.b64encode(f"{public_key}:{secret_key}".encode()).decode()
        self._auth = f"Basic {token}"
        self._timeout = timeout
        self._transport = transport

    def build_batch(self, event: TraceEvent) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        trace_id = event.trace_id or str(uuid.uuid4())
        metadata: dict[str, Any] = {
            "prompt_version": event.prompt_version,
            "model": event.model,
            "outcome": event.outcome,
            "reason": event.reason,
            "intent": event.intent,
            "tokens_in": event.tokens_in,
            "tokens_out": event.tokens_out,
            "cost_usd": round(event.cost_usd, 8),
            "latency_ms": event.latency_ms,
            "steps": list(event.trace),
        }
        tags = ["agent:riva", f"prompt:{event.prompt_version}"]
        if event.outcome:
            tags.append(f"outcome:{event.outcome}")
        body: dict[str, Any] = {
            "id": trace_id,
            "timestamp": now,
            "name": event.name,
            "userId": f"dealer:{event.dealer_id}",
            "metadata": metadata,
            "tags": tags,
        }
        if event.customer_id:
            body["sessionId"] = hash_customer(event.customer_id)
        if event.environment:
            body["environment"] = event.environment
        return {
            "batch": [
                {
                    "id": str(uuid.uuid4()),
                    "type": "trace-create",
                    "timestamp": now,
                    "body": body,
                }
            ]
        }

    async def trace_agent_run(self, event: TraceEvent) -> None:
        payload = self.build_batch(event)
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=self._timeout
            ) as client:
                res = await client.post(
                    self._url,
                    json=payload,
                    headers={"Authorization": self._auth, "Content-Type": "application/json"},
                )
            if res.status_code >= 400:
                log.warning("langfuse ingestion failed: http:%s", res.status_code)
        except Exception as exc:  # noqa: BLE001 - tracing must never break the agent run
            log.warning("langfuse ingestion failed: %s", type(exc).__name__)


_tracer: Tracer | None = None


def _configured() -> bool:
    return bool(
        settings.tracing_enabled
        and (settings.langfuse_host or "").strip()
        and (settings.langfuse_public_key or "").strip()
        and (settings.langfuse_secret_key or "").strip()
    )


def get_tracer() -> Tracer:
    """Return the configured tracer singleton (no-op when Langfuse is not configured)."""
    global _tracer
    if _tracer is None:
        if _configured():
            _tracer = LangfuseTracer(
                host=settings.langfuse_host,
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
            )
        else:
            _tracer = NoOpTracer()
    return _tracer


def reset_tracer() -> None:
    global _tracer
    _tracer = None
