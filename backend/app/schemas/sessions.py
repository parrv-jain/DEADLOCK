"""Saved cases over HTTP. The access key never appears in a body, only in the cookie."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from app.engine.case import Mode
from app.engine.compare import PlanChanges
from app.engine.objectives import Totals
from app.engine.plan_results import Outcome
from app.schemas.case import CaseState, Preferences, ReplanEvent, RequestModel
from app.schemas.extraction import IncidentType
from app.schemas.responses import PlanResponse, PreviousPlan

Number = Annotated[int, Field(strict=True, ge=1)]
RequestId = Annotated[
    UUID, Field(description="A new random UUID. Repeat it only when sending the same thing again.")
]

# Requests


class SaveCaseRequest(RequestModel):
    case: CaseState
    preferences: Preferences
    incident: IncidentType | None = None
    request_id: RequestId


class UpdateCaseRequest(RequestModel):
    case: CaseState = Field(
        description="Complete. `history` and `in_progress` change only through events."
    )
    preferences: Preferences
    incident: IncidentType | None = None
    based_on: Number = Field(description="The `revision` that the user edited.")


class RecordEventRequest(RequestModel):
    event: ReplanEvent
    based_on: Number = Field(description="The `plan.version` that the user was looking at.")
    request_id: RequestId


# Replies


class SavedPlanCheck(BaseModel):
    """Whether a saved plan may still be followed. Only if `is_current`."""

    is_current: bool
    case_changed: bool  # It was made for other answers.
    rules_changed: bool  # The rules read differently now, or are gone.
    verifications_changed: bool  # The same rules, but others count as verified today.
    changed_routes: tuple[str, ...]  # Steps of this plan whose rule reads differently now.
    unusable_routes: tuple[str, ...]  # Steps of this plan whose rule may not be used any more.


class SavedPlanInfo(BaseModel):
    version: int
    created_at: datetime
    rules_version: str  # The start of a hash. Equal rules have the same one.
    response: PlanResponse
    check: SavedPlanCheck


class SavedCase(BaseModel):
    id: UUID
    mode: Mode
    scenario_id: str | None
    scenario_title: str | None
    incident: IncidentType | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
    revision: int
    case: CaseState
    preferences: Preferences
    plan: SavedPlanInfo | None  # The newest one. Null only if none has been made yet.


class RecordedEvent(BaseModel):
    """The case after the event, and how the plan changed."""

    saved: SavedCase
    event: ReplanEvent
    previous: PreviousPlan
    changes: PlanChanges


class GoalState(StrEnum):
    RECOVERED = "recovered"
    PLANNED = "planned"
    ON_HOLD = "on_hold"
    OPEN = "open"  # Nothing can be said until there is a current plan.


class GoalProgress(BaseModel):
    item: str
    name: str
    state: GoalState


class CaseStatus(StrEnum):
    RECOVERED = "recovered"  # Every goal is held.
    UNDER_WAY = "under_way"  # A current plan reaches every goal.
    PARTLY_ON_HOLD = "partly_on_hold"
    ON_HOLD = "on_hold"
    NEEDS_PLAN = "needs_plan"  # The newest plan is out of date or unfinished.


class SavedCaseSummary(BaseModel):
    id: UUID
    mode: Mode
    scenario_title: str | None
    incident: IncidentType | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
    status: CaseStatus
    goals: list[GoalProgress]
    applications_done: int
    applications_in_progress: int
    steps_left: int | None  # Null without a current plan.
    days_left: int | None
    days_are_minimum: bool  # An application in progress has no known end.


class SavedCaseList(BaseModel):
    """Only the cases of the browser that asks."""

    retention_days: int  # Days without use until a case is deleted.
    most_cases: int
    cases: list[SavedCaseSummary]


class PlanCause(StrEnum):
    FIRST = "first"
    EVENT = "event"
    CASE_EDITED = "case_edited"
    PLANNED_AGAIN = "planned_again"  # The same case under newer rules, or after a time limit.


class HistoryEntry(BaseModel):
    version: int
    created_at: datetime
    cause: PlanCause
    event: ReplanEvent | None
    outcome: Outcome
    headline: str
    totals: Totals | None
    days_are_minimum: bool
    steps: int
    goals_planned: list[str]
    goals_blocked: list[str]
    changes: PlanChanges | None  # Compared with the version before. Null for the first.
    as_of: date
    rules_version: str
    rules_changed: bool  # Compared with the version before.
    is_newest: bool


class SavedHistory(BaseModel):
    entries: list[HistoryEntry]  # The newest first.
    names: dict[str, str]  # Of the items and routes in the entries.


class PlanComparison(BaseModel):
    """From an older plan to the newest one."""

    previous: PreviousPlan
    changes: PlanChanges


class HistoricalPlan(BaseModel):
    """One version from the history. `plan.check.is_current` says whether it may be followed."""

    plan: SavedPlanInfo
    is_newest: bool
    comparison: PlanComparison | None  # Null for the newest version.
