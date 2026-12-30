"""What changed between two plans for the same person. Compares results, decides nothing."""

from dataclasses import dataclass, replace
from enum import StrEnum

from app.engine.explain import rupees
from app.engine.objectives import Totals
from app.engine.plan_results import Bucket, Outcome, PlanResult, PlanStep
from app.engine.results import Analysis, GoalStatus, ItemStatus


class RemovalReason(StrEnum):
    ALREADY_HELD = "already_held"  # The person now has what this action was for.
    REFUSED = "refused"
    NOT_AVAILABLE = "not_available"  # Not eligible any more, or a question became open.
    BLOCKED = "blocked"  # Something it needs can no longer be obtained.
    REPLACED = "replaced"  # Another action in the new plan obtains the same item.
    NOT_NEEDED = "not_needed"
    NO_PLAN = "no_plan"  # No new plan was found, which says nothing about this action.


class NotificationKind(StrEnum):
    GOAL_REACHED = "goal_reached"
    GOAL_UNLOCKED = "goal_unlocked"
    GOAL_BLOCKED = "goal_blocked"
    ACTIONS_REMOVED = "actions_removed"
    ACTIONS_ADDED = "actions_added"
    ORDER_CHANGED = "order_changed"
    PROGRESS = "progress"
    ESTIMATE_CHANGED = "estimate_changed"
    NO_PLAN = "no_plan"
    NO_CHANGE = "no_change"


@dataclass(frozen=True)
class ActionChange:
    route: str
    title: str
    obtains: str


@dataclass(frozen=True)
class RemovedAction(ActionChange):
    reason: RemovalReason


@dataclass(frozen=True)
class MovedAction(ActionChange):
    """In both plans, but at another place: another day, or earlier or later within the day.

    Days count from the start of each plan.
    """

    number_before: int
    number_after: int
    start_day_before: int
    start_day_after: int
    order_in_day_before: int
    order_in_day_after: int
    bucket_before: Bucket
    bucket_after: Bucket


@dataclass(frozen=True)
class Difference:
    """`None` means there is no plan, so the value is unknown. It never means zero."""

    before: int | None
    after: int | None
    change: int | None
    # For days: an application without a known end counts 0, so the plan may take longer.
    before_is_minimum: bool = False
    after_is_minimum: bool = False


@dataclass(frozen=True)
class Notification:
    kind: NotificationKind
    text: str


@dataclass(frozen=True)
class PlanChanges:
    removed_actions: tuple[RemovedAction, ...]
    added_actions: tuple[ActionChange, ...]
    kept_actions: tuple[str, ...]
    order_changed: bool  # Whether kept actions now come in another order.
    moved_actions: tuple[MovedAction, ...]
    # Remaining work only. Nothing already paid or done is included.
    remaining_days: Difference
    remaining_cost_paise: Difference
    remaining_visits: Difference
    # False if the plans obtain different goals. A lower total may then just mean less recovered.
    same_goals_planned: bool
    goals_reached: tuple[str, ...]
    goals_unlocked: tuple[str, ...]
    goals_blocked: tuple[str, ...]
    goals_added: tuple[str, ...]
    goals_dropped: tuple[str, ...]
    notifications: tuple[Notification, ...]
    # Applications under way about which something new is known. Older records do not have it.
    progress_changed: tuple[str, ...] = ()


def compare_plans(before: PlanResult, after: PlanResult) -> PlanChanges:
    old_steps = {step.route: step for step in _steps(before)}
    new_steps = {step.route: step for step in _steps(after)}
    kept = [route for route in new_steps if route in old_steps]
    old_goals = {goal.item: goal.status for goal in before.analysis.goals}
    new_goals = {goal.item: goal.status for goal in after.analysis.goals}
    old_totals, new_totals = _remaining(before), _remaining(after)

    def moved_to(status: GoalStatus, *, was_blocked: bool | None = None) -> tuple[str, ...]:
        return tuple(
            item
            for item, now in new_goals.items()
            if item in old_goals
            and now is status
            and old_goals[item] is not status
            and (was_blocked is None or (old_goals[item] is GoalStatus.BLOCKED) is was_blocked)
        )

    changes = {
        "removed_actions": tuple(
            RemovedAction(step.route, step.title, step.obtains, _why_removed(step, after))
            for step in old_steps.values()
            if step.route not in new_steps
        ),
        "added_actions": tuple(
            ActionChange(step.route, step.title, step.obtains)
            for step in new_steps.values()
            if step.route not in old_steps
        ),
        "kept_actions": tuple(kept),
        "order_changed": kept != [route for route in old_steps if route in new_steps],
        "moved_actions": tuple(
            _moved(old_steps[route], new_steps[route])
            for route in kept
            if _place(old_steps[route]) != _place(new_steps[route])
        ),
        "remaining_days": replace(
            _difference(old_totals, new_totals, "elapsed_days"),
            before_is_minimum=_is_open(before),
            after_is_minimum=_is_open(after),
        ),
        "remaining_cost_paise": _difference(old_totals, new_totals, "cost_paise"),
        "remaining_visits": _difference(old_totals, new_totals, "visits"),
        "same_goals_planned": _planned_goals(before) == _planned_goals(after),
        "goals_reached": moved_to(GoalStatus.HELD),
        "goals_unlocked": moved_to(GoalStatus.ACHIEVABLE, was_blocked=True),
        "goals_blocked": moved_to(GoalStatus.BLOCKED),
        "goals_added": tuple(sorted(new_goals.keys() - old_goals.keys())),
        "goals_dropped": tuple(sorted(old_goals.keys() - new_goals.keys())),
        "progress_changed": tuple(
            step.route
            for step in new_steps.values()
            if step.progress is not None
            and (step.route not in old_steps or old_steps[step.route].progress != step.progress)
        ),
    }
    draft = PlanChanges(**changes, notifications=())
    return PlanChanges(**changes, notifications=tuple(_notifications(draft, after)))


