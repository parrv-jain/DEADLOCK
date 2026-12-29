"""Write the response examples and openapi.json: python -m app.export_openapi

Run it after changing the API. A test fails if either file is out of date.
"""

import json
import sys
from typing import Any

from pydantic import BaseModel

from app.api.examples import EXAMPLES_FILE, REQUESTS
from app.config import BACKEND_DIR
from app.schemas.case import AnalyseRequest, PlanRequest, ReplanRequest
from app.services.catalogue import get_catalogue
from app.services.planning import analyse_case, plan_case, replan_case

OPENAPI_FILE = BACKEND_DIR / "openapi.json"


def build_examples() -> dict[str, Any]:
    source = get_catalogue()
    responses: dict[str, BaseModel] = {
        "analyse": analyse_case(AnalyseRequest.model_validate(REQUESTS["analyse"]), source),
        "plan": plan_case(PlanRequest.model_validate(REQUESTS["plan"]), source),
        "replan": replan_case(ReplanRequest.model_validate(REQUESTS["replan"]), source),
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


def main() -> int:
    EXAMPLES_FILE.write_text(to_text(build_examples()), encoding="utf-8", newline="\n")
    from app.main import create_app  # Reads the examples written above.

    OPENAPI_FILE.write_text(to_text(create_app().openapi()), encoding="utf-8", newline="\n")
    print(f"Wrote {EXAMPLES_FILE.name} and {OPENAPI_FILE.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
