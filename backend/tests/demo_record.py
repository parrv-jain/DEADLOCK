"""What each demonstration answers, in a form that can be stored and compared.

`fixtures/demonstrations.json` was recorded at commit 5a377f2, before results could come on the same
day. To record it again on purpose: `python -m tests.demo_record` from `backend`.
"""

import json
from pathlib import Path

from app.engine.objectives import Objective
from app.engine.plan_results import Plan
from app.schemas.case import PlanRequest, Preferences
from app.services.catalogue import RuleCatalogue, get_catalogue
from app.services.information import describe_scenario
from app.services.planning import plan_case

RECORD_FILE = Path(__file__).parent / "fixtures" / "demonstrations.json"
RECORDED = (
    "flood", "plan_choices", "shared_prerequisite", "deadlock", "cycle_with_exit",
    "two_deadlocks", "refusal_with_alternative", "eligibility", "draft_only",
)  # fmt: skip


def _plan(plan: Plan) -> dict:
    return {
        "steps": [[s.number, s.route, s.bucket, s.start_day, s.finish_day] for s in plan.steps],
        "totals": [plan.totals.elapsed_days, plan.totals.cost_paise, plan.totals.visits],
        "best_for": list(plan.best_for),
    }


def answers(scenario_id: str, catalogue: RuleCatalogue) -> dict:
    case = describe_scenario(scenario_id, catalogue).case
    found = {}
    for objective in Objective:
        request = PlanRequest(case=case, preferences=Preferences(objective=objective))
        result = plan_case(request, catalogue).result
        plans = [result.plan, *result.alternatives] if result.plan else []
        found[objective.value] = {
            "outcome": result.outcome,
            "plans": [_plan(plan) for plan in plans],
            "blocked": {
                goal.item: goal.reason for goal in result.analysis.goals if goal.reason is not None
            },
            "deadlocks": [list(deadlock.items) for deadlock in result.analysis.deadlocks],
        }
    return found


if __name__ == "__main__":
    record = {name: answers(name, get_catalogue()) for name in RECORDED}
    RECORD_FILE.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
