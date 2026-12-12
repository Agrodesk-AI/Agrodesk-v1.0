# arya/ — Arya's workspace

This folder tracks everything Arya does on Agrodesk: upgrades, context, changes, logs and progress.
It sits alongside the team docs in `docs/` and does not replace them. Team-wide decisions still go in
`docs/DECISIONS.md`, and shipped epics still go in `docs/PROGRESS.md`.

## Files

| File | What goes in it |
|---|---|
| `CONTEXT.md` | How the project works from Arya's side: stack, layout, conventions, and decisions Arya made or learned. Read this first. |
| `PROGRESS.md` | Current tasks and their status (todo / in progress / blocked / done). |
| `CHANGELOG.md` | One dated entry per change Arya makes: what changed, which files, how it was tested. Newest first. |
| `upgrades/` | One file per upgrade plan or larger piece of work, e.g. `upgrades/2026-12-kb-decimal-fix.md`. Start from `upgrades/_TEMPLATE.md`. |

## How to use it

1. Before starting work, read `CONTEXT.md` and check `PROGRESS.md`.
2. For anything bigger than a small fix, copy `upgrades/_TEMPLATE.md` to a new file and write the plan first.
3. Move the task in `PROGRESS.md` as it goes.
4. When a change lands, add an entry to `CHANGELOG.md` (and update `docs/PROGRESS.md` if it ships a feature).
5. If you learn something non-obvious about the codebase, add it to `CONTEXT.md`.
