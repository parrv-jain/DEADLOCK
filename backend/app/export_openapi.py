"""Write the response examples, openapi.json and the frontend types: python -m app.export_openapi

Run it after changing the API. A test fails if any of these files is out of date.
"""

import asyncio
import json
import sys
from datetime import date
from typing import Any

from pydantic import BaseModel

from app.api.examples import EVENT_EXAMPLES, EXAMPLES_FILE, MODEL_ANSWER, REQUESTS
from app.config import BACKEND_DIR
from app.extraction.limits import Limits
from app.extraction.provider import Prompt
from app.schemas.case import AnalyseRequest, PlanRequest, ReplanRequest
from app.schemas.extraction import ExtractRequest
from app.services.catalogue import get_catalogue
from app.services.extraction import Assistant
from app.services.planning import analyse_case, plan_case, replan_case

OPENAPI_FILE = BACKEND_DIR / "openapi.json"
EXAMPLE_DAY = date(2026, 1, 31)  # Fixed, so that the examples do not change every day.
TYPES_FILE = BACKEND_DIR.parent / "frontend" / "lib" / "api" / "schema.ts"


class RecordedModel:
    """Answers with saved text, so that examples and tests need no AI service."""

    def __init__(self, answer: str) -> None:
        self.answer = answer

    async def prepare(self) -> None: ...

    async def close(self) -> None: ...

    async def generate(self, prompt: Prompt) -> str:
        return self.answer


def build_examples() -> dict[str, Any]:
    source = get_catalogue()
    model = RecordedModel(json.dumps(MODEL_ANSWER))
    assistant = Assistant(True, model, Limits(per_minute=1, at_once=1), max_characters=2_000)
    description = ExtractRequest.model_validate(REQUESTS["extract"])
    started = ReplanRequest.model_validate(EVENT_EXAMPLES["application_started"]["value"])
    responses: dict[str, BaseModel] = {
        "extract": asyncio.run(assistant.extract(description, source)),
        "analyse": analyse_case(AnalyseRequest.model_validate(REQUESTS["analyse"]), source),
        "plan": plan_case(PlanRequest.model_validate(REQUESTS["plan"]), source, EXAMPLE_DAY),
        "replan": replan_case(
            ReplanRequest.model_validate(REQUESTS["replan"]), source, EXAMPLE_DAY
        ),
        "started": replan_case(started, source, EXAMPLE_DAY),
    }
    return {
        name: _without_timing(response.model_dump(mode="json"))
        for name, response in responses.items()
    }


def _without_timing(value: Any) -> Any:
    """Solving time is the only thing that differs between equal requests."""
    if isinstance(value, dict):
        return {
            key: 0.01 if key == "wall_seconds" else _without_timing(entry)
            for key, entry in value.items()
        }
    return [_without_timing(entry) for entry in value] if isinstance(value, list) else value


def to_text(content: Any) -> str:
    return json.dumps(content, indent=1, ensure_ascii=False) + "\n"


def to_typescript(openapi: dict[str, Any]) -> str:
    """One type per schema. Responses always contain every field, so only requests have optional
    ones."""
    lines = ["// Generated from the API by `python -m app.export_openapi`. Do not edit.", ""]
    for name, schema in sorted(openapi["components"]["schemas"].items()):
        if "properties" not in schema:
            lines += [f"export type {name} = {_type(schema)};", ""]
            continue
        required = schema.get("required", [])
        lines.append(f"export type {name} = {{")
        for field, value in schema["properties"].items():
            optional = "?" if name.endswith("Request") and field not in required else ""
            lines.append(f"  {field}{optional}: {_type(value)};")
        lines += ["};", ""]
    return "\n".join(lines)


def _type(schema: dict[str, Any]) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return " | ".join(dict.fromkeys(_type(option) for option in schema[key]))
    if "const" in schema:
        return json.dumps(schema["const"])
    if "enum" in schema:
        return " | ".join(json.dumps(value) for value in schema["enum"])
    match schema.get("type"):
        case "array" if "prefixItems" in schema:
            return f"[{', '.join(_type(item) for item in schema['prefixItems'])}]"
        case "array":
            inner = _type(schema["items"])
            return f"({inner})[]" if " | " in inner else f"{inner}[]"
        case "object":
            # Checked keys are written as patterns instead of additional properties.
            values = [*schema.get("patternProperties", {}).values()]
            return (
                f"Record<string, {_type(values[0] if values else schema['additionalProperties'])}>"
            )
        case "integer" | "number":
            return "number"
        case "string" | "boolean" | "null" as simple:
            return simple
    raise ValueError(f"no TypeScript type for {schema}")


def main() -> int:
    EXAMPLES_FILE.write_text(to_text(build_examples()), encoding="utf-8", newline="\n")
    from app.main import create_app  # Reads the examples written above.

    openapi = create_app().openapi()
    OPENAPI_FILE.write_text(to_text(openapi), encoding="utf-8", newline="\n")
    TYPES_FILE.write_text(to_typescript(openapi), encoding="utf-8", newline="\n")
    print(f"Wrote {EXAMPLES_FILE.name}, {OPENAPI_FILE.name} and {TYPES_FILE.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
