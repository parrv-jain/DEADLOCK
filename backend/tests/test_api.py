"""The API over HTTP, with the real rule files and the real solver. No database is used."""

import json
import logging
import re
from threading import BoundedSemaphore

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.errors import RequestGuard
from app.api.examples import EVENT_EXAMPLES, EXAMPLES_FILE, MODEL_ANSWER, REQUESTS
from app.config import TEST_SCENARIOS_DIR, Settings
from app.db import session as database
from app.engine.case import Mode
from app.export_openapi import (
    OPENAPI_FILE,
    TYPES_FILE,
    RecordedModel,
    build_examples,
    to_text,
    to_typescript,
)
from app.extraction.limits import Limits
from app.main import app
from app.rules.loader import load_rules
from app.services import planning
from app.services.catalogue import SYNTHETIC_TODAY, _named, get_catalogue
from app.services.extraction import Assistant, get_assistant

client = TestClient(app)
FLOOD_GOALS = [
    "EX_ADDRESS_LETTER",
    "EX_BANK_BOOKLET",
    "EX_BIRTH_RECORD",
    "EX_CITIZEN_CARD",
    "EX_TRAVEL_PERMIT",
]

# No application without a known end, so the days are not just a minimum.
EXACT = {"before_is_minimum": False, "after_is_minimum": False}


def post(path: str, body: dict, status: int = 200) -> dict:
    response = client.post(f"/api/v1/{path}", json=body)
    assert response.status_code == status, response.text
    return response.json()


def get(path: str, status: int = 200) -> dict:
    response = client.get(f"/api/v1/{path}")
    assert response.status_code == status, response.text
    return response.json()


def demo(scenario_id: str, **changes) -> dict:
    return get(f"scenarios/{scenario_id}")["case"] | changes


def plan(case: dict, objective: str = "fastest", **more) -> dict:
    return post("plan", {"case": case, "preferences": {"objective": objective}, **more})


def replan(case: dict, event: dict, objective: str = "fastest", **more) -> dict:
    body = {"case": case, "preferences": {"objective": objective}, "event": event, **more}
    return post("replan", body)


def routes(response: dict) -> list[str]:
    return [step["route"] for step in response["result"]["plan"]["steps"]]


def problems(body: dict, path: str = "plan", status: int = 422) -> str:
    error = post(path, body, status)["error"]
    return " | ".join([error["code"], *(f"{d['field']}: {d['message']}" for d in error["details"])])


# Information


def test_health_needs_no_database(monkeypatch: pytest.MonkeyPatch):
    def no_database():
        raise database.DatabaseNotConfigured

    monkeypatch.setattr(database, "get_engine", no_database)
    health = get("health")
    assert health["status"] == "ok"
    counts = health["official_rules"]
    assert counts == {
        "total": 35,
        "verified": 2,
        "draft": 25,
        "review_ready": 8,
        "stale": 0,
        "rejected": 2,
    }
    assert plan(demo("flood"))["result"]["outcome"] == "complete"
    setup_health = client.get("/health")
    assert (setup_health.status_code, setup_health.json()["database"]) == (503, "not_configured")


def test_document_catalogue():
    catalogue = get("documents")
    assert (catalogue["mode"], catalogue["dataset"]) == ("verified", "official")
    pan = next(item for item in catalogue["documents"] if item["id"] == "PAN_CARD")
    assert pan["name"] == "PAN card" and pan["description"] and pan["is_goal"]
    assert pan["verified_routes"] == 0 and pan["unverified_routes"] > 0
    assert "DISASTER_RELIEF" in catalogue["goals"]
    assert "PASSPORT" not in catalogue["goals"]  # No route is known.
    assert catalogue["evidence"]
    assert {question["answer"] for question in catalogue["questions"]} == {"yes_no", "number"}
    assert catalogue["objectives"] == ["fastest", "cheapest", "fewest_visits", "balanced"]
    synthetic = get("documents?mode=demo&scenario_id=flood")
    assert synthetic["dataset"] == "synthetic"
    assert all(item["id"].startswith("EX_") for item in synthetic["documents"])


