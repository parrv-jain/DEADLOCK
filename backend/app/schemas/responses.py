"""What the API returns. Engine results are passed on unchanged."""

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, HttpUrl

from app.engine.case import Mode
from app.engine.compare import PlanChanges
from app.engine.deadlock import UnlockOptions
from app.engine.objectives import Objective
from app.engine.plan_results import Outcome, Plan, PlanResult
from app.engine.results import Analysis, BlockReason
from app.engine.view import GraphView
from app.rules.models import (
    AnswerType,
    ApplicationPage,
    ApplyBy,
    Basis,
    Dataset,
    DocumentForm,
    Duration,
    EligibilityCondition,
    Fee,
    ItemKind,
    Jurisdiction,
    RequirementGroup,
    RuleStatus,
    Source,
    Visits,
)
from app.schemas.case import (
    ApplicationResult,
    CaseState,
    Preferences,
    ReplanEvent,
    TimeLeft,
)
from app.schemas.checklist import Checklist
from app.schemas.extraction import IncidentType

# Errors


ErrorCode = Literal[
    "bad_request",
    "invalid_request",
    "invalid_case",
    "unknown_scenario",
    "not_found",
    "method_not_allowed",
    "request_too_large",
    "request_too_slow",
    "too_many_requests",
    "busy",
    "ai_not_available",
    "ai_demonstration_only",
    "ai_unavailable",
    "ai_timeout",
    "ai_rate_limited",
    "ai_quota_reached",
    "ai_refused",
    "ai_invalid_answer",
    "origin_not_allowed",
    "no_saved_cases",
    "saved_case_not_found",
    "saved_plan_not_found",
    "saved_case_changed",
    "saved_plan_outdated",
    "too_many_saved_cases",
    "request_reused",
    "storage_unavailable",
    "storage_failed",
    "saved_case_unreadable",
    "internal_error",
]


class ErrorDetail(BaseModel):
    field: str | None
    message: str


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    details: list[ErrorDetail]


class ErrorResponse(BaseModel):
    error: ErrorBody


# Catalogue


class RuleCounts(BaseModel):
    total: int
    verified: int
    draft: int
    review_ready: int
    stale: int
    rejected: int  # Not included in `total`.


class ApiHealth(BaseModel):
    status: Literal["ok"]
    version: str
    official_rules: RuleCounts
    scenarios: int


class CatalogueItem(BaseModel):
    id: str
    name: str
    description: str | None
    kind: ItemKind
    form: DocumentForm | None
    answer: AnswerType | None  # Only for questions.
    is_goal: bool  # Whether it can be chosen as a recovery goal.
    verified_routes: int
    unverified_routes: int


class Catalogue(BaseModel):
    mode: Mode
    dataset: Dataset
    scenario_id: str | None
    as_of: date
    notice: str
    documents: list[CatalogueItem]
    evidence: list[CatalogueItem]
    questions: list[CatalogueItem]
    benefits: list[CatalogueItem]
    goals: list[str]  # IDs of every item with `is_goal`.
    jurisdictions: list[Jurisdiction]
    objectives: list[Objective]


class RuleInfo(BaseModel):
    id: str
    title: str
    obtains: str
    obtains_name: str
    jurisdiction: Jurisdiction
    office: str
    apply_by: list[ApplyBy]
    application_url: HttpUrl | None
    application_page: ApplicationPage | None  # What is found there. Never assume a form.
    status: RuleStatus
    status_reason: str | None  # Only for a rejected route.
    usable_in_plans: bool
    verified_on: date | None  # The oldest check among its sources.
    eligibility: list[EligibilityCondition]
    requires: list[RequirementGroup]
    one_item_per_group: bool
    fee: Fee | None  # null = unknown, never free.
    duration: Duration | None
    visits: Visits | None
    instructions: list[str]
    limitations: list[str]
    conflicts: list[str]  # Where official sources disagree.
    review_notes: list[str]  # What a reviewer should confirm.
    open_questions: list[str]
    sources: list[Source]


