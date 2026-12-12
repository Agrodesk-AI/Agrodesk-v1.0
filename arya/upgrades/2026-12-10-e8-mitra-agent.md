# Upgrade: E8 Mitra, the WhatsApp lead agent

- **Date:** 2026-12-10
- **Status:** in progress (M0 decided, M1 done 2026-12-10, M2 done 2026-12-12, M3 done 2026-12-12, M4 done 2026-12-12, M5 waits for approval)
- **Area:** api | workers | web
- **Branch:** `feat/Mitra-Agent`

## Goal
Every new lead gets a WhatsApp reply within 5 minutes in business hours. Mitra qualifies and scores the lead,
answers from the dealer's KB, and hands off to a human on price / discount / delivery / complaint /
low confidence. It never promises price, delivery date, subsidy eligibility or unapproved discounts.
Sources: `docs/SYSTEM_DESIGN.md` §1.1, §2.2, §3.3, §3.4, §3.7, §4.3; `docs/SYSTEM_DESIGN_v2.md` path A, §failure modes.

## Scope from the docs
- Graph: `load_context → guard_input → classify → qualify → (draft_answer) → guard_output → outbox`.
- LangGraph (DECISIONS trade-off #6) with a Postgres checkpointer, one thread per `(customer_id, channel)`.
  Nodes are plain Python; the LLM is called only inside `draft_answer` / `extract_fields`.
- Structured output validated with Pydantic; invalid → retry once → human task.
- Guards are code: `guard_input` (opt-out, abuse, prompt-injection patterns), `guard_output`
  (regex + semantic checks for price, delivery date, subsidy, discount). Blocked → human task, not a reply.
- Tool allow-list: `retrieve_kb`, `score_lead`, `create_task`, `update_lead`, `send_message_intent`.
  `dealer_id` comes from graph state, never from LLM output.
- Model router (cheap default, stronger on complexity / low-confidence KB hits), one config file;
  fallback vendor on 5xx / >10 s.
- Rolling summary after N messages: 200-token summary + last 4 turns.
- Every run writes `agent_runs` (prompt version, model, tokens, cost, latency, outcome) + Langfuse trace;
  "Why this reply?" link on lead detail.
- Agent failure is never silent: human task + `needs_human=true` on the lead.
- Kill switch `agent_enabled` per dealer + global. LLM down → short template reply explaining the delay.
- Silent-lead rule: max 3 automated messages in 5 days, then stop + human task.
- Celery pool `agents` (low concurrency) separate from `senders`.
- Alerts: first-reply p95 > 5 min, guard-trip rate > 10%/h.

## Current state (2026-12-10)
- Built: WhatsApp gateway (E6): `WhatsAppProvider` Protocol + Fake, signed webhook, inbound recording,
  opt-out keywords, 24 h session window, outbox with retries/dead-letter. KB + hybrid search (E7).
  Planner (E5). `leads.score` column (String(10)) exists, unused.
- Missing: any agent code (`packages/agents` is empty), LLM adapter, `agent_runs` table, `needs_human`
  flag, lead auto-creation from an inbound WhatsApp message, enqueue-on-inbound, first-message on new
  lead, per-dealer kill switch, LangGraph / Langfuse deps.
- Channel stubs: `packages/channels/whatsapp` (Protocol: send_session, send_template, verify_signature,
  parse_webhook; Fake only), `sms` (5-line Protocol + Fake), `embeddings` (Fake 384-dim).
- Undecided: BSP, LLM vendor, embedding vendor.

## Plan
**M0 Decisions.** Decided 2026-12-10 by Prasad: **Claude** is the LLM, **LangGraph** is the runner.
Defaults: `claude-opus-5-5` for both tiers, effort medium (all config). Score format stays the existing
`hot | warm | dead`. Still open: behaviour outside business hours, LangGraph checkpointer (not used in M1).

**M1 Plumbing. DONE 2026-12-10** (see Outcome).
1. `packages/channels/llm`: `LLMProvider` Protocol (structured JSON output, token/cost accounting) + Fake
   with scripted responses. Factory via `LLM_PROVIDER`.
2. Migration 0011: `agent_runs` (RLS), `leads.needs_human`, `dealers.agent_enabled`,
   `conversations.summary`, LangGraph checkpoint tables if we use it.
3. Inbound webhook → if no open lead, create one (`source='whatsapp'`) → enqueue `agents.run_mitra`
   in the same transaction (via outbox-style job row so nothing is lost).
4. Celery `agents` queue + task skeleton that loads context and writes an `agent_runs` row.

**M2 Mitra core graph. DONE 2026-12-12** (see Outcome).
5. `guard_input`, `classify` (intents: question, qualify-info, price, discount, delivery, complaint,
   other), handoff rule → `create_task` + `needs_human`.
6. `qualify` / `extract_fields` (model interest, village, timeline, finance need, trade-in).
7. `draft_answer` with `retrieve_kb`, then `guard_output`; pass → `send_message_intent` → outbox.
8. Failure paths: invalid JSON retry once, LLM down → template + task.

**M3 Lead lifecycle.**
9. First reply ≤ 5 min on any new lead (template if outside 24 h window).
10. `score_lead` (hot/warm/cold from extracted fields, rule-based), `update_lead` stage
    new → contacted → qualified.
11. Silent-lead sequence (max 3 automated in 5 days) as a beat job; rolling summary.

**M4 Dealer surfaces + evals.**
12. Lead detail: conversation thread, "Why this reply?" (agent_runs), needs-human badge,
    pause/take over the conversation; agent toggle in settings (owner only).
13. `packages/evals`: golden conversations en/mr/hi covering handoffs and forbidden promises; CI runs
    against the Fake + a guard-only suite.
14. Metrics: first-reply latency, guard-trip rate.

**M5 Real vendors (after decisions).** Real LLM adapter, Langfuse, then the BSP adapter once picked.
Pilot with the dealer's own WA number (design assumption 5).

## Data / migration
0011: `agent_runs` (dealer_id, lead_id, conversation_id, prompt_version, model, tokens_in/out, cost,
latency_ms, outcome, guard_trips jsonb, error) with RLS; `leads.needs_human bool`;
`dealers.agent_enabled bool`; `conversations.summary text`; maybe checkpoint tables.

## Tests
All run as `agrodesk_app` (never the superuser, or RLS turns off). Per milestone: cross-tenant test for
every new endpoint and for `agent_runs`; graph tests with the Fake LLM for each handoff intent;
guard_output blocks price/delivery/subsidy/discount strings in en/mr/hi; webhook → lead → agent → outbox
end-to-end; kill switch; silent-lead cap.

## Risks and open questions
- LangGraph adds a dependency + its own checkpoint tables; must also respect RLS / tenant context.
- Marathi/Hindi guard regex needs native-speaker review.
- Embeddings are still Fake: KB answers will be weak until a vendor is picked.
- No BSP yet: everything is testable end-to-end only with the Fake provider.

## Outcome
**M1 (2026-12-10):**
- `packages/channels/llm/`: `LLMProvider` Protocol, `ClaudeProvider`, `FakeLLMProvider`, pricing, factory.
- Migration `0011_mitra_agent.py`: `agent_runs` (RLS, one queued run per conversation), `leads.needs_human`,
  `dealers.agent_enabled` (default false), lead source `whatsapp`.
- `app/services/agent_service.py`: inbound -> open lead + queued run; worker claim/execute; hand-off on failure;
  stale-run sweep. Wired into `routers/webhooks.py`. `app/jobs/agents.py` + beat every 15 s on queue `agents`.
- `packages/agents/mitra/graph.py`: LangGraph skeleton (`load_context -> finish`, outcome `noop`).
- docker-compose `agent-worker`; settings `LLM_*`, `MITRA_*`; deps `anthropic`, `langgraph`.
- Tests: `test_llm_adapter.py` (13), `test_mitra_m1.py` (9). Full suite as `agrodesk_app`: 154 passed,
  4 failed (pre-existing `test_kb.py`).
- Not done in M1 (by design): no replies are sent yet; LLM retry/template-on-outage is M2.

**M2 (2026-12-12):**
- `packages/agents/mitra/`: `graph.py` (8 nodes), `schemas.py` (Understanding, Draft), `prompts.py`
  (`mitra-m2-v1`), `guards.py` (input/output regex, en/mr/hi), `texts.py` (holding replies).
- Migration `0012_lead_qualification.py`: `leads.qualification` JSONB.
- `agent_service`: builds deps (LLM + tenant-bound `retrieve_kb`), writes outbox reply, facts, usage/cost,
  guard trips and trace onto `agent_runs`; hand-off on any graph hand-off.
- Fixed `kb_service.search` float x Decimal bug (unblocks retrieve_kb; fixes the 4 old `test_kb` failures).
- Tests: `test_mitra_graph.py` (38, no DB), `test_mitra_m2.py` (5, DB incl. KB tenant isolation);
  M1 tests updated for the new graph signature.
- Open for M3: after-hours behaviour (proposed: reply as usual, hand-off tasks due at next opening).

**M3 (2026-12-12):**
- `app/services/mitra_lifecycle.py`: new → contacted on Mitra's first message; contacted → qualified when
  model + purchase timeline are known; score hot (now / within 1 month) or warm (1-3 months, later, or a
  model), upgrade-only, never touches `dead`. Events are `actor_type='agent'`.
- `app/services/mitra_sequence.py` + beat `agents-sequences-every-minute`: first-reply template, nudge 1
  after 24 h silence, nudge 2 after 48 h more, hand-off (`silent_lead`) 48 h after that or when the 5-day
  window ends. Hard cap 3 per lead in any 5 days. Messages only in business hours. A customer reply
  pauses it and starts a fresh episode.
- Rolling summary: over 16 unsummarised messages, all but the last 6 (and the customer's unanswered burst)
  are folded into `conversations.summary`; `summary_upto` (migration 0013) marks the point. Fallback to the
  last 20 messages if the summary call fails. Prompts now `mitra-m3-v1`.
- `hand_off` works without a run and sets the task due at the next opening.
- Tests: `test_mitra_m3.py` (9). Full suite 210 passed.
- Before pilot: create/approve the 3 templates; legal check on the first-reply consent rule.

**M4 (2026-12-12):**
- API (`app/routers/agent.py`, `app/services/mitra_dealer_service.py`): `GET /v1/leads/{id}/conversation`,
  `GET /v1/leads/{id}/agent-runs`, `POST /v1/leads/{id}/agent/take-over` and `/hand-back`,
  `GET|PUT /v1/dealer/agent` (PUT owner only), `GET /v1/dealer/agent/metrics?days=7`. Leads now return
  `needs_human` + `qualification`; `GET /v1/leads?needs_human=true` filters.
- Web: `components/mitra-panel.tsx` on lead detail (thread, Needs you badge, take over / give back,
  Why this reply? sheet), `components/mitra-settings.tsx` on the profile page, Mitra events labelled in the
  timeline, Needs you badge in the leads list. en/mr/hi strings.
- Evals: `packages/evals/mitra/` with `guard_cases.json` (33), `golden.json` (22 chats, en/mr/hi), `run.py`.
  Free run is inside `make test`; `cd apps/api && PYTHONPATH=../.. python -m packages.evals.mitra.run --live`
  runs Claude (costs money).
- Tests: `test_mitra_m4.py` (5), `test_mitra_evals.py` (1). Full suite 216 passed. Web tsc + next build pass.

