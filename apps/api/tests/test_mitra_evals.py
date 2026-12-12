"""Mitra eval suites that need no LLM (guards + golden chats on the Fake) run
with every `make test`. The live suite: `python -m packages.evals.mitra.run --live`
(costs money)."""

from packages.evals.mitra.run import report, run_all


async def test_guard_and_golden_suites_pass():
    results = await run_all(live=False)
    assert {r.suite for r in results} == {"guards", "graph"}
    assert all(r.ok for r in results), report(results)
