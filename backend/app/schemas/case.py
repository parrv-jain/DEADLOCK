"""What a client sends. The API keeps nothing, so every request carries the whole case."""

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

from app.engine.case import Mode
from app.engine.objectives import Objective
from app.rules.models import Jurisdiction

MAX_ENTRIES = 200
ItemId = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]*$", max_length=64)]
RouteId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
ScenarioId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
# Large enough for an age or a count, too small for any ID number.
NumberAnswer = Annotated[int, Field(strict=True, ge=0, le=999)]
FactAnswer = StrictBool | NumberAnswer
# Below 1 crore rupees: enough for any fee, and too short for an Aadhaar or phone number.
Paise = Annotated[int, Field(strict=True, ge=0, le=999_999_999)]
Count = Annotated[int, Field(strict=True, ge=0, le=10_000)]


def _sorted_set(values: list[str]) -> list[str]:
    return sorted(set(values))


ItemIds = Annotated[list[ItemId], Field(max_length=MAX_ENTRIES), AfterValidator(_sorted_set)]
RouteIds = Annotated[list[RouteId], Field(max_length=MAX_ENTRIES), AfterValidator(_sorted_set)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Old enough for any application that is still open.
ReportedDate = Annotated[date, Field(ge=date(2000, 1, 1))]


class ApplicationResult(StrEnum):
    RECOVERED = "recovered"
    REFUSED = "refused"
    STOPPED = "stopped"  # Given up by the person. The route can be started again.


class PastApplication(RequestModel):
    """Finished work. Its cost never counts towards the remaining plan."""

    route: RouteId
    result: ApplicationResult
    paid_paise: Paise | None = Field(default=None, description="What was really paid, if known.")
    visits: Count | None = None
    days: Count | None = None


class TimeLeft(StrEnum):
    FROM_RULE = "from_rule"  # Nobody said anything, so the usual time counts from the start.
    REPORTED = "reported"  # The person was told, or knows, how many days are left.
    UNKNOWN = "unknown"  # Nobody can say. Never replaced by a number.


class ProgressReport(RequestModel):
    """How an application stands. No reference number, no name and no notes: none are needed."""

    started_on: ReportedDate = Field(description="The day it was handed in.")
    fee_paid: bool = Field(default=False, strict=True)
    paid_paise: Paise | None = Field(
        default=None, description="What was really paid so far. Only if `fee_paid`."
    )
    visits_done: Count = Field(default=0, description="Office visits already made for it.")
    time_left: TimeLeft = TimeLeft.FROM_RULE
    days_left: Count | None = Field(
        default=None, description="Only for `reported`: days left on the day of the report."
    )

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.paid_paise is not None and not self.fee_paid:
            raise ValueError("paid_paise needs fee_paid")
        if (self.days_left is not None) != (self.time_left is TimeLeft.REPORTED):
            raise ValueError("days_left belongs to time_left 'reported', which must have it")
        return self


class ApplicationInProgress(ProgressReport):
    """Handed in and without a result. Its document is not in `held` until the person has it."""

    route: RouteId
    reported_on: ReportedDate = Field(description="The day of the newest report.")


class CaseState(RequestModel):
    """Everything confirmed by the user. Never put an ID number in any field."""

    mode: Mode = Field(description="`demo` uses one synthetic scenario, `verified` the real rules.")
    scenario_id: ScenarioId | None = Field(
        default=None, description="Required in demo mode, not allowed in verified mode."
    )
    jurisdiction: Jurisdiction = Field(
        default=Jurisdiction.DELHI, description="`national` means outside Delhi."
    )
    held: ItemIds = Field(default=[], description="Documents and evidence the person has.")
    facts: dict[ItemId, FactAnswer] = Field(
        default={},
        max_length=MAX_ENTRIES,
        description="Confirmed answers. Leave unanswered questions out.",
    )
    goals: ItemIds = Field(default=[], description="What the person wants to recover.")
    refused_routes: RouteIds = Field(default=[], description="Routes an office refused.")
    history: list[PastApplication] = Field(default=[], max_length=MAX_ENTRIES)
    in_progress: list[ApplicationInProgress] = Field(
        default=[],
        max_length=MAX_ENTRIES,
        description="Applications without a result yet. Changes only through events.",
    )

    @model_validator(mode="after")
    def _one_dataset(self) -> Self:
        if self.mode is Mode.DEMO and self.scenario_id is None:
            raise ValueError("demo mode needs a scenario_id")
        if self.mode is Mode.VERIFIED and self.scenario_id is not None:
            raise ValueError("verified mode uses the real rules, so leave scenario_id out")
        return self


class BalanceWeights(RequestModel):
    """How much each measure counts for the balanced objective. Only proportions matter."""

    time: int = Field(default=1, ge=0, le=100)
    cost: int = Field(default=1, ge=0, le=100)
    visits: int = Field(default=1, ge=0, le=100)

    @model_validator(mode="after")
    def _not_all_zero(self) -> Self:
        if not (self.time or self.cost or self.visits):
            raise ValueError("at least one weight must be above 0")
        return self


class Preferences(RequestModel):
    objective: Objective = Objective.FASTEST
    weights: BalanceWeights = Field(default_factory=BalanceWeights)


# Events


class ApplicationStarted(ProgressReport):
    """An application was handed in. Everything it requires must be held."""

    type: Literal["application_started"]
    route: RouteId


class ProgressUpdated(ProgressReport):
    """The complete new state of an application in progress. It replaces the earlier report."""

    type: Literal["progress_updated"]
    route: RouteId


class ApplicationStopped(RequestModel):
    """The person gave up an application in progress. No refund is assumed."""

    type: Literal["application_stopped"]
    route: RouteId
    by_mistake: bool = Field(
        default=False, strict=True, description="It was never handed in, so nothing is recorded."
    )


class RouteRefused(RequestModel):
    type: Literal["route_refused"]
    route: RouteId
    paid_paise: Paise | None = None
    visits: Count | None = None
    days: Count | None = None


class ItemRecovered(RequestModel):
    """An application succeeded. Unreported values are taken from the rule and marked so."""

    type: Literal["item_recovered"]
    item: ItemId
    route: RouteId | None = Field(default=None, description="The route that was used, if known.")
    paid_paise: Paise | None = None
    visits: Count | None = None
    days: Count | None = None

    @model_validator(mode="after")
    def _values_need_a_route(self) -> Self:
        if self.route is None and (self.paid_paise, self.visits, self.days) != (None, None, None):
            raise ValueError("paid_paise, visits and days need a route")
        return self


class ItemFound(RequestModel):
    """Something turned up without an application: a document that survived, or new evidence."""

    type: Literal["item_found"]
    item: ItemId


class FactCorrected(RequestModel):
    type: Literal["fact_corrected"]
    fact: ItemId
    value: FactAnswer | None = Field(description="`null` withdraws the answer.")


class GoalsChanged(RequestModel):
    type: Literal["goals_changed"]
    goals: ItemIds = Field(min_length=1, description="The complete new list of goals.")


class PreferencesChanged(RequestModel):
    type: Literal["preferences_changed"]
    preferences: Preferences


ReplanEvent = Annotated[
    ApplicationStarted
    | ProgressUpdated
    | ApplicationStopped
    | RouteRefused
    | ItemRecovered
    | ItemFound
    | FactCorrected
    | GoalsChanged
    | PreferencesChanged,
    Field(discriminator="type"),
]


# Requests

TimeLimit = Annotated[
    float,
    Field(gt=0, le=60, description="Solver seconds per plan. The server may use a lower limit."),
]


class AnalyseRequest(RequestModel):
    case: CaseState
    whole_graph: bool = Field(
        default=False, description="Include parts of the graph that no goal depends on."
    )


class PlanRequest(RequestModel):
    case: CaseState
    preferences: Preferences = Field(default_factory=Preferences)
    time_limit_seconds: TimeLimit | None = None


class ReplanRequest(PlanRequest):
    event: ReplanEvent