def test_rules_show_status_and_sources_but_no_names():
    listing = get("rules")
    assert len(listing["rules"]) == listing["counts"]["total"] == 35
    assert len(listing["rejected"]) == listing["counts"]["rejected"] == 2
    for rule in listing["rules"]:
        assert rule["status"] in ("draft", "review_ready", "verified")
        assert rule["usable_in_plans"] is (rule["status"] == "verified")
        assert (rule["verified_on"] is None) == (rule["status"] != "verified")
        assert all(source["url"].startswith("https://") for source in rule["sources"])
        assert "verified_by" not in rule
    only_pan = get("rules?obtains=PAN_CARD")
    assert {rule["obtains"] for rule in only_pan["rules"]} == {"PAN_CARD"}
    assert only_pan["counts"]["total"] == 35
    ready = get("rules?status=review_ready")["rules"]
    assert len(ready) == 8 and {rule["status"] for rule in ready} == {"review_ready"}
    verified = get("rules?status=verified")["rules"]
    assert {rule["id"] for rule in verified} == {"aadhaar_download", "aadhaar_order_pvc_card"}
    demo_rules = get("rules?mode=demo&scenario_id=flood")["rules"]
    assert all(rule["verified_on"] == "2026-01-01" for rule in demo_rules)


def test_every_scenario_loads_and_every_suggested_event_works():
    listing = get("scenarios")
    assert listing["dataset"] == "synthetic" and "not real" in listing["notice"]
    assert len(listing["scenarios"]) >= 8
    for summary in listing["scenarios"]:
        scenario = get(f"scenarios/{summary['id']}")
        assert scenario["case"]["scenario_id"] == summary["id"]
        assert scenario["catalogue"]["dataset"] == "synthetic" and scenario["rules"]
        body = {"case": scenario["case"], "preferences": scenario["preferences"]}
        assert post("plan", body)["result"]["dataset"] == "synthetic"
        for suggestion in scenario["suggested_events"]:
            changes = post("replan", body | {"event": suggestion["event"]})["changes"]
            assert changes["notifications"], suggestion["label"]


def test_demonstrations_have_names_for_people_and_keep_the_rules_of_the_engine_tests():
    for summary in get("scenarios")["scenarios"]:
        scenario = get(f"scenarios/{summary['id']}")
        catalogue = scenario["catalogue"]
        shown = [item["name"] for item in catalogue["documents"] + catalogue["evidence"]]
        shown += [rule[key] for rule in scenario["rules"] for key in ("title", "office")]
        shown += [summary["description"], *(e["label"] for e in scenario["suggested_events"])]
        assert not [text for text in shown if re.search(r"DOC_|EVIDENCE_|Synthetic|Office A", text)]

    named = get_catalogue().load(Mode.DEMO, "deadlock").rule_set
    plain = load_rules(TEST_SCENARIOS_DIR / "deadlock.yaml", SYNTHETIC_TODAY)
    for key, rule in plain.rules.items():
        assert named.rules[key].title != rule.title
        same = {"title": rule.title, "office": rule.office}
        assert named.rules[key].model_copy(update=same) == rule


def test_a_name_for_something_that_does_not_exist_is_refused():
    scenario = get_catalogue().scenario("deadlock").model_copy(update={"names": {"DOC_Z": "Z"}})
    with pytest.raises(ValueError, match="DOC_Z"):
        _named(scenario)


# Analysis


def test_analysis_of_a_solvable_case():
    response = post("analyse", {"case": demo("flood")})
    analysis = response["analysis"]
    assert analysis["all_goals_achievable"] is True
    assert analysis["ready_routes"] == ["loss_report_online"]
    assert analysis["recoverable"][0] == "EX_LOSS_REPORT"
    assert "synthetic" in analysis["notices"][0].lower()
    ids = {node["id"] for node in response["graph"]["nodes"]}
    assert all({edge["source"], edge["target"]} <= ids for edge in response["graph"]["edges"])
    assert {"item", "route", "group", "goal"} <= {n["type"] for n in response["graph"]["nodes"]}


def test_analysis_of_a_genuine_deadlock():
    response = post("analyse", {"case": demo("deadlock")})
    (deadlock,) = response["analysis"]["deadlocks"]
    assert deadlock["items"] == ["DOC_A", "DOC_B"] and deadlock["explanation"]
    assert response["analysis"]["ready_routes"] == []
    for goal in response["analysis"]["goals"]:
        assert (goal["status"], goal["reason"]) == ("blocked", "circular")
        assert goal["unlock_options"]["sets"]
    assert any(node["in_deadlock"] for node in response["graph"]["nodes"])


