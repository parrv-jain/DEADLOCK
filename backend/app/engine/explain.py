"""Plain-language sentences, built only from computed results."""

from collections.abc import Iterable, Mapping, Sequence

from app.engine.deadlock import UnlockOptions
from app.engine.objectives import Totals
from app.engine.plan_results import Outcome
from app.engine.results import BlockReason, CycleStatus
from app.rules.models import EligibilityCondition, Item, ItemKind, Rule


class Explainer:
    def __init__(self, items: Mapping[str, Item], rules: Mapping[str, Rule]) -> None:
        self._items = items
        self._rules = rules

    def names(self, item_ids: Iterable[str], joiner: str = "and") -> str:
        return _join([self._items[item_id].name for item_id in item_ids], joiner)

    def titles(self, rule_ids: Iterable[str], joiner: str = "or") -> str:
        return _join([f'"{self._rules[rule_id].title}"' for rule_id in rule_ids], joiner)

    def condition(self, condition: EligibilityCondition) -> str:
        name = self._items[condition.fact].name
        if condition.equals is not None:
            return f"{name}: {'yes' if condition.equals else 'no'}"
        if condition.maximum is None:
            return f"{name}: {condition.minimum} or more"
        if condition.minimum is None:
            return f"{name}: {condition.maximum} or less"
        return f"{name}: {condition.minimum} to {condition.maximum}"

    def recoverable(self, route: Rule, waits_for: Sequence[str], choices: int) -> str:
        text = f'Use "{route.title}" at {route.office}'
        text += (
            f", after getting {_join(waits_for, 'and')}."
            if waits_for
            else ". Nothing else is needed first."
        )
        if choices > 1:
            text += f" {choices} routes work, so there is an alternative."
        return text

    def some_of(self, item_ids: Sequence[str], needed: int) -> str:
        """For example "A", "A or B", or "2 of A, B and C"."""
        if len(item_ids) <= needed:
            return self.names(item_ids)
        return self.names(item_ids, "or") if needed == 1 else f"{needed} of {self.names(item_ids)}"

    def blocked(
        self,
        item_id: str,
        reason: BlockReason,
        *,
        root_causes: Sequence[str],
        loop: Sequence[str],
        leads: Sequence[str],
        questions: Sequence[str],
    ) -> str:
        name = self._items[item_id].name
        if self._items[item_id].kind is ItemKind.FACT:
            is_open = reason is BlockReason.ELIGIBILITY_UNKNOWN
            return f"Not answered yet: {name}" if is_open else f"You answered no: {name}"
        match reason:
            case BlockReason.CIRCULAR:
                own = item_id in loop
                text = (
                    f"{name} is stuck in a loop: {self.loop(loop)}."
                    if own
                    else f"{name} depends on documents that are stuck in a loop: {self.loop(loop)}."
                )
                if root_causes:
                    text += f" It is also held up by {self.names(root_causes)}."
            case BlockReason.MISSING_PREREQUISITE if root_causes:
                text = (
                    f"{name} is waiting for something you do not have: {self.names(root_causes)}."
                )
                text += " You may not need all of them." if len(root_causes) > 1 else ""
            case BlockReason.MISSING_PREREQUISITE:
                text = f"You do not have {name}, and we know of no office that issues it."
            case BlockReason.ELIGIBILITY_UNKNOWN:
                text = f"We cannot tell yet. Please answer: {self.names(questions)}"
                text += "" if text.endswith("?") else "."
            case BlockReason.NO_VERIFIED_ROUTE:
                text = (
                    f"We have no verified way to get {name}. "
                    "This is a gap in our data and does not mean that recovery is impossible."
                )
            case BlockReason.NO_KNOWN_ROUTE:
                text = (
                    f"We have no information yet on how to get {name}. "
                    "This is a gap in our data and does not mean that recovery is impossible."
                )
            case BlockReason.ROUTE_REFUSED:
                text = f"Every route to {name} that applies to you has been refused."
            case BlockReason.NOT_ELIGIBLE:
                text = f"None of the routes we know to {name} applies to you."
        if questions and reason is not BlockReason.ELIGIBILITY_UNKNOWN:
            text += f" Another route may open once you answer: {self.names(questions)}"
            text += "" if text.endswith("?") else "."
        if leads:
            text += f" Unverified lead, check with the office first: {self.titles(leads)}."
        return text

    def loop(self, example: Sequence[str]) -> str:
        names = [self._items[item_id].name for item_id in example]
        steps = [f"{a} needs {b}" for a, b in zip(names, [*names[1:], names[0]], strict=True)]
        return _join(steps, "and")

    def cycle(
        self,
        example: Sequence[str],
        status: CycleStatus,
        held_members: Sequence[str],
        escape_routes: Sequence[str],
    ) -> str:
        text = f"{self.loop(example)}. "
        match status:
            case CycleStatus.ESCAPED:
                ways = []
                if held_members:
                    ways.append(f"you already have {self.names(held_members)}")
                if escape_routes:
                    ways.append(f"{self.titles(escape_routes)} works from outside the loop")
                return f"{text}This is not a problem, because {_join(ways, 'and')}."
            case CycleStatus.DEADLOCK:
                return f"{text}No route we can rely on opens it."
            case CycleStatus.BLOCKED:
                return f"{text}There is another way in, but it is blocked for a different reason."

    def deadlock(self, example: Sequence[str], possible_escapes: Sequence[str]) -> str:
        text = f"{self.loop(example)}. No route we can rely on breaks this loop."
        if possible_escapes:
            text += (
                f" {self.titles(possible_escapes)} might, but it is unverified "
                "or we do not know yet whether it applies to you."
            )
        return text

    def unlock(self, options: UnlockOptions) -> str:
        if not options.sets:
            return ""
        choices = [self.names(option) for option in options.sets[:3]]
        more = "" if len(options.sets) <= 3 and options.complete else " There may be other ways."
        separator = "; or " if any(len(option) > 1 for option in options.sets) else " or "
        return f" It would open up if you had {separator.join(choices)}.{more}"

    # Plans

    def headline(self, outcome: Outcome, planned: Sequence[str], blocked: Sequence[str]) -> str:
        match outcome:
            case Outcome.COMPLETE:
                return f"Complete plan for {self.names(planned)}."
            case Outcome.PARTIAL:
                return (
                    f"Partial plan. It covers {self.names(planned)}, "
                    f"but not {self.names(blocked)}, which cannot be recovered yet."
                )
            case Outcome.BLOCKED:
                return f"No plan is possible yet for {self.names(blocked)}."
            case Outcome.NOTHING_TO_DO:
                return "You already have everything you asked for."
            case Outcome.TIME_LIMIT:
                return "A plan exists, but it was not found in time. Try again with more time."
            case Outcome.FAILED:
                return "Something went wrong while planning, so no plan is shown."

    def step(self, rule: Rule, start_day: int, waited_for: Sequence[str]) -> str:
        if not waited_for:
            begin = "Start right away."
        elif start_day == 0:
            begin = f"Do this on the same day, once you have {self.names(waited_for)}."
        else:
            begin = f"Start on day {start_day}, once you have {self.names(waited_for)}."
        if rule.duration.immediate:
            return f"{begin} The result comes immediately, on the same day."
        about = "about " if rule.duration.basis == "estimate" else ""
        return f"{begin} Takes {about}{_count(rule.duration.days, 'day')}."

    def plan(self, totals: Totals, actions: int, goals: Sequence[str]) -> str:
        return (
            f"{_count(actions, 'application')} to get {self.names(goals)}: "
            f"{elapsed(totals.elapsed_days)}, {rupees(totals.cost_paise)}, "
            f"{_count(totals.visits, 'office visit')}."
        )

    def trade_off(self, totals: Totals, main: Totals) -> str:
        days = totals.elapsed_days - main.elapsed_days
        cost = totals.cost_paise - main.cost_paise
        visits = totals.visits - main.visits
        parts = []
        if days:
            parts.append(f"{_count(abs(days), 'day')} {'slower' if days > 0 else 'faster'}")
        if cost:
            parts.append(f"{rupees(abs(cost))} {'more expensive' if cost > 0 else 'cheaper'}")
        if visits:
            parts.append(f"{_count(abs(visits), 'visit')} {'more' if visits > 0 else 'fewer'}")
        return f"Compared with the main plan: {_join(parts, 'and')}."


def elapsed(days: int) -> str:
    """For a whole plan. Nought days is a real answer, so it gets words of its own."""
    return _count(days, "day") if days else "all on the same day"


def rupees(paise: int) -> str:
    whole, rest = divmod(paise, 100)
    return f"Rs {whole:,}" + (f".{rest:02}" if rest else "")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" + ("" if number == 1 else "s")


def _join(parts: Sequence[str], joiner: str) -> str:
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {joiner} {parts[-1]}"
