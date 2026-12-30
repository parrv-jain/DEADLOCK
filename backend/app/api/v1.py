"""Version 1 of the API. Handlers only pass requests to services."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query

from app import __version__
from app.api.examples import EVENT_EXAMPLES, request_examples, response_example
from app.api.traffic import Use, limited
from app.engine.case import Mode
from app.rules.models import RuleStatus
from app.schemas.case import AnalyseRequest, ItemId, PlanRequest, ReplanRequest, ScenarioId
from app.schemas.extraction import AiStatus, ExtractRequest, ExtractResponse
from app.schemas.responses import (
    AnalyseResponse,
    ApiHealth,
    Catalogue,
    ErrorResponse,
    ExampleCaseList,
    PlanResponse,
    ReplanResponse,
    RuleList,
    ScenarioDetail,
    ScenarioList,
    ScenarioSummary,
)
from app.services.catalogue import NOTICES, LoadedRules, RuleCatalogue, get_catalogue
from app.services.extraction import Assistant, get_assistant
from app.services.information import (
    count_rules,
    describe_catalogue,
    describe_scenario,
    list_examples,
    list_rules,
)
from app.services.planning import analyse_case, plan_case, replan_case

INVALID = {422: {"model": ErrorResponse, "description": "Invalid request or case"}}
UNKNOWN = {404: {"model": ErrorResponse, "description": "Unknown scenario"}}
TOO_LARGE = {413: {"model": ErrorResponse, "description": "Request too large"}}
TOO_MANY = {
    429: {"model": ErrorResponse, "description": "Too many requests from one address. Wait."}
}
BUSY = {503: {"model": ErrorResponse, "description": "Too many plans at once. Try again."}}
AI_DEMO_ONLY = {
    403: {"model": ErrorResponse, "description": "Only demonstrations may be described"}
}
AI_LIMIT = {429: {"model": ErrorResponse, "description": "Too many descriptions, or quota reached"}}
AI_DOWN = {
    502: {"model": ErrorResponse, "description": "The AI service gave an unusable answer"},
    503: {"model": ErrorResponse, "description": "AI help is busy, down or not set up"},
    504: {"model": ErrorResponse, "description": "The AI service took too long"},
}

router = APIRouter(
    prefix="/api/v1",
    responses=TOO_MANY | {500: {"model": ErrorResponse, "description": "Unexpected error"}},
)
READS, PLANS = [limited(Use.READ)], [limited(Use.PLAN)]
RulesSource = Annotated[RuleCatalogue, Depends(get_catalogue)]
AiAssistant = Annotated[Assistant, Depends(get_assistant)]


def _selected_rules(
    source: RulesSource,
    mode: Annotated[Mode, Query(description="`demo` needs a `scenario_id`.")] = Mode.VERIFIED,
    scenario_id: Annotated[ScenarioId | None, Query()] = None,
) -> LoadedRules:
    return source.load(mode, scenario_id)


SelectedRules = Annotated[LoadedRules, Depends(_selected_rules)]


def _ok(name: str) -> dict[int, dict[str, Any]]:
    return {200: {"content": {"application/json": {"example": response_example(name)}}}}


@router.get("/health", tags=["Information"], operation_id="getApiHealth", dependencies=READS)
def health(source: RulesSource) -> ApiHealth:
    """Whether the API can plan. It needs neither a database nor an LLM."""
    return ApiHealth(
        status="ok",
        version=__version__,
        official_rules=count_rules(source.load(Mode.VERIFIED, None)),
        scenarios=len(source.scenarios()),
    )


@router.get(
    "/documents",
    tags=["Information"],
    operation_id="getDocuments",
    dependencies=READS,
    responses=INVALID | UNKNOWN,
)
def documents(rules: SelectedRules) -> Catalogue:
    """Documents, evidence, questions and possible goals, for the checklist."""
    return describe_catalogue(rules)


@router.get(
    "/rules",
    tags=["Information"],
    operation_id="getRules",
    dependencies=READS,
    responses=INVALID | UNKNOWN,
)
def rules(
    rules: SelectedRules,
    obtains: Annotated[ItemId | None, Query(description="Only routes to this item.")] = None,
    status: Annotated[RuleStatus | None, Query()] = None,
) -> RuleList:
    """Every route with its requirements, verification status and official sources."""
    return list_rules(rules, obtains, status)


@router.get("/scenarios", tags=["Scenarios"], operation_id="getScenarios", dependencies=READS)
def scenarios(source: RulesSource) -> ScenarioList:
    """Synthetic demonstrations."""
    return ScenarioList(
        dataset="synthetic",
        notice=NOTICES[Mode.DEMO],
        scenarios=[
            ScenarioSummary(
                id=scenario.id,
                title=scenario.title,
                description=scenario.description,
                held=scenario.held,
                goals=scenario.goals,
            )
            for scenario in source.scenarios()
        ],
    )


@router.get(
    "/scenarios/{scenario_id}",
    tags=["Scenarios"],
    operation_id="getScenario",
    dependencies=READS,
    responses=INVALID | UNKNOWN,
)
def scenario(scenario_id: ScenarioId, source: RulesSource) -> ScenarioDetail:
    """One demonstration, with a `case` that is ready for the planning endpoints."""
    return describe_scenario(scenario_id, source)


@router.get(
    "/example-cases", tags=["Scenarios"], operation_id="getExampleCases", dependencies=READS
)
def example_cases(source: RulesSource) -> ExampleCaseList:
    """Invented people whose cases use the **real** rules. No outcome is stored: plan them."""
    return list_examples(source)


@router.get("/ai/status", tags=["Description"], operation_id="getAiStatus", dependencies=READS)
def ai_status(assistant: AiAssistant) -> AiStatus:
    """Whether a description can be read. Entering everything manually always works."""
    return assistant.status()


@router.post(
    "/extract",
    tags=["Description"],
    operation_id="extractDescription",
    dependencies=[limited(Use.DESCRIBE)],
    responses=_ok("extract") | AI_DEMO_ONLY | INVALID | UNKNOWN | TOO_LARGE | AI_LIMIT | AI_DOWN,
)
async def extract(
    request: Annotated[ExtractRequest, Body(openapi_examples=request_examples("extract"))],
    source: RulesSource,
    assistant: AiAssistant,
) -> ExtractResponse:
    """Suggestions from a description in English, Hindi or Hinglish. **Nothing is planned.**

    The description goes to an external AI service. Numbers that look like IDs are removed first,
    but that cannot catch everything. Neither the text nor the answer is stored or logged here.
    Unless `/ai/status` says `real_cases`, only a demonstration with an invented story is accepted.
    Show every suggestion to the user, and put only what they confirm into the `case`.
    """
    return await assistant.extract(request, source)


@router.post(
    "/analyse",
    tags=["Planning"],
    operation_id="analyseCase",
    dependencies=PLANS,
    responses=_ok("analyse") | INVALID | UNKNOWN | TOO_LARGE | BUSY,
)
def analyse(
    request: Annotated[AnalyseRequest, Body(openapi_examples=request_examples("analyse"))],
    source: RulesSource,
) -> AnalyseResponse:
    """What can be recovered, what is blocked and why, and the dependency graph.

    Without goals, everything in the dataset is analysed.
    """
    return analyse_case(request, source)


@router.post(
    "/plan",
    tags=["Planning"],
    operation_id="planCase",
    dependencies=PLANS,
    responses=_ok("plan") | INVALID | UNKNOWN | TOO_LARGE | BUSY,
)
def plan(
    request: Annotated[PlanRequest, Body(openapi_examples=request_examples("plan"))],
    source: RulesSource,
) -> PlanResponse:
    """The best plan, up to two alternatives, and what is on hold.

    Blocked goals, partial plans and solver timeouts are normal answers with status 200. Read
    `result.outcome` before showing a plan.
    """
    return plan_case(request, source)


@router.post(
    "/replan",
    tags=["Planning"],
    operation_id="replanCase",
    dependencies=PLANS,
    responses=_ok("replan") | INVALID | UNKNOWN | TOO_LARGE | BUSY,
)
def replan(
    request: Annotated[
        ReplanRequest, Body(openapi_examples=request_examples("replan") | EVENT_EXAMPLES)
    ],
    source: RulesSource,
) -> ReplanResponse:
    """Apply one event to the case, plan the remaining work again, and compare both plans.

    Send the case as it was **before** the event. Keep the returned `case` and `preferences` for
    the next request.
    """
    return replan_case(request, source)
