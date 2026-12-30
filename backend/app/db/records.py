"""What the rest of the app sees of stored data. Independent of tables and of the API."""

from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

from app.engine.case import Mode
from app.engine.compare import PlanChanges
from app.engine.objectives import Objective, Totals
from app.engine.plan_results import Outcome
from app.schemas.case import CaseState, Preferences, ReplanEvent
from app.schemas.extraction import IncidentType
from app.schemas.responses import PlanResponse


@dataclass(frozen=True)
class SessionInfo:
    id: UUID
    mode: Mode
    scenario_id: str | None
    incident: IncidentType | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class NewSession:
    session: SessionInfo
    # Opens every session of this browser. Only its hash is stored, so it cannot be recovered.
    # It may go only into the cookie. Never log it.
    access_key: str = field(repr=False)


@dataclass(frozen=True)
class CaseRevision:
    number: int
    case: CaseState
    preferences: Preferences
    created_at: datetime


@dataclass(frozen=True)
class RuleBasis:
    """The rules a plan was made with, and the day they were judged on."""

    catalogue_hash: str
    as_of: date
    max_age_days: int


@dataclass(frozen=True)
class SavedPlan:
    id: UUID
    version: int
    case_revision: int
    basis: RuleBasis
    response: PlanResponse
    created_at: datetime


@dataclass(frozen=True)
class ActionSummary:
    route: str
    obtains: str
    start_day: int
    order_in_day: int
    duration_days: int


@dataclass(frozen=True)
class OptionSummary:
    objective: Objective
    is_complete: bool
    totals: Totals
    actions: tuple[ActionSummary, ...]


@dataclass(frozen=True)
class PlanSummary:
    id: UUID
    version: int
    case_revision: int
    basis: RuleBasis
    outcome: Outcome
    headline: str
    goals_planned: tuple[str, ...]
    goals_blocked: tuple[str, ...]
    open_ended: tuple[str, ...]  # Routes whose remaining time nobody knows.
    options: tuple[OptionSummary, ...]  # The recommended plan first, then the alternatives.
    created_at: datetime


@dataclass(frozen=True)
class SessionSummary:
    session: SessionInfo
    revision: CaseRevision  # The current one.
    plan: PlanSummary | None  # The newest one.


@dataclass(frozen=True)
class SavedEvent:
    previous_version: int
    resulting_version: int
    event: ReplanEvent
    changes: PlanChanges
    created_at: datetime


@dataclass(frozen=True)
class SessionHistory:
    session: SessionInfo
    revisions: tuple[CaseRevision, ...]
    plans: tuple[PlanSummary, ...]
    events: tuple[SavedEvent, ...]
