"""The personal checklist: a plan as things to do, and what each of them needs.

Days, fees and visits are not repeated here. They are in the plan step of the same route.
"""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, HttpUrl

from app.engine.eligibility import Answer
from app.engine.results import RouteStatus
from app.rules.models import ApplyBy, DocumentForm, ItemKind, RuleStatus


class ActionStatus(StrEnum):
    """`ready` and `upcoming` are worked out from the plan. The others were reported."""

    READY = "ready"  # Not started. Everything it needs is there.
    IN_PROGRESS = "in_progress"
    UPCOMING = "upcoming"  # Not started. Waits for an earlier step.
    COMPLETED = "completed"
    REFUSED = "refused"
    STOPPED = "stopped"


class LinkKind(StrEnum):
    FORM = "form"  # The page where the application is made.
    PORTAL = "portal"  # The start page of the official site. The service is found from there.
    INFORMATION = "information"  # Explains the procedure. Nothing can be handed in there.
    EVIDENCE = "evidence"  # What the rule rests on, for example a charter or a fee list.


class OfficialLink(BaseModel):
    kind: LinkKind
    url: HttpUrl
    title: str
    authority: str | None
    checked_on: date | None  # When a person compared the rule with it.
    is_lead: bool  # Belongs to a rule that is not verified.


class OptionState(StrEnum):
    AVAILABLE = "available"
    IN_PROGRESS = "in_progress"  # Applied for. Not available yet.
    PLANNED = "planned"  # An earlier step of the plan obtains it.
    OBTAINABLE = "obtainable"  # Could be obtained, but the plan does not need it.
    UNANSWERED = "unanswered"  # A question that is still open.
    MISSING = "missing"


class PreparationOption(BaseModel):
    item: str
    name: str
    description: str | None
    kind: ItemKind
    form: DocumentForm | None
    state: OptionState
    step: int | None  # The step of the plan that obtains it.
    chosen: bool  # Whether the plan hands over this one.


class PreparationGroup(BaseModel):
    """At least `at_least` of the options. Any of them will do."""

    purpose: str | None
    at_least: int
    options: list[PreparationOption]
    still_needed: int  # 0 once enough of the options are available.


class PreparationCondition(BaseModel):
    fact: str
    description: str
    answer: Answer


class Preparation(BaseModel):
    """All `groups` and all `conditions` have to be met."""

    groups: list[PreparationGroup]
    one_item_per_group: bool  # The office does not accept one item for two groups.
    conditions: list[PreparationCondition]
    is_ready: bool


class OtherRoute(BaseModel):
    """Another way to the same document."""

    route: str
    title: str
    office: str
    status: RouteStatus
    rule_status: RuleStatus
    why_not: str | None  # None: it works as well, but the plan uses another one.


class ChecklistEntry(BaseModel):
    status: ActionStatus
    route: str
    title: str
    office: str
    apply_by: list[ApplyBy]
    item: str
    item_name: str
    step: int | None  # Its number in the plan.
    preparation: Preparation | None  # Not for finished work.
    links: list[OfficialLink]
    other_routes: list[OtherRoute]
    to_confirm: list[str]  # What the sources leave open or what is only an estimate.


class GuidanceKind(StrEnum):
    DEADLOCK = "deadlock"  # Documents that need each other. Proven for our rules.
    MISSING_PREREQUISITE = "missing_prerequisite"
    ELIGIBILITY_UNKNOWN = "eligibility_unknown"
    UNVERIFIED_RULES = "unverified_rules"  # A gap in our data and never a deadlock.
    NO_KNOWN_ROUTE = "no_known_route"  # Another gap in our data.
    REFUSED = "refused"
    NOT_ELIGIBLE = "not_eligible"
    PLANNER_LIMIT = "planner_limit"  # A route exists, but no plan was found in time.


class UnavailableRoute(OtherRoute):
    item: str
    item_name: str
    is_lead: bool  # Could apply, but nobody has verified it. Never an instruction.
    unknown_values: list[str]  # Of fee, duration and visits: those that no source states.
    open_questions: list[str]
    links: list[OfficialLink]


class Guidance(BaseModel):
    """Why a goal is out of reach, and what to find out next."""

    item: str
    item_name: str
    kind: GuidanceKind
    explanation: str
    next_steps: list[str]
    routes: list[UnavailableRoute]


class Checklist(BaseModel):
    entries: list[ChecklistEntry]  # In the order of the plan, finished work last.
    blocked: list[Guidance]
