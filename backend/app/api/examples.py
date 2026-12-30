"""Examples for Swagger UI, all synthetic. Responses are real ones, saved by app.export_openapi."""

import json
from pathlib import Path
from typing import Any

EXAMPLES_FILE = Path(__file__).with_name("response_examples.json")

FLOOD_CASE = {
    "mode": "demo",
    "scenario_id": "flood",
    "held": [],
    "facts": {"EX_BIRTH_REGISTERED": True, "EX_AGE_YEARS": 34},
    "goals": ["EX_BIRTH_RECORD", "EX_CITIZEN_CARD"],
}
AFTER_REFUSAL = FLOOD_CASE | {"refused_routes": ["citizen_card_interview"]}
PREFERENCES = {"objective": "fastest"}
DESCRIPTION = (
    "A flood destroyed my citizen card and my birth record. My neighbour signed a statement for "
    "me. I need a new citizen card as soon as possible."
)
# What a model answers to it, so that the example needs no real one.
MODEL_ANSWER = {
    "language": "en",
    "incident": {"value": "flood", "quote": "A flood destroyed"},
    "place": {"value": "not_stated", "quote": ""},
    "preference": {"value": "fastest", "quote": "as soon as possible"},
    "items": [
        {"id": "EX_CITIZEN_CARD", "status": "lost", "quote": "destroyed my citizen card"},
        {
            "id": "EX_BIRTH_RECORD",
            "status": "lost",
            "quote": "destroyed my citizen card and my birth record",
        },
        {
            "id": "EX_NEIGHBOUR_STATEMENT",
            "status": "have",
            "quote": "My neighbour signed a statement for me",
        },
    ],
    "answers": [],
    "goals": [{"id": "EX_CITIZEN_CARD", "quote": "I need a new citizen card"}],
    "unclear": [],
    "not_listed": [],
}
REQUESTS = {
    "extract": {
        "description": DESCRIPTION,
        "case": {"mode": "demo", "scenario_id": "flood"},
    },
    "analyse": {"case": FLOOD_CASE},
    "plan": {"case": FLOOD_CASE, "preferences": PREFERENCES},
    "replan": {
        "case": FLOOD_CASE,
        "preferences": PREFERENCES,
        "event": {"type": "route_refused", "route": "birth_record_express"},
    },
}


def _replan(summary: str, event: dict[str, Any], case: dict[str, Any] = FLOOD_CASE) -> dict:
    return {
        "summary": summary,
        "value": {"case": case, "preferences": PREFERENCES, "event": event},
    }


EVENT_EXAMPLES = {
    "refusal_without_another_way": _replan(
        "A refusal that blocks most goals",
        {"type": "route_refused", "route": "citizen_card_interview"},
    ),
    "item_found": _replan(
        "New evidence unlocks the blocked goals",
        {"type": "item_found", "item": "EX_NEIGHBOUR_STATEMENT"},
        AFTER_REFUSAL,
    ),
    "item_recovered": _replan(
        "A document was recovered",
        {
            "type": "item_recovered",
            "item": "EX_LOSS_REPORT",
            "route": "loss_report_online",
            "paid_paise": 0,
            "visits": 0,
            "days": 1,
        },
    ),
    "application_started": _replan(
        "An application was handed in. Its document is not available yet",
        {
            "type": "application_started",
            "route": "loss_report_online",
            "started_on": "2026-01-05",
            "fee_paid": True,
            "time_left": "unknown",
        },
    ),
    "fact_corrected": _replan(
        "An answer was wrong", {"type": "fact_corrected", "fact": "EX_AGE_YEARS", "value": 17}
    ),
    "goals_changed": _replan(
        "Other goals", {"type": "goals_changed", "goals": ["EX_TRAVEL_PERMIT"]}
    ),
    "preferences_changed": _replan(
        "Another preference",
        {"type": "preferences_changed", "preferences": {"objective": "cheapest"}},
    ),
}


def request_examples(name: str) -> dict[str, Any]:
    summary = "Synthetic flood scenario"
    if name == "replan":
        summary = "A refusal with another way"
    return {"flood": {"summary": summary, "value": REQUESTS[name]}}


def response_example(name: str) -> Any:
    if not EXAMPLES_FILE.exists():  # Only while the file is being created.
        return {}
    return json.loads(EXAMPLES_FILE.read_text(encoding="utf-8"))[name]
