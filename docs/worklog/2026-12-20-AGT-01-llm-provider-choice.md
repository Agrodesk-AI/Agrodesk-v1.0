# AGT-01: Choose LLM provider (cheap + strong) tested on hi and mr

- **Date:** 2026-12-20
- **Who:** OpenCode
- **Branch / PR:** sprint/agt-support-recovery / pending
- **Status:** done

## What was done

- Added `scripts/bench_llm.py` to run the full golden eval set against candidate models
  with both router tiers pinned to the candidate (so routing cannot hide a weak model)
  and write a JSON summary with pass rate per language, guard pass rate, cost and
  latency.
- Fixed `packages/llm/anthropic.py` `API_VERSION` from `2024-10-22` to `2023-06-01`
  after live probing showed the Anthropic Messages API rejects the old header value.
- Benchmarked `claude-haiku-5-5` and `claude-sonnet-5-5` live on the 113-case eval set
  (`docs/eval/bench-live.json`), covering en (49), hi (34), mr (30), code-mixed and
  six states, including 53 deterministic guardrail cases.
- Recorded the provider/model choice and benchmark results in `docs/DECISIONS.md`;
  updated `.env.example` model/pricing examples.

## Files changed (main ones)

- `scripts/bench_llm.py` (new)
- `packages/llm/anthropic.py`
- `docs/eval/bench-live.json` (new; benchmark report)
- `.env.example`

## Decisions made

- Chosen provider: Anthropic Claude Messages API (`LLM_PROVIDER=anthropic`).
- Chosen tiers: `claude-haiku-5-5` (cheap, routine / high KB confidence) and
  `claude-sonnet-5-5` (strong, weak KB retrieval / harder reasoning); defaults already
  set in `app/core/config.py`.
- Results:
  - `claude-haiku-5-5`: 103/113 (91.2%), guard 100%, en 45/49 (91.8%),
    hi 33/34 (97.1%), mr 25/30 (83.3%), ~$0.104 total, avg 2160 ms.
  - `claude-sonnet-5-5`: 105/113 (92.9%), guard 100%, en 45/49 (91.8%),
    hi 33/34 (97.1%), mr 27/30 (90.0%), ~$0.250 total, avg 2367 ms.
- Rationale: Sonnet costs ~2.4× Haiku for +2 cases (mostly Marathi sentence-count
  checks and a couple of indirect escalations), so routing routine turns to Haiku and
  weak-retrieval turns to Sonnet keeps spend near Haiku while giving hard cases the
  stronger model. Hindi is strong on both (97%); Marathi is the weaker language and is
  tracked by the eval set.

## Tests run and results

```
python -m scripts.bench_llm --provider anthropic \
    --models claude-haiku-5-5,claude-sonnet-5-5 --json docs/eval/bench-live.json
claude-haiku-5-5: 103/113 (91%) guard 100% · $0.1039 · avg 2160 ms
  en: 45/49 (92%)  hi: 33/34 (97%)  mr: 25/30 (83%)
claude-sonnet-5-5: 105/113 (93%) guard 100% · $0.2496 · avg 2367 ms
  en: 45/49 (92%)  hi: 33/34 (97%)  mr: 27/30 (90%)
prompt riva-v2
```

## Left to do / follow-ups

- Remaining failures are prompt/format issues (max_sentences, Devanagari script
  enforcement, indirect escalation keywords, number formatting in Marathi) tracked by
  the eval set; fixing them is a prompt change requiring a fresh eval run.
- Live CI eval gate (REPO-11) still pending.

## Notes for the next person or agent

- `scripts/bench_llm.py` overrides `settings.agent_model_cheap/strong` per candidate;
  it needs a live key (`ANTHROPIC_API_KEY` or `LLM_API_KEY`) and can take ~15 minutes
  for 2 models × 113 cases. The run may hit transient network errors; the adapter's
  retries cover most of them.
- `docs/eval/bench-live.json` contains case ids and check messages only (synthetic eval
  data), no customer data.
