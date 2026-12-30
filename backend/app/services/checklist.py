"""Turns a finished plan and the rules into a checklist. Adds no step and no requirement."""

from app.engine.eligibility import Answer, Exclusion
from app.engine.explain import Explainer
from app.engine.plan_results import Bucket, Outcome, PlanResult, PlanStep
from app.engine.results import (
    BlockReason,
    GoalStatus,
    ItemResult,
    ItemStatus,
    RouteResult,
    RouteStatus,
)
from app.rules.models import METRICS, ItemKind, Rule, RuleStatus, Supports
from app.schemas.case import ApplicationResult, CaseState
from app.schemas.checklist import (
    ActionStatus,
    Checklist,
    ChecklistEntry,
    Guidance,
    GuidanceKind,
    LinkKind,
    OfficialLink,
    OptionState,
    OtherRoute,
    Preparation,
    PreparationCondition,
    PreparationGroup,
    PreparationOption,
    UnavailableRoute,
)
from app.services.catalogue import LoadedRules

STATUS_OF_BUCKET = {
    Bucket.IN_PROGRESS: ActionStatus.IN_PROGRESS,
    Bucket.DO_NOW: ActionStatus.READY,
    Bucket.DO_NEXT: ActionStatus.UPCOMING,
}
STATUS_OF_RESULT = {
    ApplicationResult.RECOVERED: ActionStatus.COMPLETED,
    ApplicationResult.REFUSED: ActionStatus.REFUSED,
    ApplicationResult.STOPPED: ActionStatus.STOPPED,
}
KIND_OF_REASON = {
    BlockReason.CIRCULAR: GuidanceKind.DEADLOCK,
    BlockReason.MISSING_PREREQUISITE: GuidanceKind.MISSING_PREREQUISITE,
    BlockReason.ELIGIBILITY_UNKNOWN: GuidanceKind.ELIGIBILITY_UNKNOWN,
    BlockReason.NO_VERIFIED_ROUTE: GuidanceKind.UNVERIFIED_RULES,
    BlockReason.NO_KNOWN_ROUTE: GuidanceKind.NO_KNOWN_ROUTE,
    BlockReason.ROUTE_REFUSED: GuidanceKind.REFUSED,
    BlockReason.NOT_ELIGIBLE: GuidanceKind.NOT_ELIGIBLE,
}
FOR_OTHERS = (Exclusion.NOT_ELIGIBLE, Exclusion.OTHER_JURISDICTION)
NAME_OF_METRIC = {"fee": "the fee", "duration": "how long it takes", "visits": "office visits"}


def make_checklist(case: CaseState, result: PlanResult, rules: LoadedRules) -> Checklist:
    return _Maker(case, result, rules).checklist()


