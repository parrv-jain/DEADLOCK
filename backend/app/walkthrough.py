"""Plan, refuse, replan and compare, against a running server: python -m app.walkthrough [URL]"""

import json
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.engine.explain import rupees


def call(base: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = Request(f"{base}/api/v1/{path}", data, {"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        print(f"\n{request.get_method()} /api/v1/{path} -> {response.status}")
        return json.load(response)


def show_plan(response: dict[str, Any]) -> None:
    result, board = response["result"], response["board"]
    print(f"  {result['outcome'].upper()}: {result['headline']}")
    if plan := result["plan"]:
        for step in plan["steps"]:
            column = "DO NOW " if step["route"] in board["do_now"] else "DO NEXT"
            print(f"  {column} day {step['start_day']:>2}-{step['finish_day']:<2} {step['title']}")
        totals = plan["totals"]
        print(
            f"  Total: {totals['elapsed_days']} days, {rupees(totals['cost_paise'])}, "
            f"office visits: {totals['visits']}. Solver: {plan['solver']['status']}"
        )
    for entry in board["on_hold"]:
        print(f"  ON HOLD {entry['name']}: {entry['explanation']}")
    for number, option in enumerate(result["alternatives"], start=1):
        print(f"  Alternative {number}: {option['trade_off']}")


def show_changes(response: dict[str, Any]) -> None:
    print("  What changed:")
    for notification in response["changes"]["notifications"]:
        print(f"    [{notification['kind']}] {notification['text']}")


def main() -> int:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
    try:
        _run(base)
    except HTTPError as error:
        print(f"The server answered {error.code}: {error.read().decode()}", file=sys.stderr)
        return 1
    except URLError as error:
        print(f"No answer from {base}: {error.reason}. Is the server running?", file=sys.stderr)
        return 1
    return 0


def _run(base: str) -> None:
    health = call(base, "health")
    print(f"  {health['status']}, official rules: {health['official_rules']}")

    scenario = call(base, "scenarios/flood")
    print(f"  {scenario['title']}: {scenario['description']}")
    print(f"  {scenario['catalogue']['notice']}")
    state = {"case": scenario["case"], "preferences": scenario["preferences"]}

    analysis = call(base, "analyse", {"case": state["case"]})["analysis"]
    print(f"  Every goal within reach: {analysis['all_goals_achievable']}")
    print(f"  Usable right now: {', '.join(analysis['ready_routes'])}")
    for cycle in analysis["cycles"]:
        print(f"  Loop ({cycle['status']}): {cycle['explanation']}")

    show_plan(call(base, "plan", state))

    for text, event in (
        (
            "The registry refuses the express request",
            {"type": "route_refused", "route": "birth_record_express"},
        ),
        (
            "The interview is refused as well",
            {"type": "route_refused", "route": "citizen_card_interview"},
        ),
        (
            "A neighbour signs a statement",
            {"type": "item_found", "item": "EX_NEIGHBOUR_STATEMENT"},
        ),
    ):
        print(f"\n--- {text} ---")
        response = call(base, "replan", state | {"event": event})
        show_changes(response)
        show_plan(response)
        state = {"case": response["case"], "preferences": response["preferences"]}


if __name__ == "__main__":
    sys.exit(main())
