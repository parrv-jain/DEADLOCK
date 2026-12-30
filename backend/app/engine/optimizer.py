"""Chooses routes with CP-SAT.

For every candidate route r and every item i it could deliver:

    use[r]            the route is used; at most one route per item
    pick[r, g, i]     item i fills a place in requirement group g of route r
    start[r], finish[i], elapsed
    rank[i]           the place of item i in the order of its loop; only for same-day loops

Constraints:

    use[r]        =>  each group g of r has exactly `at_least` picks
    pick[r, g, i] =>  i is delivered by a used route, and finish[i] <= start[r]
    use[r]        =>  finish[item of r] = start[r] + duration[r] <= elapsed
    pick[r, g, i] =>  rank[i] < rank[item of r], if r takes no days and both are in the same loop
    one item per group: an item is picked at most once within r
    every goal is delivered

Applications under way come in as routes that need nothing and take what is left. If nobody knows
how long one still takes, its time is only a minimum. No number of days can then be promised, so
wherever time is minimised, the number of such routes is minimised first.

Items can never support each other in a circle. Going round one, no item is ready before the item
it was made from, and back at the start nothing may have become later. So every route in the circle
takes 0 days. Its items then lie in one loop (strongly connected component) of the graph of such
routes, where the rank would have to rise at every step and still end where it began. Every plan
without a circle has an order that serves as ranks, so nothing valid is lost. Proof:
docs/SCHEDULING_PROPOSAL.md.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

import networkx as nx
from ortools.sat.python import cp_model

from app.engine.objectives import PRIORITIES, BalanceScale, Objective
from app.rules.models import Rule

SAFE_OBJECTIVE = 2**60  # CP-SAT works with 64-bit integers.


class SolverStatus(StrEnum):
    OPTIMAL = "optimal"
    FEASIBLE = "feasible"  # A valid plan, but a better one may exist.
    INFEASIBLE = "infeasible"
    UNKNOWN = "unknown"  # Out of time without a plan. Says nothing about whether one exists.
    MODEL_INVALID = "model_invalid"


STATUS = {
    cp_model.OPTIMAL: SolverStatus.OPTIMAL,
    cp_model.FEASIBLE: SolverStatus.FEASIBLE,
    cp_model.INFEASIBLE: SolverStatus.INFEASIBLE,
    cp_model.UNKNOWN: SolverStatus.UNKNOWN,
    cp_model.MODEL_INVALID: SolverStatus.MODEL_INVALID,
}


@dataclass(frozen=True)
class SolverReport:
    status: SolverStatus  # For the objective itself, not for the tie-breaks.
    tie_breaks_proven: bool
    objective_value: int | None
    objective_bound: int | None  # No plan can be better than this.
    time_limit_seconds: float
    wall_seconds: float = field(compare=False)  # Differs between otherwise identical runs.


@dataclass(frozen=True)
class Selection:
    route_ids: frozenset[str] | None
    report: SolverReport


def select_routes(
    rules: Collection[Rule],
    held: Collection[str],
    goals: Collection[str],
    objective: Objective,
    *,
    time_limit_seconds: float,
    scale: BalanceScale | None = None,
    unknown_times: Collection[str] = (),
) -> Selection:
    """`rules` must be usable routes. `scale` is required for a balanced plan.

    `unknown_times` are the routes whose duration is only a minimum.
    """
    problem = _Problem(rules, held, goals, unknown_times)
    status = SolverStatus.UNKNOWN
    value = bound = chosen = None
    all_proven = True
    used_seconds = 0.0
    stages, main = problem.stages(objective, scale)
    for number, expression in enumerate(stages):
        remaining = time_limit_seconds - used_seconds
        if remaining <= 0:
            all_proven = False
            break
        problem.model.minimize(expression)
        solver = _solver(remaining)
        stage_status = STATUS[solver.solve(problem.model)]
        used_seconds += solver.wall_time
        solved = stage_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        all_proven &= stage_status is SolverStatus.OPTIMAL
        if number == 0:
            status = stage_status
        if number == main and solved:
            value = round(solver.objective_value)
            bound = round(solver.best_objective_bound)
            status = SolverStatus.OPTIMAL if all_proven else SolverStatus.FEASIBLE
        if not solved:
            break  # Keep the plan from the previous stage, if there is one.
        chosen = problem.keep(solver, expression)
    if chosen is not None and value is None:
        status = SolverStatus.FEASIBLE  # Time ran out before the objective itself was reached.
    report = SolverReport(
        status=status,
        tie_breaks_proven=all_proven and chosen is not None,
        objective_value=value,
        objective_bound=bound,
        time_limit_seconds=time_limit_seconds,
        wall_seconds=round(used_seconds, 3),
    )
    return Selection(chosen, report)


def _solver(time_limit_seconds: float) -> cp_model.CpSolver:
    """One worker and a fixed seed, so equal input gives an equal answer unless time runs out."""
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = time_limit_seconds
    return solver


class _Problem:
    def __init__(
        self,
        rules: Collection[Rule],
        held: Collection[str],
        goals: Collection[str],
        unknown_times: Collection[str] = (),
    ) -> None:
        self.model = cp_model.CpModel()
        self.rules = _relevant(rules, held, goals)
        self.unknown_times = [rule.id for rule in self.rules if rule.id in unknown_times]
        self.held = frozenset(held)
        routes_to: dict[str, list[Rule]] = {}
        for rule in self.rules:
            routes_to.setdefault(rule.obtains, []).append(rule)
        # Doing everything one after another always fits, so no useful plan is cut off.
        self.horizon = sum(
            max(rule.duration.days for rule in options) for options in routes_to.values()
        )

        self.elapsed = self._time("elapsed")
        self.use = {rule.id: self.model.new_bool_var(f"use:{rule.id}") for rule in self.rules}
        self.finish = {item: self._time(f"finish:{item}") for item in routes_to}
        self.loops = _same_day_loops(self.rules, self.held)
        self.rank = {
            item: self.model.new_int_var(1, len(loop), f"rank:{item}")
            for item, loop in sorted(self.loops.items())
        }
        self.delivered = {
            item: sum(self.use[rule.id] for rule in options) for item, options in routes_to.items()
        }
        for delivered in self.delivered.values():
            self.model.add(delivered <= 1)
        for rule in self.rules:
            self._add_route(rule)
        for goal in sorted(set(goals) - self.held):
            # A goal without any route makes the model infeasible, which is the honest answer.
            self.model.add(self.delivered.get(goal, 0) == 1)

    def stages(
        self, objective: Objective, scale: BalanceScale | None
    ) -> tuple[list[cp_model.LinearExpr], int]:
        """Minimised in this order. Each stage may not worsen the ones before it.

        Also says which of them is the objective itself.
        """
        measures = {
            "elapsed_days": self.elapsed,
            "cost_paise": sum(self.use[rule.id] * rule.fee.paise for rule in self.rules),
            "visits": sum(self.use[rule.id] * rule.visits.count for rule in self.rules),
        }
        if objective is Objective.BALANCED:
            if scale is None:
                raise ValueError("a balanced plan needs a scale")
            coefficients = self._safe(scale.coefficients())
            weighted = zip(coefficients, measures.values(), strict=True)
            score = sum(coefficient * measure for coefficient, measure in weighted)
            ordered = [score, *measures.values()]
            time_first = 0 if coefficients[0] else 1
        else:
            ordered = [measures[name] for name in PRIORITIES[objective]]
            time_first = PRIORITIES[objective].index("elapsed_days")
        main = 0
        if self.unknown_times:
            ordered.insert(time_first, sum(self.use[rule_id] for rule_id in self.unknown_times))
            main = 1 if time_first == 0 else 0
        actions = sum(self.use.values())
        # Among equal plans, prefer routes whose IDs come first in the alphabet.
        alphabetical = sum(rank * use for rank, use in enumerate(self.use.values()))
        return [*ordered, actions, alphabetical], main

    def keep(self, solver: cp_model.CpSolver, expression: cp_model.LinearExpr) -> frozenset[str]:
        """Record the plan found, and stop later stages from making this stage worse."""
        self.model.add(expression <= solver.value(expression))
        self.model.clear_hints()
        for variable in (self.elapsed, *self.use.values(), *self.finish.values()):
            self.model.add_hint(variable, solver.value(variable))
        return frozenset(rule_id for rule_id, use in self.use.items() if solver.value(use))

    def _add_route(self, rule: Rule) -> None:
        use = self.use[rule.id]
        start = self._time(f"start:{rule.id}")
        end = start + rule.duration.days
        self.model.add(self.finish[rule.obtains] == end).only_enforce_if(use)
        self.model.add(end <= self.elapsed).only_enforce_if(use)

        picks_of: dict[str, list[cp_model.IntVar]] = {}
        for index, group in enumerate(rule.requires):
            picks = []
            for item in sorted(group.items):
                if item not in self.held and item not in self.delivered:
                    continue
                pick = self.model.new_bool_var(f"pick:{rule.id}:{index}:{item}")
                picks.append(pick)
                picks_of.setdefault(item, []).append(pick)
                if item not in self.held:
                    self.model.add(self.delivered[item] == 1).only_enforce_if(pick)
                    self.model.add(self.finish[item] <= start).only_enforce_if(pick)
                    self._add_order(rule, item, pick)
            self.model.add(sum(picks) == group.at_least * use)
        if rule.one_item_per_group:
            for picks in picks_of.values():
                self.model.add(sum(picks) <= 1)

    def _add_order(self, rule: Rule, item: str, pick: cp_model.IntVar) -> None:
        """Where time cannot tell what comes first, the ranks do."""
        same_loop = item in self.loops and self.loops[item] is self.loops.get(rule.obtains)
        if rule.duration.days == 0 and same_loop:
            before, after = self.rank[item], self.rank[rule.obtains]
            self.model.add(before + 1 <= after).only_enforce_if(pick)

    def _time(self, name: str) -> cp_model.IntVar:
        return self.model.new_int_var(0, self.horizon, name)

    def _safe(self, coefficients: tuple[int, ...]) -> tuple[int, ...]:
        """Scale down if the score could overflow. Only happens with extreme fees."""
        largest = (
            self.horizon,
            sum(rule.fee.paise for rule in self.rules),
            sum(rule.visits.count for rule in self.rules),
        )
        top = sum(c * value for c, value in zip(coefficients, largest, strict=True))
        divisor = top // SAFE_OBJECTIVE + 1
        return tuple(max(1, c // divisor) if c else 0 for c in coefficients)


def _same_day_loops(rules: Collection[Rule], held: Collection[str]) -> dict[str, frozenset[str]]:
    """For each item that could be part of a circle within one day: the items of its loop."""
    graph = nx.DiGraph(
        (item, rule.obtains)
        for rule in rules
        if rule.duration.days == 0
        for group in rule.requires
        for item in group.items
        if item not in held
    )
    loops = [frozenset(loop) for loop in nx.strongly_connected_components(graph)]
    return {i: loop for loop in loops for i in loop if len(loop) > 1 or graph.has_edge(i, i)}


def _relevant(
    rules: Collection[Rule], held: Collection[str], goals: Collection[str]
) -> Sequence[Rule]:
    """Only routes that could lead to a goal, in a fixed order."""
    routes_to: dict[str, list[Rule]] = {}
    for rule in rules:
        routes_to.setdefault(rule.obtains, []).append(rule)
    wanted = set(goals) - set(held)
    to_visit = list(wanted)
    while to_visit:
        for rule in routes_to.get(to_visit.pop(), []):
            new = {i for group in rule.requires for i in group.items} - wanted - set(held)
            wanted |= new
            to_visit += new
    return sorted((rule for rule in rules if rule.obtains in wanted), key=lambda rule: rule.id)