class RuleList(BaseModel):
    mode: Mode
    dataset: Dataset
    scenario_id: str | None
    as_of: date
    notice: str
    counts: RuleCounts
    rules: list[RuleInfo]
    rejected: list[RuleInfo]  # Looked into and ruled out. Never offered, not even as a lead.


class ScenarioSummary(BaseModel):
    id: str
    title: str
    description: str
    held: list[str]
    goals: list[str]


class ScenarioList(BaseModel):
    dataset: Literal[Dataset.SYNTHETIC]
    notice: str
    scenarios: list[ScenarioSummary]


class ExampleCaseInfo(BaseModel):
    id: str
    title: str
    description: str
    incident: IncidentType
    case: CaseState  # Uses the real rules. Ready for /analyse, /plan and /replan.
    preferences: Preferences


class ExampleCaseList(BaseModel):
    """Invented people under the real rules. Not demonstrations, whose rules are invented too."""

    notice: str
    examples: list[ExampleCaseInfo]


class SuggestedEvent(BaseModel):
    label: str
    event: ReplanEvent


class ScenarioDetail(ScenarioSummary):
    case: CaseState  # Ready to send to /analyse, /plan and /replan.
    preferences: Preferences
    suggested_events: list[SuggestedEvent]
    catalogue: Catalogue
    rules: list[RuleInfo]


# Analysis and plans


class AnalyseResponse(BaseModel):
    case: CaseState
    analysis: Analysis
    graph: GraphView


class OnHoldItem(BaseModel):
    item: str
    name: str
    reason: BlockReason
    explanation: str
    deadlocks: tuple[str, ...]
    unverified_leads: tuple[str, ...]
    unlock_options: UnlockOptions | None


class Board(BaseModel):
    """The dashboard columns. Route IDs refer to `result.plan.steps`."""

    do_now: list[str]
    do_next: list[str]
    in_progress: list[str] = []
    on_hold: list[OnHoldItem]


class ValueBasis(StrEnum):
    REPORTED = "reported"
    FROM_RULE = "from_rule"
    UNKNOWN = "unknown"


class PastValue(BaseModel):
    value: int | None
    basis: ValueBasis


class PastApplicationSummary(BaseModel):
    route: str
    title: str
    obtains: str
    result: ApplicationResult
    paid_paise: PastValue
    visits: PastValue
    days: PastValue


class HistorySummary(BaseModel):
    """Work already done. Separate from every total in the plan."""

    applications: list[PastApplicationSummary]
    paid_paise: int  # Known values only. See `has_unknown_values`.
    visits: int
    processing_days: int  # All durations added up, not the time that passed.
    has_unknown_values: bool
    includes_rule_values: bool


class ProgressSummary(BaseModel):
    """An application in progress. Its document is not available, whatever the forecast says."""

    route: str
    title: str
    office: str
    obtains: str
    started_on: date
    reported_on: date
    days_so_far: int
    time_left: TimeLeft  # What the forecast rests on.
    days_left: int | None  # None: unknown, also once the expected day has passed.
    expected_on: date | None  # A forecast, never a promise.
    is_overdue: bool
    usual_days: int | None  # What the rule says about a whole application.
    usual_days_basis: Basis | None
    fee_paid: bool
    paid_paise: int | None  # None: paid, but the amount is not certain.
    fee_left_paise: int | None
    visits_done: int
    visits_left: int | None
    relied_on: bool  # Whether the plan waits for it.
    note: str | None  # Why not, if it does not.


class PlanResponse(BaseModel):
    """The last three have defaults, because older saved plans do not contain them."""

    case: CaseState
    preferences: Preferences
    result: PlanResult
    board: Board
    graph: GraphView
    history: HistorySummary
    progress: list[ProgressSummary] = []
    checklist: Checklist | None = None
    counted_from: date | None = None  # The calendar day that is day 0 of the plan.


class PreviousPlan(BaseModel):
    outcome: Outcome
    headline: str
    plan: Plan | None


class ReplanResponse(PlanResponse):
    """`case` and `preferences` include the event. Send them with the next request."""

    event: ReplanEvent
    previous: PreviousPlan
    changes: PlanChanges
