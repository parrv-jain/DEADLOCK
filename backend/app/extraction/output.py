"""The form the model fills in. IDs stay plain text here, because they are not trusted yet."""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.engine.objectives import Objective
from app.schemas.extraction import IncidentType, Language
from app.schemas.responses import Catalogue

MAX_FINDINGS = 80
NOT_STATED = "not_stated"


class ItemStatus(StrEnum):
    HAVE = "have"
    LOST = "lost"
    DO_NOT_HAVE = "do_not_have"
    UNSURE = "unsure"


class Place(StrEnum):
    DELHI = "delhi"
    ELSEWHERE_IN_INDIA = "elsewhere_in_india"
    OUTSIDE_INDIA = "outside_india"


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ItemFinding(_Output):
    id: str
    status: ItemStatus
    quote: str


class AnswerFinding(_Output):
    id: str
    answer: str  # yes, no, unsure or a whole number.
    quote: str


class GoalFinding(_Output):
    id: str
    quote: str


class UnclearFinding(_Output):
    possible_ids: list[str]
    quote: str


class ChoiceFinding(_Output):
    value: str
    quote: str


Findings = Field(max_length=MAX_FINDINGS)


class ModelOutput(_Output):
    language: Language
    incident: ChoiceFinding
    place: ChoiceFinding
    preference: ChoiceFinding
    items: Annotated[list[ItemFinding], Findings]
    # Not asked for when a dataset has no questions or goals.
    answers: Annotated[list[AnswerFinding], Findings] = []
    goals: Annotated[list[GoalFinding], Findings] = []
    unclear: Annotated[list[UnclearFinding], Findings]
    not_listed: Annotated[list[str], Findings]


def output_schema(catalogue: Catalogue) -> dict[str, Any]:
    """JSON Schema with exactly the IDs of one dataset, so no other ID can be answered."""
    things = [item.id for item in [*catalogue.documents, *catalogue.evidence]]
    questions = [item.id for item in catalogue.questions]
    quote = {"type": "string", "description": "Exact words from the text"}

    def text(values: list[str]) -> dict[str, Any]:
        return {"type": "string", "enum": values}

    def record(**fields: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": fields,
            "required": list(fields),
            "additionalProperties": False,
        }

    def many(entry: dict[str, Any]) -> dict[str, Any]:
        return {"type": "array", "items": entry}

    def choice(values: type[StrEnum]) -> dict[str, Any]:
        return record(value=text([*values, NOT_STATED]), quote=quote)

    # An empty list of values is not a valid schema, so lists without IDs are left out.
    answers = many(record(id=text(questions), answer={"type": "string"}, quote=quote))
    goals = many(record(id=text(catalogue.goals), quote=quote))
    fields = {
        "language": text(list(Language)),
        "incident": choice(IncidentType),
        "place": choice(Place),
        "preference": choice(Objective),
        "items": many(record(id=text(things), status=text(list(ItemStatus)), quote=quote)),
        "unclear": many(record(possible_ids=many(text([*things, *questions])), quote=quote)),
        "not_listed": many(quote),
    }
    if questions:
        fields["answers"] = answers
    if catalogue.goals:
        fields["goals"] = goals
    return record(**fields)