class _Maker:
    def __init__(self, case: CaseState, result: PlanResult, rules: LoadedRules) -> None:
        self.case = case
        self.result = result
        self.rules = rules.rule_set.rules
        self.items = rules.rule_set.items
        self.explain = Explainer(self.items, self.rules)
        self.routes = {route.id: route for route in result.analysis.routes}
        self.item_results = {item.id: item for item in result.analysis.items}
        self.steps = result.plan.steps if result.plan else ()
        self.step_to = {step.obtains: step for step in self.steps}

    def checklist(self) -> Checklist:
        planned = {step.route for step in self.steps}
        running = [
            self._entry(entry.route, ActionStatus.IN_PROGRESS)
            for entry in self.case.in_progress
            if entry.route not in planned
        ]
        steps = [self._entry(s.route, STATUS_OF_BUCKET[s.bucket], s) for s in self.steps]
        finished = [
            self._entry(entry.route, STATUS_OF_RESULT[entry.result]) for entry in self.case.history
        ]
        return Checklist(entries=[*steps, *running, *finished], blocked=self._blocked())

    def _entry(
        self, route: str, status: ActionStatus, step: PlanStep | None = None
    ) -> ChecklistEntry:
        rule = self.rules[route]
        is_open = step is not None or status is ActionStatus.IN_PROGRESS
        return ChecklistEntry(
            status=status,
            route=route,
            title=rule.title,
            office=rule.office,
            apply_by=list(rule.apply_by),
            item=rule.obtains,
            item_name=self.items[rule.obtains].name,
            step=step.number if step else None,
            preparation=self._preparation(rule, step) if is_open else None,
            links=self._links(rule),
            other_routes=self._other_routes(rule) if is_open else [],
            to_confirm=_to_confirm(rule) if is_open else [],
        )

    # What to prepare

    def _preparation(self, rule: Rule, step: PlanStep | None) -> Preparation:
        """Keeps the groups apart: every group is needed, any option of a group will do."""
        used = [use.items for use in step.uses] if step and step.uses else [()] * len(rule.requires)
        groups = []
        for group, chosen in zip(rule.requires, used, strict=True):
            options = [self._option(item, item in chosen, step) for item in group.items]
            available = sum(option.state is OptionState.AVAILABLE for option in options)
            groups.append(
                PreparationGroup(
                    purpose=group.purpose,
                    at_least=group.at_least,
                    options=options,
                    still_needed=max(0, group.at_least - available),
                )
            )
        conditions = [
            PreparationCondition(
                fact=condition.fact, description=condition.description, answer=condition.answer
            )
            for condition in self.routes[rule.id].conditions
        ]
        return Preparation(
            groups=groups,
            one_item_per_group=rule.one_item_per_group,
            conditions=conditions,
            is_ready=step is None or step.bucket is not Bucket.DO_NEXT,
        )

    def _option(self, item_id: str, chosen: bool, step: PlanStep | None) -> PreparationOption:
        item, found = self.items[item_id], self.item_results[item_id]
        source = self.step_to.get(item_id)
        # A later step may obtain it as well, but that is too late for this one.
        in_time = source is not None and step is not None and source.number < step.number
        if found.status is ItemStatus.HELD:
            state = OptionState.AVAILABLE
        elif found.status is ItemStatus.IN_PROGRESS:
            state = OptionState.IN_PROGRESS
        elif in_time:
            state = OptionState.PLANNED
        elif found.status is not ItemStatus.BLOCKED:
            state = OptionState.OBTAINABLE
        elif found.reason is BlockReason.ELIGIBILITY_UNKNOWN and item.kind is ItemKind.FACT:
            state = OptionState.UNANSWERED
        else:
            state = OptionState.MISSING
        waits = state in (OptionState.PLANNED, OptionState.IN_PROGRESS) and in_time
        return PreparationOption(
            item=item_id,
            name=item.name,
            description=item.description,
            kind=item.kind,
            form=item.form,
            state=state,
            step=source.number if waits else None,
            chosen=chosen,
        )

    # Links and other ways

    def _links(self, rule: Rule) -> list[OfficialLink]:
        is_lead = self.routes[rule.id].rule_status is not RuleStatus.VERIFIED
        links = []
        if rule.application_url and rule.application_page:
            links.append(
                OfficialLink(
                    kind=LinkKind(rule.application_page.value),
                    url=rule.application_url,
                    title=rule.office,
                    authority=None,
                    checked_on=None,
                    is_lead=is_lead,
                )
            )
        for source in rule.sources:
            if source.url in (link.url for link in links):
                continue
            explains = Supports.PROCEDURE in source.supports
            links.append(
                OfficialLink(
                    kind=LinkKind.INFORMATION if explains else LinkKind.EVIDENCE,
                    url=source.url,
                    title=source.title,
                    authority=source.authority,
                    checked_on=source.checked_on,
                    is_lead=is_lead,
                )
            )
        return links

    def _other_routes(self, rule: Rule) -> list[OtherRoute]:
        return [
            OtherRoute(**self._route_facts(route))
            for route in self.result.analysis.routes
            if route.obtains == rule.obtains and route.id != rule.id
        ]

    def _route_facts(self, route: RouteResult) -> dict:
        return {
            "route": route.id,
            "title": route.title,
            "office": route.office,
            "status": route.status,
            "rule_status": route.rule_status,
            "why_not": self._why_not(route),
        }

    def _why_not(self, route: RouteResult) -> str | None:
        def conditions(answer: Answer) -> str:
            return "; ".join(c.description for c in route.conditions if c.answer is answer)

        match route.excluded_because:
            case Exclusion.OTHER_JURISDICTION:
                return "It is for another area."
            case Exclusion.NOT_ELIGIBLE:
                return f"By your answers it does not apply. It asks for: {conditions(Answer.UNMET)}"
            case Exclusion.REFUSED:
                return "The office refused it."
            case Exclusion.UNVERIFIED:
                return "Nobody has verified it yet. Check with the office before you rely on it."
            case Exclusion.ELIGIBILITY_UNKNOWN:
                return f"It depends on an open answer: {conditions(Answer.UNKNOWN)}"
            case Exclusion.UNSUPPORTED_APPLICATION:
                return "You have applied, but something it requires is not marked as available."
        match route.status:
            case RouteStatus.OTHER_IN_PROGRESS:
                return (
                    "Another application for the same document is in progress. Stop that one "
                    "first, or report its result."
                )
            case RouteStatus.NEEDS_OWN_RESULT:
                return "It needs the document that it is meant to replace."
            case RouteStatus.BLOCKED:
                return f"Not available to you now: {self.explain.names(route.missing)}."
        return None

    # What is blocked

    def _blocked(self) -> list[Guidance]:
        no_plan = self.result.outcome in (Outcome.TIME_LIMIT, Outcome.FAILED)
        found = []
        for goal in self.result.analysis.goals:
            if goal.status is GoalStatus.BLOCKED:
                kind = KIND_OF_REASON[goal.reason]
            elif goal.status is GoalStatus.ACHIEVABLE and no_plan:
                kind = GuidanceKind.PLANNER_LIMIT
            else:
                continue
            item = self.item_results[goal.item]
            planner = kind is GuidanceKind.PLANNER_LIMIT
            routes = [] if planner else self._unavailable_routes(item)
            found.append(
                Guidance(
                    item=item.id,
                    item_name=item.name,
                    kind=kind,
                    explanation=self.result.headline if planner else goal.explanation,
                    next_steps=self._next_steps(kind, item, routes),
                    routes=routes,
                )
            )
        return found

    def _unavailable_routes(self, goal: ItemResult) -> list[UnavailableRoute]:
        """Ways to the goal, to what it finally lacks, and into the loop that holds it up."""
        looped = {
            item
            for deadlock in self.result.analysis.deadlocks
            if deadlock.id in goal.deadlocks
            for item in deadlock.items
        }
        items = [goal.id, *sorted({*goal.root_causes, *looped} - {goal.id})]
        found = []
        for item_id in items:
            for route in self.result.analysis.routes:
                # What is for other people or other areas helps nobody here.
                if route.obtains != item_id or (
                    item_id != goal.id and route.excluded_because in FOR_OTHERS
                ):
                    continue
                rule = self.rules[route.id]
                is_lead = route.excluded_because is Exclusion.UNVERIFIED
                is_for_others = route.excluded_because in FOR_OTHERS
                found.append(
                    UnavailableRoute(
                        **self._route_facts(route),
                        item=item_id,
                        item_name=self.items[item_id].name,
                        is_lead=is_lead,
                        unknown_values=[name for name in METRICS if getattr(rule, name) is None],
                        open_questions=list(rule.open_questions),
                        links=[] if is_for_others else self._links(rule),
                    )
                )
        # What may help comes first, and what is for other people last.
        return sorted(found, key=lambda way: (not way.links, way.item != goal.id, not way.is_lead))

    def _next_steps(
        self, kind: GuidanceKind, item: ItemResult, routes: list[UnavailableRoute]
    ) -> list[str]:
        """Fixed sentences about what to find out. They never state what an office requires."""
        offices = list(dict.fromkeys(route.office for route in routes if not route.is_lead))
        steps = []
        match kind:
            case GuidanceKind.DEADLOCK:
                steps.append(
                    "Ask one of these offices whether it accepts other evidence, because the "
                    f"documents in the loop need each other: {'; '.join(offices)}."
                )
                steps.append("If it does, get what it accepts and mark it as available here.")
            case GuidanceKind.MISSING_PREREQUISITE:
                causes = item.root_causes or (item.id,)
                steps.append(
                    f"Look once more for: {self.explain.names(causes, 'or')}. "
                    "Mark it as available when you have it."
                )
                if offices:
                    steps.append(
                        f"Ask whether something else is accepted instead: {'; '.join(offices)}."
                    )
            case GuidanceKind.ELIGIBILITY_UNKNOWN:
                steps.append("Answer the open questions. They decide which ways apply to you.")
            case GuidanceKind.UNVERIFIED_RULES:
                steps.append(
                    "Open the official pages below and confirm the requirements with the office "
                    "before you go or pay. Nobody has verified these ways yet."
                )
            case GuidanceKind.NO_KNOWN_ROUTE:
                steps.append(
                    f"Ask the authority that issues {item.name} how to replace it. We have no "
                    "information on it, which does not mean that it cannot be replaced."
                )
            case GuidanceKind.REFUSED:
                steps.append("Ask the office why it refused, and what would change its decision.")
            case GuidanceKind.NOT_ELIGIBLE:
                steps.append("Check your answers. A wrong one can hide a way that applies to you.")
            case GuidanceKind.PLANNER_LIMIT:
                steps.append("Plan again. A way exists, but the planner did not finish.")
        leads = [route for route in routes if route.is_lead]
        if leads and kind is not GuidanceKind.UNVERIFIED_RULES:
            steps.append("There are also unverified leads. Confirm them with the office first.")
        unknown = {name for route in leads for name in route.unknown_values}
        if unknown:
            named = " and ".join(NAME_OF_METRIC[name] for name in METRICS if name in unknown)
            steps.append(f"Ask about {named}. The official pages we read do not say.")
        return steps


def _to_confirm(rule: Rule) -> list[str]:
    """Only what the rule file itself marks as open or estimated."""
    found = [*rule.review_notes, *rule.open_questions]
    if rule.duration and rule.duration.basis == "estimate":
        found.append(_estimate("The number of days", rule.duration.note))
    if rule.fee and rule.fee.basis == "estimate":
        found.append(_estimate("The fee", rule.fee.note))
    if rule.fee and rule.fee.lowest_paise is not None:
        note = f" {rule.fee.note}" if rule.fee.note else ""
        found.append(f"The fee varies.{note}")
    if rule.visits and rule.visits.basis == "estimate":
        found.append(_estimate("The number of visits", rule.visits.note))
    return found


def _estimate(what: str, note: str | None) -> str:
    return f"{what} is an estimate. {note}" if note else f"{what} is an estimate."
