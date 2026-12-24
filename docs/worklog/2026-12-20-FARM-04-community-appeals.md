# FARM-04 — Store and review community moderation appeals

- **Date** 2026-12-20
- **Branch** `codex/farm-04-community-appeals`
- **Status** locally verified

Warned and suspended farmers can submit an appeal from their profile and see the outcome and review note. The ops queue lets an authorized platform admin uphold the decision or restore access and records the reviewer. The existing POST receipt is preserved. A farmer can see only their own appeals, and repeat submissions while one is pending return the same acknowledgement.

Migration 0032 adds the farmer-scoped appeal record. The moderation and appeal API suite passed 24 tests under the non-superuser database role. Python lint and web TypeScript passed.

Integration review isolated Pending and Reviewed requests into separate tab instances so an earlier response cannot overwrite the current queue. The browser regression delays the Pending response while opening Reviewed.