def test_analysis_without_goals_covers_everything():
    response = post("analyse", {"case": demo("flood", goals=[])})
    assert response["analysis"]["all_goals_achievable"] is None
    assert response["graph"]["nodes"]


# Plans


def test_successful_plan_has_everything_the_dashboard_needs():
    response = plan(demo("flood"))
    result, board = response["result"], response["board"]
    assert (result["outcome"], result["mode"], result["dataset"]) == (
        "complete",
        "demo",
        "synthetic",
    )
    assert board["do_now"] == ["loss_report_online"]
    assert board["do_next"] == routes(response)[1:]
    assert board["on_hold"] == []
    assert result["plan"]["totals"] == {"elapsed_days": 32, "cost_paise": 230000, "visits": 5}
    assert result["plan"]["solver"]["status"] == "optimal"
    assert result["plan"]["estimated"] == ["elapsed_days", "cost_paise", "visits"]
    step = result["plan"]["steps"][1]
    assert (step["start_day"], step["finish_day"]) == (1, 3)
    assert step["sources"][0]["url"].startswith("https://examplia.example.invalid")
    assert step["rule_status"] == "verified"
    assert result["assumptions"] and result["notices"]
    assert response["history"]["applications"] == []


@pytest.mark.parametrize(
    ("objective", "route", "totals"),
    [
        ("fastest", "c_fast", [7, 217000, 6]),
        ("cheapest", "c_cheap", [35, 17000, 5]),
        ("fewest_visits", "c_no_visit", [25, 167000, 3]),
        ("balanced", "c_balanced", [13, 67000, 4]),
    ],
)
def test_objectives_and_alternatives(objective: str, route: str, totals: list[int]):
    result = plan(demo("plan_choices"), objective)["result"]
    assert result["objective"] == objective
    assert route in [step["route"] for step in result["plan"]["steps"]]
    assert list(result["plan"]["totals"].values()) == totals
    assert len(result["alternatives"]) == 2
    assert all(option["trade_off"] for option in result["alternatives"])


def test_weights_reach_the_optimiser():
    preferences = {"objective": "balanced", "weights": {"time": 0, "cost": 1, "visits": 0}}
    response = post("plan", {"case": demo("plan_choices"), "preferences": preferences})
    assert "c_cheap" in routes(response)


def test_partial_and_blocked_plans_explain_themselves():
    partial = plan(demo("two_deadlocks"))
    assert partial["result"]["outcome"] == "partial"
    assert partial["result"]["plan"]["is_complete"] is False
    assert partial["result"]["goals_blocked"] == ["DOC_A", "DOC_B", "DOC_C", "DOC_D", "DOC_E"]
    assert [entry["item"] for entry in partial["board"]["on_hold"]] == (
        partial["result"]["goals_blocked"]
    )
    blocked = plan(demo("deadlock"))
    assert (blocked["result"]["outcome"], blocked["result"]["plan"]) == ("blocked", None)
    assert blocked["board"]["on_hold"][0]["reason"] == "circular"
    assert blocked["board"]["on_hold"][0]["unlock_options"]["sets"]


def test_refused_routes_are_never_used():
    response = plan(demo("plan_choices", refused_routes=["c_fast"]))
    every_plan = [response["result"]["plan"], *response["result"]["alternatives"]]
    assert all(step["route"] != "c_fast" for option in every_plan for step in option["steps"])


def test_verified_mode_has_no_verified_rules_yet():
    response = plan({"mode": "verified", "goals": ["PAN_CARD"], "facts": {"HAS_PAN": True}})
    result = response["result"]
    assert (result["outcome"], result["plan"], result["dataset"]) == ("blocked", None, "official")
    (entry,) = response["board"]["on_hold"]
    assert entry["reason"] == "no_verified_route" and entry["unverified_leads"]
    assert "does not mean that recovery is impossible" in entry["explanation"]


def test_solver_timeout_is_an_answer_and_not_an_error():
    result = plan(demo("flood"), time_limit_seconds=1e-9)["result"]
    assert (result["outcome"], result["plan"], result["goals_blocked"]) == ("time_limit", None, [])
    assert {report["status"] for _, report in result["solver_runs"]} == {"unknown"}


