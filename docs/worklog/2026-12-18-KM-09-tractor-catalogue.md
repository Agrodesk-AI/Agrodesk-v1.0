# KM-09: Tractor catalogue seed data

- **Date:** 2026-12-18
- **Who:** Claude (Claude Code)
- **Branch / PR:** claude/farmer-side-features-b00b25
- **Status:** done

## What was done

- Created `apps/api/app/data/tractor_catalogue.py` with 96 models across 19 brands.
- Covers all major brands by Indian market share: Mahindra, Massey Ferguson (TAFE), Sonalika, Swaraj, John Deere, New Holland, Escorts Kubota (Farmtrac/Powertrac), Eicher, VST, Preet, Captain, Indo Farm, Force, ACE, Same Deutz-Fahr, Digitrac, Kartar, Standard, Kubota.
- Each entry has: brand, model, HP, specs (cylinders, drive, category).
- Categories: mini (<25 HP), compact (25–30), utility (30–50), medium (50–65), heavy (65+).

## Files changed (main ones)

- `apps/api/app/data/tractor_catalogue.py` — NEW, seed data
- `docs/ROADMAP.md` — KM-09 ticked
- `CHANGELOG.md` — entry added

## Decisions made

- HP values are approximate nameplate HP, not PTO HP. Sufficient for matching and display.
- Seed data is a Python list of tuples (not a migration INSERT). A seed script or migration can consume it.

## Tests run and results

```
Data file — no runtime tests. Existing catalogue_service.py + test_catalogue.py use TractorCatalogue model; seed data populates it.
```

## Left to do / follow-ups

- Seed script or Alembic data migration to INSERT rows from CATALOGUE list.
- Verify HP and specs with native-speaker dealer review before pilot.

## Notes for the next person or agent

- To add models, append to the brand's section in `tractor_catalogue.py`. Keep sorted by HP.
- Dealers overlay prices via DealerModel; catalogue is shared/global.
