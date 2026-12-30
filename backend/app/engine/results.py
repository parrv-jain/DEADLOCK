"""What the engine returns. Plain frozen dataclasses, which FastAPI can serialise as they are."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import TypeAdapter

from app.engine.case import Mode
from app.engine.deadlock import UnlockOptions
from app.engine.eligibility import Answer, Exclusion
from app.rules.models import Dataset, ItemKind, RuleStatus


class ItemStatus(StrEnum):
    HELD = "held"
    IN_PROGRESS = "in_progress"  # Applied for, but not there yet. Satisfies nothing.
    RECOVERABLE_NOW = "recoverable_now"
    RECOVERABLE_LATER = "recoverable_later"
    BLOCKED = "blocked"


class BlockReason(StrEnum):
    """Why an item is out of reach. Kept apart because each calls for a different next step."""

    CIRCULAR = "circular"  # Behind a deadlock: supplying every other missing thing is not enough.
    MISSING_PREREQUISITE = "missing_prerequisite"  # Needs something the person does not have.
    ELIGIBILITY_UNKNOWN = "eligibility_unknown"  # A question must be answered first.
    NO_VERIFIED_ROUTE = "no_verified_route"  # Only unverified routes: a gap in our data.
    NO_KNOWN_ROUTE = "no_known_route"  # No rule at all: a gap in our data.
    ROUTE_REFUSED = "route_refused"
    NOT_ELIGIBLE = "not_eligible"


class RouteStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    READY = "ready"
    LATER = "later"
    BLOCKED = "blocked"
    EXCLUDED = "excluded"
    NOT_NEEDED = "not_needed"  # The person already has what it gives.
    NEEDS_OWN_RESULT = "needs_own_result"  # Only usable after getting its result another way.
    OTHER_IN_PROGRESS = "other_in_progress"  # Another application for the same item is under way.


class CycleStatus(StrEnum):
    ESCAPED = "escaped"  # Every member can be reached, so the loop does no harm.
    DEADLOCK = "deadlock"
    BLOCKED = "blocked"  # Out of reach, but something outside the loop would open it.


class GoalStatus(StrEnum):
    HELD = "held"
    ACHIEVABLE = "achievable"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ItemResult:
    id: str
    name: str
    kind: ItemKind
    status: ItemStatus
    round: int | None  # 0 = held, 1 = obtainable first, ... None = blocked.
    routes: tuple[str, ...]  # Every route that works. More than one means a choice.
    unverified_leads: tuple[str, ...]  # Never part of a guaranteed plan.
    reason: BlockReason | None
    root_causes: tuple[str, ...]  # Blocked items with no usable route, where the trail ends.
    deadlocks: tuple[str, ...]  # Deadlocks that this item is in or waits for.
    explanation: str


@dataclass(frozen=True)
class ConditionResult:
    fact: str
    description: str
    answer: Answer


@dataclass(frozen=True)
class GroupResult:
    purpose: str | None
    options: tuple[str, ...]
    at_least: int
    available: tuple[str, ...]  # Held or recoverable.
    met: bool


@dataclass(frozen=True)
class RouteResult:
    id: str
    title: str
    office: str
    obtains: str
    rule_status: RuleStatus
    status: RouteStatus
    round: int | None
    excluded_because: Exclusion | None
    conditions: tuple[ConditionResult, ...]
    groups: tuple[GroupResult, ...]
    one_item_per_group: bool
    missing: tuple[str, ...]


@dataclass(frozen=True)
class CycleResult:
    id: str
    items: tuple[str, ...]
    routes: tuple[str, ...]
    example: tuple[str, ...]
    status: CycleStatus
    held_members: tuple[str, ...]
    escape_routes: tuple[str, ...]  # Routes into the loop that need nothing from the loop.
    explanation: str


@dataclass(frozen=True)
class DeadlockResult:
    id: str
    items: tuple[str, ...]
    routes: tuple[str, ...]
    example: tuple[str, ...]
    possible_escapes: tuple[str, ...]  # Would open it, but unverified or eligibility unknown.
    explanation: str


@dataclass(frozen=True)
class GoalResult:
    item: str
    status: GoalStatus
    routes: tuple[str, ...]
    reason: BlockReason | None
    unlock_options: UnlockOptions | None  # Only for a blocked goal.
    explanation: str


@dataclass(frozen=True)
class Analysis:
    mode: Mode
    dataset: Dataset
    as_of: date
    all_goals_achievable: bool | None  # None if no goal was given.
    held: tuple[str, ...]
    ready_routes: tuple[str, ...]
    recoverable: tuple[str, ...]  # In the order they become available.
    unreachable: tuple[str, ...]
    unanswered_facts: tuple[str, ...]  # Questions that decide whether some route applies.
    goals: tuple[GoalResult, ...]
    items: tuple[ItemResult, ...]
    routes: tuple[RouteResult, ...]
    cycles: tuple[CycleResult, ...]
    deadlocks: tuple[DeadlockResult, ...]
    notices: tuple[str, ...]


def to_json_dict(result: Any) -> dict[str, Any]:
    """JSON-ready form of any result dataclass."""
    return TypeAdapter(type(result)).dump_python(result, mode="json")