def test_client_cannot_raise_the_time_limit(monkeypatch: pytest.MonkeyPatch):
    settings = Settings(solver_time_limit_seconds=1.5)
    monkeypatch.setattr(planning, "get_settings", lambda: settings)
    solver = plan(demo("deadlock", held=["DOC_A"]), time_limit_seconds=60)["result"]["plan"]
    assert solver["solver"]["time_limit_seconds"] == 0.5  # Shared by three runs.


# Replanning


def test_refusal_switches_route_and_reports_the_difference():
    response = replan(demo("flood"), {"type": "route_refused", "route": "birth_record_express"})
    changes = response["changes"]
    assert [(a["route"], a["reason"]) for a in changes["removed_actions"]] == [
        ("birth_record_express", "refused")
    ]
    assert [action["route"] for action in changes["added_actions"]] == ["birth_record_by_post"]
    assert changes["remaining_days"] == EXACT | {"before": 32, "after": 45, "change": 13}
    assert changes["remaining_cost_paise"]["change"] == -45000
    assert changes["remaining_visits"] == EXACT | {"before": 5, "after": 4, "change": -1}
    assert changes["same_goals_planned"] is True
    assert response["case"]["refused_routes"] == ["birth_record_express"]
    old_steps = response["previous"]["plan"]["steps"]
    assert "birth_record_express" in [step["route"] for step in old_steps]


def test_whole_story_from_refusal_to_new_evidence():
    start = demo("flood")
    refused = replan(start, {"type": "route_refused", "route": "citizen_card_interview"})
    assert refused["result"]["outcome"] == "partial"
    assert set(refused["changes"]["goals_blocked"]) == set(FLOOD_GOALS) - {"EX_BIRTH_RECORD"}
    assert refused["changes"]["same_goals_planned"] is False
    reasons = {a["route"]: a["reason"] for a in refused["changes"]["removed_actions"]}
    assert reasons["citizen_card_interview"] == "refused"
    assert reasons["bank_booklet_reissue"] == "blocked"
    card = next(e for e in refused["board"]["on_hold"] if e["item"] == "EX_CITIZEN_CARD")
    assert card["reason"] == "missing_prerequisite"  # Not a deadlock: evidence would open it.
    assert ["EX_NEIGHBOUR_STATEMENT"] in card["unlock_options"]["sets"]

    found = replan(refused["case"], {"type": "item_found", "item": "EX_NEIGHBOUR_STATEMENT"})
    assert found["result"]["outcome"] == "complete"
    assert set(found["changes"]["goals_unlocked"]) == set(FLOOD_GOALS) - {"EX_BIRTH_RECORD"}
    assert "address_letter_with_witness" in routes(found)
    assert "citizen_card_interview" not in routes(found)  # Still refused.
    assert found["case"]["facts"] == start["facts"]


def test_refusing_every_way_out_leaves_a_genuine_deadlock():
    case = demo("flood", refused_routes=["citizen_card_interview"])
    event = {"type": "route_refused", "route": "address_letter_with_witness"}
    response = replan(case, event)
    card = next(e for e in response["board"]["on_hold"] if e["item"] == "EX_CITIZEN_CARD")
    assert card["reason"] == "circular" and card["deadlocks"]

    found = replan(response["case"], {"type": "item_found", "item": "EX_BANK_BOOKLET"})
    assert found["result"]["outcome"] == "complete"
    assert found["changes"]["goals_reached"] == ["EX_BANK_BOOKLET"]
    assert "address_letter_from_bank" in routes(found)


