"""The draft prompt and DRAFT_SCHEMA must not drift: a real LLM only returns the keys
we name in the prompt, and the agent rejects anything that fails DraftOut validation."""

from app.agent.prompts import DRAFT_SCHEMA, PROMPT_VERSION, system_prompt


def _prompt() -> str:
    return system_prompt(dealer_name="Niphad Tractors", language="mr", kb_snippets=["KB line"])


def test_prompt_names_every_schema_field():
    prompt = _prompt()
    for field in DRAFT_SCHEMA["properties"]:
        assert f"{field}:" in prompt, f"prompt never mentions {field}"


def test_prompt_names_every_intent():
    prompt = _prompt()
    for intent in DRAFT_SCHEMA["properties"]["intent"]["enum"]:
        assert intent in prompt


def test_prompt_asks_for_json_only_and_carries_knowledge():
    prompt = _prompt()
    assert "JSON" in prompt
    assert "KB line" in prompt
    assert PROMPT_VERSION.startswith("mitra-")


def test_prompt_carries_older_turn_summary():
    prompt = system_prompt(
        dealer_name="Niphad Tractors",
        language="mr",
        kb_snippets=[],
        summary="Customer wants a 50 HP tractor and a showroom visit.",
    )
    assert "CONVERSATION SO FAR" in prompt
    assert "Customer wants a 50 HP tractor and a showroom visit." in prompt


def test_short_chat_has_no_summary_block():
    assert "CONVERSATION SO FAR" not in _prompt()
