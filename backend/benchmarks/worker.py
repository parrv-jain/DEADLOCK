"""Plans one benchmark problem in one version of the app and prints the measurements as JSON.

Started by `scheduling.py`, once for each problem, so that every run has its own memory figure. The
first argument is the backend folder of the version to test. It must also run with older versions.
"""

import json
import random
import sys
import time
from datetime import date

ROOT, SPEC = sys.argv[1], json.loads(sys.argv[2])
sys.path[:0] = [ROOT, f"{ROOT}/tests"]

import app.engine.optimizer as optimizer  # noqa: E402
from app.engine.case import Case, Mode  # noqa: E402
from app.engine.objectives import Objective  # noqa: E402
from app.engine.planner import PlanOptions, make_plan  # noqa: E402
from app.rules.models import Dataset, Item, Rule, RuleSet  # noqa: E402

TODAY = date(2026, 1, 31)
CAN_TAKE_NO_DAYS = hasattr(optimizer._Problem, "_add_order")


def duration(days: int) -> dict:
    """Older versions counted one day for an immediate result."""
    least = 0 if CAN_TAKE_NO_DAYS else 1
    return {"days": max(days, least), "immediate": days == 0, "basis": "official"}


def route(rule_id: str, obtains: str, groups: list, days: int, fee: int, visits: int) -> Rule:
    source = {"url": "https://example.invalid/x", "title": "Synthetic", "wording": "Synthetic"}
    return Rule.model_validate(
        {
            "id": rule_id, "title": rule_id, "obtains": obtains, "jurisdiction": "national",
            "office": "Office", "requires": [{"items": group} for group in groups],
            "sources": [source | {"checked_on": date(2026, 1, 1)}],
            "fee": {"paise": fee, "basis": "official"}, "duration": duration(days),
            "visits": {"count": visits, "basis": "official"}, "verified_by": "Test",
            "status": "verified",
        }
    )  # fmt: skip


def artificial(items: int, options: int, immediate: float, shape: str, seed: int):
    """`options` routes for each item. `immediate` is the share of routes that take no days.

    layered: a route needs two of the six items before it, so there is no loop.
    looped: a route needs any two items, so nearly everything is one loop. The first route of each
    item needs nothing and is slow and dear, so everything can be reached.
    """
    rng = random.Random(seed)
    rules = []
    for number in range(items):
        for option in range(options):
            if shape == "layered":
                near = list(range(max(0, number - 6), number))
                needs = rng.sample(near, min(2, len(near)))
            else:
                others = [other for other in range(items) if other != number]
                needs = rng.sample(others, 2) if option else []
            days = 0 if rng.random() < immediate else rng.randint(1, 30)
            fee, visits = rng.randint(0, 500) * 100, rng.randint(0, 3)
            if shape == "looped" and not option:
                days, fee, visits = 60 + rng.randint(0, 30), 200_000 + fee, 4
            groups = [[f"DOC_{need}"] for need in needs]
            rules.append(route(f"r{number}_{option}", f"DOC_{number}", groups, days, fee, visits))
    names = [f"DOC_{number}" for number in range(items)]
    catalogue = {name: Item(id=name, name=name, kind="document", form="original") for name in names}
    return RuleSet(Dataset.SYNTHETIC, catalogue, {r.id: r for r in rules}), names[-3:]


def problem():
    """A function that plans once, for all four objectives."""
    options = PlanOptions(time_limit_seconds=SPEC["time_limit"])
    if SPEC["kind"] == "artificial":
        rule_set, goals = artificial(*SPEC["arguments"])
        case, context = Case(goals=frozenset(goals)), {"mode": Mode.DEMO, "today": TODAY}
        return lambda: make_plan(
            rule_set, case, Objective.BALANCED, options=options, max_age_days=90, **context
        )

    from app.schemas.case import CaseState, PlanRequest, Preferences
    from app.services.catalogue import get_catalogue
    from app.services.information import describe_scenario
    from app.services.planning import plan_case

    if SPEC["kind"] == "demonstration":
        catalogue = get_catalogue()
        case = describe_scenario(SPEC["name"], catalogue).case
    else:
        from approved import approved_catalogue  # Test only: no person approved these rules.

        catalogue, case = approved_catalogue(), CaseState(mode=Mode.VERIFIED, **SPEC["case"])
    request = PlanRequest(
        case=case,
        preferences=Preferences(objective=Objective.BALANCED),
        time_limit_seconds=SPEC["time_limit"],
    )
    return lambda: plan_case(request, catalogue).result


def peak_megabytes() -> float:
    if sys.platform != "win32":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ("peak", "now", "a", "b", "c", "d", "e", "f")
        ]

    counters = Counters(cb=ctypes.sizeof(Counters))
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return counters.peak / 2**20


def main() -> None:
    if SPEC["without_order"]:
        optimizer._Problem._add_order = lambda *_: None
    plan = problem()
    runs = []
    for _ in range(SPEC["repeat"]):
        started = time.perf_counter()
        result = plan()
        runs.append(
            {
                "seconds": time.perf_counter() - started,
                "solver_seconds": sum(report.wall_seconds for _, report in result.solver_runs),
            }
        )
    totals = result.plan.totals if result.plan else None
    answer = {
        "runs": runs,
        "outcome": result.outcome,
        "statuses": [report.status for _, report in result.solver_runs],
        "balanced": [totals.elapsed_days, totals.cost_paise, totals.visits] if totals else None,
        "best": [result.balance.best.elapsed_days, result.balance.best.cost_paise,
                 result.balance.best.visits] if result.balance else None,
        "megabytes": peak_megabytes(),
    }  # fmt: skip
    print(json.dumps(answer))


main()