def _steps(result: PlanResult) -> tuple[PlanStep, ...]:
    return result.plan.steps if result.plan else ()


def _place(step: PlanStep) -> tuple[int, int]:
    return step.start_day, step.order_in_day


def _planned_goals(result: PlanResult) -> tuple[str, ...]:
    return result.plan.goals if result.plan else ()


def _remaining(result: PlanResult) -> Totals | None:
    if result.plan:
        return result.plan.totals
    return Totals(0, 0, 0) if result.outcome is Outcome.NOTHING_TO_DO else None


def _difference(before: Totals | None, after: Totals | None, name: str) -> Difference:
    old = getattr(before, name) if before else None
    new = getattr(after, name) if after else None
    return Difference(old, new, None if old is None or new is None else new - old)


def _is_open(result: PlanResult) -> bool:
    return bool(result.plan and result.plan.open_ended)


def _moved(old: PlanStep, new: PlanStep) -> MovedAction:
    return MovedAction(
        route=new.route,
        title=new.title,
        obtains=new.obtains,
        number_before=old.number,
        number_after=new.number,
        start_day_before=old.start_day,
        start_day_after=new.start_day,
        order_in_day_before=old.order_in_day,
        order_in_day_after=new.order_in_day,
        bucket_before=old.bucket,
        bucket_after=new.bucket,
    )


def _why_removed(step: PlanStep, after: PlanResult) -> RemovalReason:
    items = {item.id: item for item in after.analysis.items}
    route = next(route for route in after.analysis.routes if route.id == step.route)
    if items[step.obtains].status is ItemStatus.HELD:
        return RemovalReason.ALREADY_HELD
    if route.excluded_because == "refused":
        return RemovalReason.REFUSED
    if route.excluded_because is not None:
        return RemovalReason.NOT_AVAILABLE
    if route.missing:
        return RemovalReason.BLOCKED
    if any(new.obtains == step.obtains for new in _steps(after)):
        return RemovalReason.REPLACED
    if after.outcome in (Outcome.TIME_LIMIT, Outcome.FAILED):
        return RemovalReason.NO_PLAN
    return RemovalReason.NOT_NEEDED


def _notifications(changes: PlanChanges, after: PlanResult) -> list[Notification]:
    kinds = NotificationKind
    found = [
        *(Notification(kinds.GOAL_REACHED, f"You now have {name}.")
          for name in _names(after.analysis, changes.goals_reached)),
        *(Notification(kinds.GOAL_UNLOCKED, f"{name} can now be recovered.")
          for name in _names(after.analysis, changes.goals_unlocked)),
        *(Notification(kinds.GOAL_BLOCKED, f"{name} cannot be recovered for now.")
          for name in _names(after.analysis, changes.goals_blocked)),
    ]  # fmt: skip
    if after.outcome in (Outcome.TIME_LIMIT, Outcome.FAILED):
        return [*found, Notification(kinds.NO_PLAN, after.headline)]
    dropped = [a.title for a in changes.removed_actions if a.reason != "already_held"]
    if dropped:
        found.append(
            Notification(kinds.ACTIONS_REMOVED, f"No longer in the plan: {'; '.join(dropped)}.")
        )
    if changes.added_actions:
        added = "; ".join(action.title for action in changes.added_actions)
        found.append(Notification(kinds.ACTIONS_ADDED, f"New in the plan: {added}."))
    if changes.order_changed:
        found.append(Notification(kinds.ORDER_CHANGED, "Some actions now come in another order."))
    started = [step for step in _steps(after) if step.route in changes.progress_changed]
    if started:
        titles = "; ".join(step.title for step in started)
        found.append(Notification(kinds.PROGRESS, f"Under way: {titles}."))
    if text := _estimate_text(changes):
        found.append(Notification(kinds.ESTIMATE_CHANGED, text))
    return found or [Notification(kinds.NO_CHANGE, "The plan stays the same.")]


def _estimate_text(changes: PlanChanges) -> str | None:
    days, cost = changes.remaining_days, changes.remaining_cost_paise
    visits = changes.remaining_visits
    if days.change is None or cost.change is None or visits.change is None:
        return None
    if not (days.change or cost.change or visits.change):
        return None
    text = (
        f"Still to do: {'at least ' if days.after_is_minimum else ''}{days.after} days "
        f"(was {'at least ' if days.before_is_minimum else ''}{days.before}), "
        f"{rupees(cost.after)} "
        f"(was {rupees(cost.before)}), office visits: {visits.after} (was {visits.before})."
    )
    if changes.same_goals_planned:
        return text
    return f"{text} The two plans do not cover the same goals."


def _names(analysis: Analysis, item_ids: tuple[str, ...]) -> list[str]:
    names = {item.id: item.name for item in analysis.items}
    return [names[item_id] for item_id in item_ids]
