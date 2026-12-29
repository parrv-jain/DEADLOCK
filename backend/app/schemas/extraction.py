"""Reading a description. Everything returned is a suggestion that the user still has to confirm."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.engine.case import Mode
from app.engine.objectives import Objective
from app.rules.models import AnswerType, DocumentForm, ItemKind, Jurisdiction
from app.schemas.case import CaseState, RequestModel


class Language(StrEnum):
    ENGLISH = "en"
    HINDI = "hi"
    HINGLISH = "hinglish"
    OTHER = "other"


class IncidentType(StrEnum):
    FLOOD = "flood"
    FIRE = "fire"
    THEFT = "theft"
    OTHER = "other"


class AiStatus(BaseModel):
    """Whether a description can be read right now. Never says why in technical terms."""

    enabled: bool = Field(description="False if the operator switched AI help off.")
    configured: bool
    available: bool = Field(description="Offer the description only if this is true.")
    real_cases: bool = Field(
        description="False: only demonstrations may be described, with invented stories."
    )
    manual_entry: Literal[True] = True  # Always possible.
    provider: str = Field(description="Who receives the description. Show it to the user.")
    max_description_characters: int
    languages: list[Language] = Field(description="Languages that were tested.")


class ExtractRequest(RequestModel):
    description: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000),
        Field(description="Plain text. The server may set a lower limit, see `/ai/status`."),
    ]
    case: CaseState = Field(
        description="What the user has confirmed so far. It stays on this server, is compared with "
        "the description, and is never changed."
    )


class ItemMention(StrEnum):
    HAVE = "have"
    LOST = "lost"
    DO_NOT_HAVE = "do_not_have"


class GoalBasis(StrEnum):
    STATED = "stated"  # The user asked for it.
    LOST = "lost"  # The user only said that it was lost.


class ItemSuggestion(BaseModel):
    id: str
    name: str
    kind: ItemKind
    form: DocumentForm | None
    status: ItemMention
    excerpt: str  # The user's own words, without anything that was removed.
    already_confirmed: bool


class FactSuggestion(BaseModel):
    id: str
    question: str
    answer: AnswerType
    value: bool | int
    excerpt: str
    already_confirmed: bool


class GoalSuggestion(BaseModel):
    id: str
    name: str
    basis: GoalBasis
    excerpt: str
    already_confirmed: bool


class IncidentSuggestion(BaseModel):
    value: IncidentType
    excerpt: str


class JurisdictionSuggestion(BaseModel):
    value: Jurisdiction
    excerpt: str


class PreferenceSuggestion(BaseModel):
    value: Objective
    excerpt: str


class ClarificationQuestion(BaseModel):
    """An open question from the catalogue. The answer goes into `case.facts`."""

    id: str
    question: str
    question_translated: str | None  # In the language of the description, if there is one.
    description: str | None
    answer: AnswerType
    for_goals: list[str] = Field(
        description="Names of chosen goals that directly depend on the answer. These come first."
    )


class AmbiguityReason(StrEnum):
    UNCLEAR = "unclear"  # The words can mean several things.
    UNSURE = "unsure"  # The user does not know.
    NO_EXCERPT = "no_excerpt"  # The model named something that the text does not contain.
    NUMBER_DIFFERS = "number_differs"


class Ambiguity(BaseModel):
    """Not used as an answer. The user decides."""

    reason: AmbiguityReason
    message: str
    excerpt: str | None
    items: list[str]
    facts: list[str]


class ContradictionReason(StrEnum):
    SAID_BOTH = "said_both"
    DIFFERS_FROM_CONFIRMED = "differs_from_confirmed"
    GOAL_ALREADY_HELD = "goal_already_held"
    DOES_NOT_FIT = "does_not_fit"  # Two answers that cannot both be true.


class Contradiction(BaseModel):
    """Left out of the suggestions until the user has chosen. For an item, true means having it."""

    subject: Literal["item", "fact"]
    id: str
    name: str
    reason: ContradictionReason
    message: str
    excerpts: list[str]
    confirmed: bool | int | None
    stated: bool | int | None


class ExtractionWarningCode(StrEnum):
    REMOVED_BEFORE_SENDING = "removed_before_sending"
    LANGUAGE_NOT_TESTED = "language_not_tested"
    NOTHING_FOUND = "nothing_found"
    NOT_COVERED = "not_covered"
    NO_ROUTE = "no_route"
    OUTSIDE_COVERAGE = "outside_coverage"
    LEFT_OUT = "left_out"


class ExtractionWarning(BaseModel):
    code: ExtractionWarningCode
    message: str


class ExtractResponse(BaseModel):
    """Suggestions only. Nothing here was stored, planned with, or added to the case."""

    mode: Mode
    scenario_id: str | None
    language: Language
    incident: IncidentSuggestion | None
    jurisdiction: JurisdictionSuggestion | None
    preference: PreferenceSuggestion | None
    items: list[ItemSuggestion]
    facts: list[FactSuggestion]
    goals: list[GoalSuggestion]
    questions: list[ClarificationQuestion]
    ambiguities: list[Ambiguity]
    contradictions: list[Contradiction]
    warnings: list[ExtractionWarning]
