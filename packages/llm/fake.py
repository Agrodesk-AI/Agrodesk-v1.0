"""Deterministic, scriptable LLM for dev and tests.

Push canned responses with `script(...)`; each call pops one (a dict is returned as the
result, an Exception is raised). With an empty script it falls back to a keyword heuristic
so the whole pipeline works end-to-end without an API key.
"""

from __future__ import annotations

from packages.llm.base import LLMError, LLMResult


class FakeLLMProvider:
    name = "fake"

    def __init__(self) -> None:
        self._script: list[dict | Exception] = []
        self.calls: list[dict] = []

    def script(self, *responses: dict | Exception) -> None:
        self._script.extend(responses)

    async def complete_json(
        self, *, model: str, system: str, messages: list[dict], schema: dict
    ) -> LLMResult:
        self.calls.append({"model": model, "system": system, "messages": messages})
        if self._script:
            item = self._script.pop(0)
            if isinstance(item, Exception):
                raise item
            return LLMResult(data=item, model=model, tokens_in=100, tokens_out=40)
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
        )
        if "summary" in schema.get("properties", {}):
            # Rolling-summary call: deterministic, no draft fields.
            return LLMResult(
                data={
                    "summary": "Earlier messages: the customer asked about tractor models."
                },
                model=model,
                tokens_in=100,
                tokens_out=40,
            )
        return LLMResult(
            data=self._heuristic(last_user), model=model, tokens_in=100, tokens_out=40
        )

    @staticmethod
    def _heuristic(text: str) -> dict:
        t = text.lower()
        if not t.strip():
            raise LLMError("empty_input")
        wants_visit = any(w in t for w in ("visit", "show room", "showroom", "भेट"))
        now = any(w in t for w in ("buy now", "this week", "immediately", "आत्ताच"))
        return {
            "intent": "visit_request" if wants_visit else "product_question",
            "reply": "Namaste! Thanks for reaching out. Which tractor model are you looking at?",
            "confidence": 0.9,
            "model_interest": None,
            "buying_timeline": "now" if now else "unknown",
            "wants_visit": wants_visit,
        }