def test_recovered_document_is_history_and_not_remaining_work():
    before = plan(demo("flood"))
    event = {"type": "item_recovered", "item": "EX_LOSS_REPORT", "route": "loss_report_online"}
    first = replan(before["case"], event)
    assert routes(first) == routes(before)[1:]
    assert first["board"]["do_now"] == ["birth_record_express"]
    assert first["changes"]["removed_actions"][0]["reason"] == "already_held"
    assert first["changes"]["order_changed"] is False
    moved = {action["route"]: action for action in first["changes"]["moved_actions"]}
    assert moved["birth_record_express"]["start_day_after"] == 0
    assert first["history"]["applications"][0]["days"] == {"value": 1, "basis": "from_rule"}

    event = {
        "type": "item_recovered",
        "item": "EX_BIRTH_RECORD",
        "route": "birth_record_express",
        "paid_paise": 60000,
        "visits": 2,
        "days": 5,
    }
    second = replan(first["case"], event)
    history = second["history"]
    assert (history["paid_paise"], history["visits"], history["processing_days"]) == (60000, 2, 6)
    assert second["result"]["plan"]["totals"]["cost_paise"] == 180000  # 230000 less the 50000 fee.
    assert second["changes"]["goals_reached"] == ["EX_BIRTH_RECORD"]
    assert not {"EX_LOSS_REPORT", "EX_BIRTH_RECORD"} & {
        step["obtains"] for step in second["result"]["plan"]["steps"]
    }


def test_money_spent_on_a_refused_application_is_unknown_unless_reported():
    event = {"type": "route_refused", "route": "birth_record_express"}
    silent = replan(demo("flood"), event)["history"]
    assert silent["applications"][0]["paid_paise"] == {"value": None, "basis": "unknown"}
    assert silent["has_unknown_values"] is True
    told = replan(demo("flood"), event | {"paid_paise": 50000, "visits": 1, "days": 2})["history"]
    assert (told["paid_paise"], told["has_unknown_values"]) == (50000, False)


def test_recovering_the_last_goal_leaves_nothing_to_do():
    case = demo("deadlock", held=["DOC_A"], goals=["DOC_B"])
    response = replan(case, {"type": "item_recovered", "item": "DOC_B"})
    assert (response["result"]["outcome"], response["result"]["plan"]) == ("nothing_to_do", None)
    assert response["changes"]["remaining_days"]["after"] == 0
    assert response["changes"]["goals_reached"] == ["DOC_B"]


def test_corrected_answer_goals_and_preferences():
    age = replan(demo("flood"), {"type": "fact_corrected", "fact": "EX_AGE_YEARS", "value": 17})
    assert age["changes"]["goals_blocked"] == ["EX_TRAVEL_PERMIT"]
    assert age["changes"]["removed_actions"][0]["reason"] == "not_available"
    assert age["board"]["on_hold"][0]["reason"] == "not_eligible"

    fact = {"type": "fact_corrected", "fact": "EX_AGE_YEARS", "value": None}
    withdrawn = replan(demo("flood"), fact)
    assert "EX_AGE_YEARS" not in withdrawn["case"]["facts"]
    assert withdrawn["board"]["on_hold"][0]["reason"] == "eligibility_unknown"

    goals = replan(demo("flood"), {"type": "goals_changed", "goals": ["EX_BIRTH_RECORD"]})
    assert "EX_TRAVEL_PERMIT" in goals["changes"]["goals_dropped"]
    assert {a["reason"] for a in goals["changes"]["removed_actions"]} == {"not_needed"}

    event = {"type": "preferences_changed", "preferences": {"objective": "cheapest"}}
    cheaper = replan(demo("plan_choices"), event)
    assert cheaper["preferences"]["objective"] == cheaper["result"]["objective"] == "cheapest"
    assert cheaper["changes"]["removed_actions"][0]["reason"] == "replaced"


def test_event_that_changes_nothing_says_so():
    response = replan(demo("plan_choices"), {"type": "route_refused", "route": "c_cheap"})
    assert [note["kind"] for note in response["changes"]["notifications"]] == ["no_change"]


def test_timeout_while_replanning_is_not_a_dead_end():
    event = {"type": "route_refused", "route": "c_fast"}
    response = replan(demo("plan_choices"), event, time_limit_seconds=1e-9)
    assert response["result"]["outcome"] == "time_limit"
    assert response["changes"]["remaining_days"] == EXACT | {
        "before": None,
        "after": None,
        "change": None,
    }
    assert response["changes"]["goals_blocked"] == []
    assert [note["kind"] for note in response["changes"]["notifications"]] == ["no_plan"]


def test_same_request_gives_the_same_answer():
    def without_time(value):
        return {k: v for k, v in value.items() if k != "wall_seconds"}

    texts = [
        json.dumps(json.loads(json.dumps(plan(demo("flood"))), object_hook=without_time))
        for _ in range(2)
    ]
    assert texts[0] == texts[1]


