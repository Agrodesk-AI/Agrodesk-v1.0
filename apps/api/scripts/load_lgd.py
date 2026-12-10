#!/usr/bin/env python3
"""Bulk-load LGD location data from CSV files on disk.

Usage:
    python -m scripts.load_lgd data/lgd/

Expects a directory with files named by level:
    states.csv, districts.csv, tehsils.csv, villages.csv, neighbours.csv

Each file is optional — only found files are loaded. Order: states → districts
→ tehsils → villages → neighbours (FK dependencies). Idempotent: safe to re-run.

Options:
    --local-lang LANG   Tag local-name column as this language (e.g. mr, hi)
    --source SOURCE     Source tag for neighbour edges (default: import)
"""

import argparse
import asyncio
import sys
from pathlib import Path

# allow `python -m scripts.load_lgd` from apps/api/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.db import SessionLocal  # noqa: E402
from app.security.tenant import set_tenant_context  # noqa: E402
from app.services import location_import  # noqa: E402

LOAD_ORDER = ["states", "districts", "tehsils", "villages"]


async def main(data_dir: Path, local_lang: str | None, source: str) -> None:
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)

        for level in LOAD_ORDER:
            path = data_dir / f"{level}.csv"
            if not path.exists():
                print(f"  skip {level} (no {path.name})")
                continue
            csv_text = path.read_text(encoding="utf-8-sig")
            count = await location_import.import_level(session, level, csv_text, local_lang)
            print(f"  {level}: {count} rows upserted")

        nb_path = data_dir / "neighbours.csv"
        if nb_path.exists():
            csv_text = nb_path.read_text(encoding="utf-8-sig")
            count = await location_import.import_neighbours(session, csv_text, source)
            print(f"  neighbours: {count} edges upserted")
        else:
            print("  skip neighbours (no neighbours.csv)")

    print("done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bulk-load LGD CSVs into Agrodesk")
    parser.add_argument("data_dir", type=Path, help="Directory with LGD CSV files")
    parser.add_argument("--local-lang", default=None, help="Language code for local names")
    parser.add_argument("--source", default="import", help="Source tag for neighbour edges")
    args = parser.parse_args()

    if not args.data_dir.is_dir():
        print(f"error: {args.data_dir} is not a directory", file=sys.stderr)
        sys.exit(1)

    asyncio.run(main(args.data_dir, args.local_lang, args.source))
