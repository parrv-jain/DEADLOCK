"""Runs the engine for one case: choose routes, find what is reachable, explain what is not."""

from collections import defaultdict
from datetime import date

from app.engine.case import Case, Mode, check_case
from app.engine.deadlock import (
    Loop,
    find_deadlocks,
    find_loops,
    find_unlock_options,
    missing_items,
)
from app.engine.eligibility import Answer, Exclusion, check_condition, why_excluded
from app.engine.explain import Explainer
from app.engine.progress import dependable, unsupported
from app.engine.reachability import reach, requirements_met
from app.engine.results import (
    Analysis,
    BlockReason,
    ConditionResult,
    CycleResult,
    CycleStatus,
    DeadlockResult,
    GoalResult,
    GoalStatus,
    GroupResult,
    ItemResult,
    ItemStatus,
    RouteResult,
    RouteStatus,
)
from app.rules.models import (
    DocumentForm,
    ItemKind,
    RequirementGroup,
    Rule,
    RuleSet,
    effective_status,
    verified_rules,
)

# The first match is the most useful thing to tell someone who has no usable route.
REASON_FOR_EXCLUSION = {
    Exclusion.ELIGIBILITY_UNKNOWN: BlockReason.ELIGIBILITY_UNKNOWN,
    Exclusion.UNSUPPORTED_APPLICATION: BlockReason.MISSING_PREREQUISITE,
    Exclusion.UNVERIFIED: BlockReason.NO_VERIFIED_ROUTE,
    Exclusion.REFUSED: BlockReason.ROUTE_REFUSED,
    Exclusion.NOT_ELIGIBLE: BlockReason.NOT_ELIGIBLE,
    Exclusion.OTHER_JURISDICTION: BlockReason.NOT_ELIGIBLE,
}


def analyse(
    rule_set: RuleSet, case: Case, *, mode: Mode, today: date, max_age_days: int
) -> Analysis:
    """Same rules, case and date in, same result out. Raises CaseError if the case is invalid."""
    check_case(case, rule_set, mode)
    return _Run(rule_set, case, mode, today, max_age_days).result()


