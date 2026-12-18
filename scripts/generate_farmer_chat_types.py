"""Generate the farmer chat web contract from the FastAPI OpenAPI schema."""

import json
from pathlib import Path

from app.main import app

TARGET = (
    Path(__file__).resolve().parents[1] / "apps/web/src/lib/generated/farmer-chat.ts"
)
PATH = "/v1/farmer/chat"


def render(schema: dict) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema:
        return " | ".join(render(option) for option in schema["anyOf"])
    if "enum" in schema:
        return " | ".join(json.dumps(value) for value in schema["enum"])
    kind = schema["type"]
    if kind == "array":
        return f"Array<{render(schema['items'])}>"
    if kind == "object":
        required = schema.get("required", [])
        fields = []
        for key, value in schema["properties"].items():
            optional = "" if key in required else "?"
            fields.append(f"  {key}{optional}: {render(value)};")
        return "{\n" + "\n".join(fields) + "\n}"
    return {
        "string": "string",
        "integer": "number",
        "null": "null",
        "boolean": "boolean",
    }[kind]


def main() -> None:
    spec = app.openapi()
    operation = spec["paths"][PATH]["post"]
    content = operation["requestBody"]["content"]
    request = render(content["application/json"]["schema"])
    response = render(
        operation["responses"]["200"]["content"]["application/json"]["schema"]
    )
    schemas = spec["components"]["schemas"]
    definitions = [
        f"export type {name} = {render(schemas[name])};"
        for name in sorted(schemas)
        if name.startswith("FarmerChat")
    ]
    lines = [
        "// Generated from FastAPI OpenAPI by scripts/generate_farmer_chat_types.py.",
        f"export const FARMER_CHAT_PATH = {json.dumps(PATH)};",
        f"export type FarmerChatRequest = {request};",
        f"export type FarmerChatResponse = {response};",
        *definitions,
    ]
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text("\n\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