# Errors


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"held": ["DOC_Z"]}, "case.held: unknown item DOC_Z"),
        ({"goals": ["DOC_Z"]}, "case.goals: unknown item DOC_Z"),
        ({"goals": []}, "case.goals: choose at least one goal"),
        ({"goals": ["FACT_NUMBER_A"]}, "case.goals: FACT_NUMBER_A is a fact"),
        ({"facts": {"FACT_YES_NO_A": 3}}, "case.facts: FACT_YES_NO_A needs true or false"),
        ({"facts": {"FACT_NUMBER_A": True}}, "case.facts: FACT_NUMBER_A needs a whole number"),
        ({"facts": {"FACT_NUMBER_A": -1}}, "greater than or equal to 0"),
        ({"facts": {"FACT_NUMBER_A": "17"}}, "invalid_request"),
        ({"facts": {"FACT_NUMBER_A": 123456789012}}, "less than or equal to 999"),
        ({"refused_routes": ["ghost"]}, "case.refused_routes: unknown rule ghost"),
        ({"jurisdiction": "mumbai"}, "case.jurisdiction: Input should be 'national' or 'delhi'"),
        ({"mode": "both"}, "case.mode: Input should be 'verified' or 'demo'"),
        ({"mode": "verified"}, "verified mode uses the real rules"),
        ({"scenario_id": None}, "demo mode needs a scenario_id"),
        ({"goals": ["PAN_CARD"]}, "case.goals: unknown item PAN_CARD"),  # Real item, demo rules.
        ({"held": ["1234 5678 9012"]}, "case.held[0]: String should match pattern"),
        ({"aadhaar": "x"}, "case.aadhaar: Extra inputs are not permitted"),
        ({"history": [{"route": "ghost", "result": "refused"}]}, "history[0].route: unknown route"),
        ({"history": [{"route": "a_child", "result": "recovered"}]}, "must be in case.held"),
        ({"history": [{"route": "a_child", "result": "refused"}]}, "in case.refused_routes"),
    ],
)
def test_invalid_cases(changes: dict, expected: str):
    assert expected in problems({"case": demo("eligibility") | changes})


def test_real_and_synthetic_data_never_mix():
    case = {"mode": "verified", "goals": ["EX_CITIZEN_CARD"]}
    assert "unknown item EX_CITIZEN_CARD" in problems({"case": case})
    assert get("documents?scenario_id=flood", 422)["error"]["code"] == "invalid_case"
    assert get("rules?mode=demo", 422)["error"]["details"][0]["field"] == "scenario_id"


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ({"type": "route_refused", "route": "ghost"}, "event.route: unknown route ghost"),
        ({"type": "item_found", "item": "EX_GHOST"}, "event.item: unknown item EX_GHOST"),
        ({"type": "item_found", "item": "EX_AGE_YEARS"}, "is a question; use fact_corrected"),
        (
            {"type": "item_recovered", "item": "EX_BANK_BOOKLET", "route": "loss_report_online"},
            "event.route: loss_report_online does not lead to EX_BANK_BOOKLET",
        ),
        (
            {"type": "item_recovered", "item": "EX_BANK_BOOKLET", "paid_paise": 5},
            "need a route",
        ),
        ({"type": "fact_corrected", "fact": "EX_LOSS_REPORT", "value": True}, "not a known quest"),
        ({"type": "fact_corrected", "fact": "EX_AGE_YEARS", "value": True}, "needs a whole number"),
        ({"type": "goals_changed", "goals": []}, "at least 1 item"),
        ({"type": "exploded"}, "event: Input tag 'exploded'"),
    ],
)
def test_invalid_events(event: dict, expected: str):
    assert expected in problems({"case": demo("flood"), "event": event}, "replan")


def test_events_that_already_happened():
    case = demo("flood", held=["EX_LOSS_REPORT"], refused_routes=["birth_record_express"])

    def replanned(**event) -> str:
        return problems({"case": case, "event": event}, "replan")

    assert "already held" in replanned(type="item_found", item="EX_LOSS_REPORT")
    assert "already marked" in replanned(type="route_refused", route="birth_record_express")
    assert "was refused" in replanned(
        type="item_recovered", item="EX_BIRTH_RECORD", route="birth_record_express"
    )