class _Run:
    def __init__(
        self, rule_set: RuleSet, case: Case, mode: Mode, today: date, max_age_days: int
    ) -> None:
        self.rule_set = rule_set
        self.case = case
        self.mode = mode
        self.today = today
        self.max_age_days = max_age_days
        self.item_ids = sorted(rule_set.items)
        self.explain = Explainer(rule_set.items, rule_set.rules)

        verified = verified_rules(rule_set, today, max_age_days)
        self.exclusions = {
            rule_id: why_excluded(rule_set.rules[rule_id], case, rule_id in verified)
            for rule_id in sorted(rule_set.rules)
        }
        self.unsupported = {
            rule_id for rule_id in unsupported(rule_set, case) if self.exclusions[rule_id] is None
        }
        self.exclusions |= dict.fromkeys(self.unsupported, Exclusion.UNSUPPORTED_APPLICATION)
        self.usable = [
            rule_set.rules[rule_id] for rule_id, why in self.exclusions.items() if why is None
        ]
        self.routes_to: dict[str, list[Rule]] = defaultdict(list)
        for rule_id in sorted(rule_set.rules):
            self.routes_to[rule_set.rules[rule_id].obtains].append(rule_set.rules[rule_id])

        self.held = case.available_at_start
        # By item. Each is reachable, since what its application requires is held.
        self.under_way = {
            item: ongoing.route
            for item, ongoing in dependable(rule_set, case, self.exclusions).items()
        }
        reachability = reach(self.usable, self.held)
        self.rounds = reachability.item_rounds
        self.route_rounds = reachability.route_rounds
        self._drop_routes_that_need_their_own_result()
        self.blocked = [item for item in self.item_ids if item not in self.rounds]

        # Dead ends have no usable route. What stays blocked once they are all supplied is
        # blocked by loops alone.
        obtainable = {rule.obtains for rule in self.usable}
        self.dead_ends = {item for item in self.blocked if item not in obtainable}
        without_dead_ends = reach(self.usable, self.held | self.dead_ends).item_rounds
        self.circular = {item for item in self.blocked if item not in without_dead_ends}
        self.deadlocks = find_deadlocks(self.usable, self.circular, self.item_ids)
        self.deadlock_ids = {
            item: f"deadlock-{number}"
            for number, loop in enumerate(self.deadlocks, start=1)
            for item in loop.items
        }

    def _drop_routes_that_need_their_own_result(self) -> None:
        """In a loop with a way out, the loop's own route also becomes usable, but too late.

        If A comes from evidence and B from A, a route "A from B" is no alternative way to get A.
        """
        self.needs_own_result: set[str] = set()
        for item_id, rules in self.routes_to.items():
            fired = [rule.id for rule in rules if rule.id in self.route_rounds]
            if len(fired) < 2 or item_id in self.held:
                continue
            other_rules = [rule for rule in self.usable if rule.obtains != item_id]
            without_item = reach(other_rules, self.held).item_rounds
            for rule_id in fired:
                if not requirements_met(self.rule_set.rules[rule_id], without_item):
                    self.needs_own_result.add(rule_id)
                    del self.route_rounds[rule_id]

    def result(self) -> Analysis:
        items = tuple(self._item(item_id) for item_id in self.item_ids)
        by_id = {item.id: item for item in items}
        goals = tuple(self._goal(by_id[goal]) for goal in sorted(self.case.goals))
        shown = [item for item in items if item.kind is not ItemKind.FACT]
        recoverable = [item for item in shown if item.round]
        routes = tuple(self._route(rule_id) for rule_id in sorted(self.rule_set.rules))
        return Analysis(
            mode=self.mode,
            dataset=self.rule_set.dataset,
            as_of=self.today,
            all_goals_achievable=(
                all(goal.status is not GoalStatus.BLOCKED for goal in goals) if goals else None
            ),
            held=tuple(sorted(self.case.held)),
            ready_routes=tuple(route.id for route in routes if route.status is RouteStatus.READY),
            recoverable=tuple(
                item.id for item in sorted(recoverable, key=lambda item: (item.round, item.id))
            ),
            unreachable=tuple(item.id for item in shown if item.status is ItemStatus.BLOCKED),
            unanswered_facts=self._unanswered_facts(),
            goals=goals,
            items=items,
            routes=routes,
            cycles=tuple(
                self._cycle(f"cycle-{number}", loop)
                for number, loop in enumerate(
                    find_loops(self.rule_set.items.values(), self.usable), start=1
                )
            ),
            deadlocks=tuple(
                self._deadlock(f"deadlock-{number}", loop)
                for number, loop in enumerate(self.deadlocks, start=1)
            ),
            notices=self._notices(),
        )

    # Items and goals

    def _item(self, item_id: str) -> ItemResult:
        item = self.rule_set.items[item_id]
        round_ = self.rounds.get(item_id)
        reason = None
        root_causes: tuple[str, ...] = ()
        deadlocks: tuple[str, ...] = ()
        working: list[Rule] = []
        leads = [
            rule.id
            for rule in self.routes_to[item_id]
            if self.exclusions[rule.id] is Exclusion.UNVERIFIED
        ]
        if round_ == 0:
            status = ItemStatus.HELD
            explanation = f"You have {item.name}."
        elif item_id in self.under_way:
            status = ItemStatus.IN_PROGRESS
            working = [self.rule_set.rules[self.under_way[item_id]]]
            explanation = self.explain.under_way(working[0])
        elif round_ is not None:
            status = ItemStatus.RECOVERABLE_NOW if round_ == 1 else ItemStatus.RECOVERABLE_LATER
            working = sorted(
                (rule for rule in self.routes_to[item_id] if rule.id in self.route_rounds),
                key=lambda rule: (self.route_rounds[rule.id], rule.id),
            )
            explanation = self.explain.recoverable(
                working[0], self._waits_for(working[0]), len(working)
            )
        else:
            status = ItemStatus.BLOCKED
            reason = self._reason(item_id)
            root_causes, deadlocks = self._trace(item_id)
            explanation = self.explain.blocked(
                item_id,
                reason,
                root_causes=root_causes,
                loop=self._loop_for(item_id, deadlocks),
                leads=leads,
                questions=self._questions(item_id),
            )
            if any(rule.id in self.unsupported for rule in self.routes_to[item_id]):
                explanation = self.explain.unsupported(item_id)
        return ItemResult(
            id=item_id,
            name=item.name,
            kind=item.kind,
            status=status,
            round=round_,
            routes=tuple(rule.id for rule in working),
            unverified_leads=tuple(leads),
            reason=reason,
            root_causes=root_causes,
            deadlocks=deadlocks,
            explanation=explanation,
        )

    def _waits_for(self, rule: Rule) -> list[str]:
        """What has to be obtained before this route can be used, one phrase per group."""
        if requirements_met(rule, self.held):
            return []

        def obtained_first(group: RequirementGroup) -> list[str]:
            limit = self.route_rounds[rule.id]
            return [item for item in group.items if 0 < self.rounds.get(item, 0) < limit]

        phrases = []
        for group in rule.requires:
            needed = group.at_least - sum(item in self.held for item in group.items)
            if needed > 0:
                phrases.append(self.explain.some_of(obtained_first(group), needed))
        if not phrases:
            # Each group is full on its own, but the office wants a different item for each.
            options = sorted({i for group in rule.requires for i in obtained_first(group)})
            phrases.append(self.explain.some_of(options, 1))
        return list(dict.fromkeys(phrases))

    def _reason(self, item_id: str) -> BlockReason:
        if item_id in self.circular:
            return BlockReason.CIRCULAR
        if item_id not in self.dead_ends:
            return BlockReason.MISSING_PREREQUISITE
        item = self.rule_set.items[item_id]
        if item.kind is ItemKind.FACT:
            answered = item_id in self.case.facts
            return BlockReason.NOT_ELIGIBLE if answered else BlockReason.ELIGIBILITY_UNKNOWN
        exclusions = {self.exclusions[rule.id] for rule in self.routes_to[item_id]}
        for exclusion, reason in REASON_FOR_EXCLUSION.items():
            if exclusion in exclusions:
                return reason
        # Nobody issues a photocopy from before the loss, or evidence we have no route for.
        is_personal = item.kind is ItemKind.EVIDENCE or item.form is DocumentForm.PHOTOCOPY
        return BlockReason.MISSING_PREREQUISITE if is_personal else BlockReason.NO_KNOWN_ROUTE

    def _trace(self, item_id: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Follow what is missing until it ends in dead ends or deadlocks."""
        seen = {item_id}
        to_visit = [item_id]
        while to_visit:
            for rule in self.routes_to[to_visit.pop()]:
                if self.exclusions[rule.id] is None:
                    new = set(missing_items(rule, self.rounds)) - seen
                    seen |= new
                    to_visit += new
        root_causes = tuple(sorted((seen & self.dead_ends) - {item_id}))
        deadlocks = tuple(sorted({self.deadlock_ids[i] for i in seen if i in self.deadlock_ids}))
        return root_causes, deadlocks

    def _loop_for(self, item_id: str, deadlocks: tuple[str, ...]) -> tuple[str, ...]:
        if not deadlocks:
            return ()
        own = self.deadlock_ids.get(item_id, deadlocks[0])
        return self.deadlocks[int(own.removeprefix("deadlock-")) - 1].example_for(item_id)

    def _questions(self, item_id: str) -> list[str]:
        if self.rule_set.items[item_id].kind is ItemKind.FACT:
            return [item_id]
        return sorted(
            {
                condition.fact
                for rule in self.routes_to[item_id]
                if self.exclusions[rule.id] is Exclusion.ELIGIBILITY_UNKNOWN
                for condition in rule.eligibility
                if check_condition(condition, self.case.facts) is Answer.UNKNOWN
            }
        )

    def _goal(self, item: ItemResult) -> GoalResult:
        status = GoalStatus.ACHIEVABLE
        options = None
        explanation = item.explanation
        if item.status is ItemStatus.HELD:
            status = GoalStatus.HELD
        elif item.status is ItemStatus.BLOCKED:
            status = GoalStatus.BLOCKED
            options = find_unlock_options(item.id, self.usable, self.held)
            explanation += self.explain.unlock(options)
        return GoalResult(item.id, status, item.routes, item.reason, options, explanation)

    # Routes

    def _route(self, rule_id: str) -> RouteResult:
        rule = self.rule_set.rules[rule_id]
        exclusion = self.exclusions[rule_id]
        round_ = self.route_rounds.get(rule_id)
        if exclusion is not None:
            status = RouteStatus.EXCLUDED
        elif rule.obtains in self.held:
            status, round_ = RouteStatus.NOT_NEEDED, None
        elif rule.obtains in self.under_way:
            is_this = self.under_way[rule.obtains] == rule_id
            status = RouteStatus.IN_PROGRESS if is_this else RouteStatus.OTHER_IN_PROGRESS
        elif rule_id in self.needs_own_result:
            status = RouteStatus.NEEDS_OWN_RESULT
        elif round_ is None:
            status = RouteStatus.BLOCKED
        else:
            status = RouteStatus.READY if round_ == 1 else RouteStatus.LATER
        return RouteResult(
            id=rule_id,
            title=rule.title,
            office=rule.office,
            obtains=rule.obtains,
            rule_status=effective_status(rule, self.today, self.max_age_days),
            status=status,
            round=round_,
            excluded_because=exclusion,
            conditions=tuple(
                ConditionResult(
                    fact=condition.fact,
                    description=self.explain.condition(condition),
                    answer=check_condition(condition, self.case.facts),
                )
                for condition in rule.eligibility
            ),
            groups=tuple(
                GroupResult(
                    purpose=group.purpose,
                    options=group.items,
                    at_least=group.at_least,
                    available=(available := tuple(i for i in group.items if i in self.rounds)),
                    met=len(available) >= group.at_least,
                )
                for group in rule.requires
            ),
            one_item_per_group=rule.one_item_per_group,
            missing=missing_items(rule, self.rounds),
        )

    # Loops

    def _cycle(self, cycle_id: str, loop: Loop) -> CycleResult:
        members = set(loop.items)
        held = tuple(item for item in loop.items if item in self.held)
        # What feeds a member without being one cannot itself depend on the loop.
        outside = self.rounds.keys() - members
        escapes = tuple(
            rule.id
            for rule in self.usable
            if rule.obtains in members - self.held and requirements_met(rule, outside)
        )
        if members <= self.rounds.keys():
            status = CycleStatus.ESCAPED
        elif members & self.deadlock_ids.keys():
            status = CycleStatus.DEADLOCK
        else:
            status = CycleStatus.BLOCKED
        return CycleResult(
            id=cycle_id,
            items=loop.items,
            routes=loop.routes,
            example=loop.examples[0],
            status=status,
            held_members=held,
            escape_routes=escapes,
            explanation=self.explain.cycle(loop.examples[0], status, held, escapes),
        )

    def _deadlock(self, deadlock_id: str, loop: Loop) -> DeadlockResult:
        outside = set(self.item_ids) - set(loop.items)
        possible = tuple(
            rule.id
            for item in loop.items
            for rule in self.routes_to[item]
            if self.exclusions[rule.id] in (Exclusion.UNVERIFIED, Exclusion.ELIGIBILITY_UNKNOWN)
            and requirements_met(rule, outside)
        )
        return DeadlockResult(
            id=deadlock_id,
            items=loop.items,
            routes=loop.routes,
            example=loop.examples[0],
            possible_escapes=possible,
            explanation=self.explain.deadlock(loop.examples[0], possible),
        )

    # Whole case

    def _unanswered_facts(self) -> tuple[str, ...]:
        """Facts that could change the answer, including for routes that are not verified yet."""
        undecided = (Exclusion.ELIGIBILITY_UNKNOWN, Exclusion.UNVERIFIED)
        facts = {
            condition.fact
            for rule_id, exclusion in self.exclusions.items()
            if exclusion in undecided
            for condition in self.rule_set.rules[rule_id].eligibility
        } | {item for item in self.dead_ends if self.rule_set.items[item].kind is ItemKind.FACT}
        return tuple(sorted(facts - self.case.facts.keys()))

    def _notices(self) -> tuple[str, ...]:
        notices = []
        if self.mode is Mode.DEMO:
            notices.append("Synthetic demonstration data. These are not real procedures.")
        total = len(self.rule_set.rules)
        unverified = total - len(verified_rules(self.rule_set, self.today, self.max_age_days))
        if unverified == total:
            notices.append(
                f"None of the {total} rules is verified and current, so no recovery can be "
                "guaranteed. Unverified routes are listed only as leads."
            )
        elif unverified:
            notices.append(
                f"{unverified} of {total} rules are not verified and current, and were left out. "
                "They are listed only as leads."
            )
        return tuple(notices)
