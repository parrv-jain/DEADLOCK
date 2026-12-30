"""Recovery plans as plain frozen dataclasses, ready for FastAPI and the frontend."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.engine.case import Mode
from app.engine.objectives import BalanceScale, Objective, Totals
from app.engine.optimizer import SolverReport
from app.engine.results import Analysis
from app.rules.models import Basis, Dataset, RuleStatus, Source


class Outcome(StrEnum):
    COMPLETE = "complete"  # The plan reaches every goal.
    PARTIAL = "partial"  # The plan reaches some goals. The others are blocked.
    BLOCKED = "blocked"  # No goal can be reached.
    NOTHING_TO_DO = "nothing_to_do"  # Every goal is already held.
    TIME_LIMIT = "time_limit"  # Goals can be reached, but no plan was found in time.
    FAILED = "failed"  # An internal check failed, so no plan is shown.


class Bucket(StrEnum):
    IN_PROGRESS = "in_progress"  # Handed in. Wait for the result.
    DO_NOW = "do_now"
    DO_NEXT = "do_next"


@dataclass(frozen=True)
class Use:
    purpose: str | None
    items: tuple[str, ...]


@dataclass(frozen=True)
class StepProgress:
    """What lies behind an application under way. The step itself counts only what is left."""

    days_left: int | None  # None: unknown. The step then counts 0 days, the least possible.
    fee_paid: bool
    visits_done: int


@dataclass(frozen=True)
class PlanStep:
    number: int
    route: str
    title: str
    office: str
    obtains: str
    bucket: Bucket
    start_day: int  # Day 0 is the day the plan begins.
    # 1 for what can be done first on that day, 2 for what waits for a step 1 of the same day, and
    # so on. Steps with the same day and the same order do not wait for each other.
    order_in_day: int
    finish_day: int  # The same as start_day if the result comes at once.
    # 0 only if is_immediate, or for an application under way that is due today or open-ended.
    duration_days: int
    duration_basis: Basis
    is_immediate: bool  # The source says that the result comes at once: on the same day.
    fee_paise: int
    fee_lowest_paise: int | None  # Set if the fee varies. `fee_paise` is then the highest.
    fee_basis: Basis
    visits: int
    visits_basis: Basis
    uses: tuple[Use, ...]  # What to hand over, one entry per requirement.
    after: tuple[str, ...]  # Routes in this plan that must finish first.
    is_goal: bool
    instructions: tuple[str, ...]
    limitations: tuple[str, ...]
    sources: tuple[Source, ...]
    rule_status: RuleStatus
    explanation: str
    # The last two have defaults, because plans saved before they existed must stay readable.
    progress: StepProgress | None = None  # Only for an application under way.
    dates_open: bool = False  # Waits for an unknown time, so its days are the earliest possible.


@dataclass(frozen=True)
class Stage:
    """Actions that can begin at the same time, independently of each other.

    One day has several stages if results of that day are used on the same day.
    """

    start_day: int
    order_in_day: int
    routes: tuple[str, ...]


@dataclass(frozen=True)
class Plan:
    objective: Objective
    best_for: tuple[Objective, ...]  # Only objectives for which this is proven.
    is_complete: bool  # False if some goal is blocked. Never present it as a full solution.
    goals: tuple[str, ...]  # The goals this plan obtains.
    steps: tuple[PlanStep, ...]
    stages: tuple[Stage, ...]
    totals: Totals
    processing_days: int  # All durations added up. More than elapsed_days when work overlaps.
    estimated: tuple[str, ...]  # Totals that include at least one estimate or fee range.
    solver: SolverReport
    summary: str
    trade_off: str | None  # For an alternative: how it differs from the main plan.
    # Applications under way for an unknown time. If there are any, `elapsed_days` is a minimum.
    open_ended: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlanResult:
    outcome: Outcome
    headline: str
    objective: Objective
    mode: Mode
    dataset: Dataset
    as_of: date
    held: tuple[str, ...]
    goals: tuple[str, ...]
    goals_already_held: tuple[str, ...]
    goals_blocked: tuple[str, ...]  # Reasons and ways to unlock are in `analysis.goals`.
    plan: Plan | None
    alternatives: tuple[Plan, ...]
    solver_runs: tuple[tuple[Objective, SolverReport], ...]
    balance: BalanceScale | None
    assumptions: tuple[str, ...]
    notices: tuple[str, ...]
    problems: tuple[str, ...]  # Why a plan was rejected. Empty unless something went wrong.
    analysis: Analysis