def test_invalid_preferences():
    case = demo("flood")
    assert "preferences.objective" in problems({"case": case, "preferences": {"objective": "best"}})
    zero = {"objective": "balanced", "weights": {"time": 0, "cost": 0, "visits": 0}}
    assert "at least one weight" in problems({"case": case, "preferences": zero})
    assert "time_limit_seconds" in problems({"case": case, "time_limit_seconds": 0})


def test_malformed_and_unknown_requests():
    broken = client.post(
        "/api/v1/plan", content=b'{"case": ', headers={"Content-Type": "application/json"}
    )
    assert (broken.status_code, broken.json()["error"]["code"]) == (422, "invalid_request")
    assert client.post("/api/v1/plan").status_code == 422
    assert get("scenarios/ghost", 404)["error"]["code"] == "unknown_scenario"
    case = {"mode": "demo", "scenario_id": "ghost", "goals": ["DOC_A"]}
    assert problems({"case": case}, status=404) == "unknown_scenario"
    assert get("nothing", 404)["error"]["code"] == "not_found"
    response = client.get("/api/v1/plan")
    assert (response.status_code, response.headers["allow"]) == (405, "POST")


def test_large_requests_are_refused():
    big = b'{"x": "' + b"a" * 70_000 + b'"}'
    announced = client.post("/api/v1/plan", content=big)
    unannounced = client.post(
        "/api/v1/plan",
        content=(big[i : i + 9000] for i in range(0, len(big), 9000)),
        headers={"Content-Type": "application/json"},
    )
    for response in (announced, unannounced):
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "request_too_large"


def test_unexpected_errors_reveal_nothing(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    secret = "secret user text"

    def broken(*_, **__):
        raise RuntimeError(secret)

    monkeypatch.setattr(planning, "make_plan", broken)
    with caplog.at_level(logging.ERROR, logger="deadlock.api"):
        response = client.post(
            "/api/v1/plan",
            json={"case": demo("flood")},
            headers={"Origin": "http://localhost:3000"},
        )
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Something went wrong on our side.",
        "details": [],
    }
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "RuntimeError" in caplog.text and secret not in caplog.text


def test_too_many_plans_at_once(monkeypatch: pytest.MonkeyPatch):
    busy = BoundedSemaphore(1)
    busy.acquire()
    monkeypatch.setattr(planning, "_slots", lambda: busy)
    monkeypatch.setattr(planning, "SECONDS_TO_WAIT_FOR_A_SLOT", 0)
    response = client.post("/api/v1/plan", json={"case": demo("flood")})
    assert (response.status_code, response.json()["error"]["code"]) == (503, "busy")
    assert response.headers["retry-after"] == "5"


def test_slots_are_given_back_after_an_error(monkeypatch: pytest.MonkeyPatch):
    slots = BoundedSemaphore(1)
    monkeypatch.setattr(planning, "_slots", lambda: slots)
    problems({"case": demo("flood", goals=[])})
    assert plan(demo("flood"))["result"]["outcome"] == "complete"


# Configuration and specification


def test_cors_allows_only_configured_origins():
    def preflight(origin: str):
        headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
        return client.options("/api/v1/plan", headers=headers).headers

    assert preflight("http://localhost:3000")["access-control-allow-origin"] == (
        "http://localhost:3000"
    )
    assert "access-control-allow-origin" not in preflight("https://evil.example")


def test_origins_come_from_the_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example, http://localhost:3000")
    assert Settings().cors_origins == ("https://a.example", "http://localhost:3000")
    for wrong in ("*", "https://a.example/", "https://a.example/app"):
        monkeypatch.setenv("CORS_ORIGINS", wrong)
        with pytest.raises(ValidationError):
            Settings()


def test_guard_is_installed():
    assert RequestGuard in [middleware.cls for middleware in app.user_middleware]


def test_openapi_file_and_examples_are_up_to_date():
    hint = "run: python -m app.export_openapi"
    assert EXAMPLES_FILE.read_text(encoding="utf-8") == to_text(build_examples()), hint
    assert OPENAPI_FILE.read_text(encoding="utf-8") == to_text(app.openapi()), hint
    assert TYPES_FILE.read_text(encoding="utf-8") == to_typescript(app.openapi()), hint


