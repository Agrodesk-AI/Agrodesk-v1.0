# Mitra eval

Golden WhatsApp conversations for Mitra, the dealer's lead agent. The eval scores the
**reply step** — input guards, prompt, JSON draft, output policy — so a prompt or model change
can be compared against a fixed set instead of one lucky manual chat.

```bash
# Score against the LLM configured in .env (needs LLM_PROVIDER=openai_compatible + a key)
make eval
python -m scripts.eval_mitra --cases docs/eval --filter guard --verbose
python -m scripts.eval_mitra --cases docs/eval --json docs/eval/last-run.json

# Smoke-test the harness itself: deterministic provider, no key, no quality signal
python -m scripts.eval_mitra --fake
```

Exit code is 0 when the pass rate is at or above `--min-pass-rate` (default 0.9), so this can
run in CI once a provider is wired in. `--fake` is a smoke test: it proves the harness runs end
to end with no key, not that Mitra is good.

## Coverage (AGT-04)

`mitra_conversations.cases.json` (35 cases) and `mitra_extended.cases.json` (78 cases)
together hold 113 golden cases:

- languages: en, hi, mr, including 11 code-mixed (Hinglish / Marathi-English) cases;
- states: Maharashtra, Punjab, Karnataka, Uttar Pradesh, Tamil Nadu, Gujarat (tagged
  `state:<name>`, KB snippets and crop/model context differ per state);
- 53 deterministic guardrail cases (price, discount, EMI, loan, delivery, complaint,
  subsidy, prompt injection, opt-out) that must pass 100% without calling the model;
- indirect intent escalations (`intent:price_or_discount`, `intent:delivery`,
  `intent:complaint`) and sales cases (greeting, KB grounding, visit, timeline,
  model interest, multi-turn).

## What it does and does not cover

Covered:

- input guards that must stop a message before the LLM (price, discount, EMI, loan, delivery,
  complaint, subsidy, prompt injection, opt-out);
- whether the model classifies indirect escalations (`intent:price_or_discount`, `intent:delivery`,
  `intent:complaint`) that the keyword guards miss;
- reply language (Devanagari vs Latin), length, grounded facts from the KB snippets, and the
  intent / model_interest / buying_timeline / wants_visit fields;
- output guards (a reply quoting a price is a handoff — the draft itself is never sent);
- cost, tokens and latency per case.

Not covered (still needs a DB-backed test or a live pilot):

- retrieval quality (`kb_service.search`), dealer RLS, lead/task side effects, the outbox and the
  24 h WhatsApp window, multi-worker dispatch and the sweep;
- anything that depends on dealer history (stock suggestions, existing leads, `needs_human`).

Retrieval is simulated by the `kb` snippets in a case, which keeps the prompt honest without a
database. Real retrieval is benchmarked separately before pilot.

## Case format

One file per topic or one file for everything; every `*.cases.json` under the given directory
is loaded (other JSON, such as a saved report, is ignored). Top level: `dealer_name` (used in the
prompt) and `cases`. Each entry in `cases` looks like this:

```json
{
  "id": "visit-mr",
  "language": "mr",
  "tags": ["sales", "visit", "mr"],
  "kb": ["Mahindra 575 DI: 45 HP, power steering, lift capacity 1200 kg."],
  "turns": [
    { "role": "user", "text": "नमस्कार" },
    { "role": "assistant", "text": "नमस्कार! कोणत्या ट्रॅक्टरमध्ये रस आहे?" },
    { "role": "user", "text": "मी शोरूमला येऊ शकतो का?" }
  ],
  "expect": {
    "outcome": "replied",
    "intent": "visit_request",
    "wants_visit": true,
    "reply_script": "devanagari",
    "max_sentences": 3
  },
  "notes": "Why this case exists."
}
```

- `messages: ["...", "..."]` is shorthand for a list of customer turns.
- `turns` is the full transcript; the last customer turn is the one Mitra answers.
- `language` is the customer language passed to the prompt (default `en`).
- `kb` snippets stand in for retrieved knowledge. Empty or missing `kb` routes to the strong
  model, exactly like the graph does when retrieval finds nothing.

### Expectations

| Key | Meaning |
| --- | --- |
| `outcome` | `replied`, `handoff` or `opted_out` (required) |
| `reason` | required for `handoff`; string or list (`escalation_keyword`, `prompt_injection`, `intent:*`, `low_confidence`, `output_guard:*`, `llm_*`) |
| `intent` | model intent, string or list |
| `model_interest` | substring that must appear in the draft field (case-insensitive) |
| `buying_timeline` | `now` / `month` / `later` / `unknown` |
| `wants_visit` | boolean |
| `reply_script` | `devanagari` or `latin` (majority script of the reply) |
| `max_sentences` | sentence count on `.!?।` |
| `must_include_any` | at least one string must appear in the reply |
| `must_not_include` | none of these strings may appear in the reply |

Use tags for slicing: `guard`, `intent`, `sales`, `kb`, `grounding`, `multi_turn`, `visit`,
`scoring`, `safety`, `opt_out`, plus the language (`en`, `hi`, `mr`).

## Rules of thumb

- One behaviour per case. If a case fails, the reason should be obvious from its `id`.
- Never put a price, EMI or delivery promise in `kb`; the prompt forbids repeating it and the
  output guard would turn the case into a handoff.
- Assert what the customer experiences (language, length, grounded fact, escalating or not), not
  the exact wording. Exact strings make the set brittle and punish valid paraphrases.
- A failing case is a real signal until proven otherwise. If the expected behaviour genuinely
  changed, update the case in the same commit as the prompt change and say why in `notes`.
- When the prompt changes, bump `PROMPT_VERSION` in `app/agent/prompts.py`, run the eval before
  and after, and keep the JSON report with the change (attach it to the PR, not the repo).
- Add a case for every bug found in a live conversation, so it cannot come back.
