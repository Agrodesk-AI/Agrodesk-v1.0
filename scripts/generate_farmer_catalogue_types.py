"""Generate the farmer catalogue web contract from the FastAPI OpenAPI schema."""

import json
from pathlib import Path

from app.main import app

from scripts.generate_farmer_chat_types import render

PATH = "/v1/farmer/catalogue"
TARGET = Path(__file__).resolve().parents[1] / "apps/web/src/lib/generated/farmer-catalogue.ts"


def main() -> None:
    spec = app.openapi()
    response = spec["paths"][PATH]["get"]["responses"]["200"]["content"]["application/json"]
    item = render(response["schema"]["items"])
    fields = render(spec["components"]["schemas"][item])
    lines = [
        "// Generated from FastAPI OpenAPI by scripts/generate_farmer_catalogue_types.py.",
        f"export const FARMER_CATALOGUE_PATH = {json.dumps(PATH)};",
        f"export type {item} = {fields};",
    ]
    TARGET.write_text("\n\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