def test_documented_examples_work():
    model = RecordedModel(json.dumps(MODEL_ANSWER))
    assistant = Assistant(True, model, Limits(per_minute=10, at_once=1), max_characters=2_000)
    app.dependency_overrides[get_assistant] = lambda: assistant
    for path, body in REQUESTS.items():
        post(path, body)
    for example in EVENT_EXAMPLES.values():
        post("replan", example["value"])


def test_scenarios_come_only_from_synthetic_files():
    source = get_catalogue()
    for scenario in source.scenarios():
        case = scenario.case()
        assert source.load(case.mode, scenario.id).rule_set.dataset == "synthetic"


# Results that come on the same day


def places(response: dict) -> dict[str, tuple[int, int, int]]:
    steps = response["result"]["plan"]["steps"]
    return {s["route"]: (s["start_day"], s["order_in_day"], s["finish_day"]) for s in steps}


def test_same_day_steps_over_http():
    response = plan(demo("same_day"))
    assert places(response) == {
        "phone_number_at_shop": (0, 1, 0),
        "digital_identity_by_phone": (0, 2, 0),
        "address_download": (0, 3, 0),
        "birth_record_download": (0, 3, 0),
        "citizen_card_express": (0, 4, 3),
        "digital_card_activation": (3, 1, 3),
    }
    result = response["result"]
    assert result["plan"]["totals"]["elapsed_days"] == 3
    assert result["plan"]["stages"][2] == {
        "start_day": 0,
        "order_in_day": 3,
        "routes": ["address_download", "birth_record_download"],
    }
    # The identity and the birth record could open each other at once. That is no plan.
    assert "digital_identity_by_record" not in places(response)
    assert response["board"]["do_now"] == ["phone_number_at_shop"]


def test_replanning_with_same_day_steps():
    case = demo("same_day")
    refused = replan(case, {"type": "route_refused", "route": "phone_number_at_shop"})
    assert places(refused)["address_download"] == (4, 2, 4)
    assert refused["changes"]["remaining_days"] == EXACT | {"before": 3, "after": 7, "change": 4}

    done = {"type": "item_recovered", "item": "EX_PHONE_NUMBER", "route": "phone_number_at_shop"}
    after = replan(case, done)
    assert after["board"]["do_now"] == ["digital_identity_by_phone"]
    assert places(after)["digital_identity_by_phone"] == (0, 1, 0)
    # The work of that day is behind the person: a visit and Rs 100, and a known 0 days.
    (past,) = after["history"]["applications"]
    assert past["days"] == {"value": 0, "basis": "from_rule"}
    assert (after["history"]["paid_paise"], after["history"]["visits"]) == (10000, 1)
    assert after["history"]["has_unknown_values"] is False
    assert after["result"]["plan"]["totals"]["cost_paise"] == 90000
    moved = {m["route"]: m for m in after["changes"]["moved_actions"]}
    download = moved["address_download"]
    assert (download["order_in_day_before"], download["order_in_day_after"]) == (3, 2)
    assert download["start_day_before"] == download["start_day_after"] == 0


def test_a_refused_only_way_in_leaves_a_deadlock_without_any_time():
    """Two immediate downloads that need each other are still a deadlock, not a free plan."""
    case = demo("same_day", refused_routes=["digital_identity_by_phone"])
    result = plan(case)["result"]
    assert (result["outcome"], result["plan"]) == ("blocked", None)
    (deadlock,) = result["analysis"]["deadlocks"]
    assert deadlock["items"] == ["EX_DIGITAL_BIRTH_RECORD", "EX_DIGITAL_IDENTITY"]


def test_a_plan_without_days_and_every_objective():
    goals = ["EX_DIGITAL_ADDRESS", "EX_DIGITAL_BIRTH_RECORD"]
    case = demo("same_day", goals=goals, held=["EX_PHONE_NUMBER"])
    for objective in ("fastest", "cheapest", "fewest_visits", "balanced"):
        found = plan(case, objective)["result"]["plan"]
        assert found["totals"] == {"elapsed_days": 0, "cost_paise": 0, "visits": 0}
        assert found["solver"]["status"] == "optimal"
