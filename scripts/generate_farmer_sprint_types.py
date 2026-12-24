"""Generate web contracts for farmer rental and community feature APIs."""

from pathlib import Path

from scripts.generate_farmer_chat_types import render

from app.main import app

TARGET = Path(__file__).resolve().parents[1] / "apps/web/src/lib/generated/farmer-sprint.ts"
PATHS = {
    "FARMER_APPEAL_PATH": "/v1/farmer/appeal",
    "ADMIN_APPEALS_PATH": "/v1/admin/farmers/appeals",
    "ADMIN_APPEAL_DECISION_PATH": "/v1/admin/farmers/appeals/{appeal_id}/decide",
}
NAMES = ("AppealIn", "AppealOut", "AppealReceipt", "AdminAppealOut", "AppealDecisionIn")


def main() -> None:
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    lines = [
        "// Generated from FastAPI OpenAPI by scripts/generate_farmer_sprint_types.py.",
        *(
            f'export const {name} = "{path}";'
            for name, path in PATHS.items()
            if path in spec["paths"]
        ),
        *(f"export type {name} = {render(schemas[name])};" for name in NAMES),
    ]
    TARGET.write_text("\n\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
