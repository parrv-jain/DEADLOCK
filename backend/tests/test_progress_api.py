"""Applications in progress, the checklist and the guidance over HTTP. All data is fictional."""

from datetime import date, timedelta

import pytest
from approved import ApprovedCatalogue
from fastapi.testclient import TestClient

from app.engine.case import Mode
from app.main import app
from app.rules.models import METRICS, ApplicationPage, Rule
from app.schemas.case import ApplicationInProgress
from app.schemas.checklist import GuidanceKind
from app.services import progress
from app.services.catalogue import get_catalogue
from app.services.checklist import _to_confirm

client = TestClient(app)
DAY = date(2026, 12, 29)
AGO = {days: (DAY - timedelta(days=days)).isoformat() for days in range(-1, 60)}
REPORT, BIRTH, CARD = ("loss_report_online", "birth_record_express", "citizen_card_interview")


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch):
    set_day(monkeypatch, DAY)


def set_day(monkeypatch: pytest.MonkeyPatch, day: date) -> None:
    monkeypatch.setattr(progress, "current_day", lambda: day)


def demo(scenario_id: str = "flood", **changes) -> dict:
    return client.get(f"/api/v1/scenarios/{scenario_id}").json()["case"] | changes


def plan(case: dict, objective: str = "fastest") -> dict:
    body = {"case": case, "preferences": {"objective": objective}}
    response = client.post("/api/v1/plan", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def send(case: dict, event: dict, status: int = 200) -> dict:
    response = client.post("/api/v1/replan", json={"case": case, "event": event})
    assert response.status_code == status, response.text
    return response.json()


def refusal(case: dict, event: dict) -> str:
    return send(case, event, 422)["error"]["details"][0]["message"]


def start(route: str, **more) -> dict:
    return {"type": "application_started", "route": route, "started_on": AGO[0]} | more


def update(route: str, **more) -> dict:
    return start(route, **more) | {"type": "progress_updated"}


def got(item: str, route: str, **more) -> dict:
    return {"type": "item_recovered", "item": item, "route": route} | more


def steps(response: dict) -> dict[str, dict]:
    found = response["result"]["plan"]
    return {step["route"]: step for step in found["steps"]} if found else {}


def entries(response: dict) -> dict[str, dict]:
    return {entry["route"]: entry for entry in response["checklist"]["entries"]}


def with_report() -> dict:
    """The flood case once the loss report is there, so the birth record can be applied for."""
    return send(demo(), got("EX_LOSS_REPORT", REPORT))["case"]


# The whole life of an application


def test_from_start_to_recovery():
    first = plan(demo())
    assert first["result"]["plan"]["totals"]["elapsed_days"] == 32
    assert first["counted_from"] == DAY.isoformat()
    assert entries(first)[BIRTH]["status"] == "upcoming"

    case = with_report()
    before = plan(case)
    assert entries(before)[BIRTH]["status"] == "ready"
    whole = steps(before)[BIRTH]

    started = send(case, start(BIRTH, fee_paid=True, visits_done=1))
    assert started["case"]["in_progress"][0]["reported_on"] == AGO[0]
    # Applied for is not the same as recovered.
    assert "EX_BIRTH_RECORD" not in started["case"]["held"]
    assert started["board"]["in_progress"] == [BIRTH]
    assert BIRTH not in started["board"]["do_now"]
    assert steps(started)[CARD]["bucket"] == "do_next"
    assert entries(started)[CARD]["status"] == "upcoming"
    left = steps(started)[BIRTH]
    assert left["fee_paise"] == 0 and left["visits"] == whole["visits"] - 1
    assert left["duration_days"] == whole["duration_days"]
    totals = [response["result"]["plan"]["totals"] for response in (before, started)]
    assert totals[0]["cost_paise"] - totals[1]["cost_paise"] == whole["fee_paise"]
    assert totals[0]["visits"] - totals[1]["visits"] == 1
    assert started["changes"]["progress_changed"] == [BIRTH]

    event = update(BIRTH, fee_paid=True, visits_done=2, time_left="reported", days_left=2)
    updated = send(started["case"], event)
    assert steps(updated)[BIRTH]["duration_days"] == 2
    assert updated["progress"][0]["expected_on"] == "2026-12-31"
    assert len(updated["case"]["in_progress"]) == 1

    done = send(updated["case"], got("EX_BIRTH_RECORD", BIRTH))
    assert done["case"]["in_progress"] == []
    assert "EX_BIRTH_RECORD" in done["case"]["held"]
    assert steps(done)[CARD]["bucket"] == "do_now"
    assert entries(done)[CARD]["status"] == "ready"
    assert entries(done)[BIRTH]["status"] == "completed"
    assert entries(done)[BIRTH]["preparation"] is None
    assert BIRTH not in steps(done)
    last = done["history"]["applications"][-1]
    assert last["paid_paise"] == {"value": whole["fee_paise"], "basis": "reported"}
    assert last["days"] == {"value": 0, "basis": "reported"}


def test_refusal_while_in_progress_opens_the_other_way():
    event = start(BIRTH, started_on=AGO[4], fee_paid=True, paid_paise=60_000, visits_done=1)
    running = send(with_report(), event)
    refused = send(running["case"], {"type": "route_refused", "route": BIRTH})
    assert refused["case"]["in_progress"] == []
    assert refused["case"]["refused_routes"] == [BIRTH]
    assert BIRTH not in steps(refused)
    assert any(step["obtains"] == "EX_BIRTH_RECORD" for step in steps(refused).values())
    past = refused["history"]["applications"][-1]
    assert [past[name]["value"] for name in ("paid_paise", "visits", "days")] == [60_000, 1, 4]
    assert entries(refused)[BIRTH]["status"] == "refused"
    # Nothing comes back: the new way is paid for in full.
    fresh = plan(refused["case"] | {"history": []})
    assert refused["result"]["plan"]["totals"] == fresh["result"]["plan"]["totals"]


def test_stopping_keeps_what_it_cost_and_the_way_open():
    case = with_report()
    running = send(case, start(BIRTH, started_on=AGO[3], fee_paid=True))
    stopped = send(running["case"], {"type": "application_stopped", "route": BIRTH})
    assert stopped["case"]["in_progress"] == []
    shown = [e["status"] for e in stopped["checklist"]["entries"] if e["route"] == BIRTH]
    assert shown == ["ready", "stopped"]  # It can be started again, and the attempt is on record.
    past = stopped["history"]["applications"][-1]
    assert (past["result"], past["days"]["value"]) == ("stopped", 3)
    assert BIRTH in steps(stopped)
    assert send(stopped["case"], start(BIRTH))["case"]["in_progress"]

    undone = send(
        running["case"], {"type": "application_stopped", "route": BIRTH, "by_mistake": True}
    )
    assert undone["case"] == case


# What is refused


def test_invalid_changes_of_status():
    case = demo()
    assert "not there yet" in refusal(case, start(CARD))  # Blocked by an earlier step.
    assert "not in progress" in refusal(case, update(REPORT))
    assert "not in progress" in refusal(case, {"type": "application_stopped", "route": REPORT})
    assert "unknown route" in refusal(case, start("nope"))
    assert "in the future" in refusal(case, start(REPORT, started_on=AGO[-1]))
    running = send(case, start(REPORT))["case"]
    assert "already in progress" in refusal(running, start(REPORT))
    done = send(running, got("EX_LOSS_REPORT", REPORT))["case"]
    assert "already held" in refusal(done, start(REPORT))
    refused = send(done, {"type": "route_refused", "route": BIRTH})["case"]
    assert "was refused" in refusal(refused, start(BIRTH))


def test_unverified_routes_cannot_be_started():
    case = demo("draft_only")
    rules = client.get("/api/v1/rules?mode=demo&scenario_id=draft_only").json()["rules"]
    lead = next(rule["id"] for rule in rules if not rule["usable_in_plans"])
    assert "only a lead" in refusal(case, start(lead))
    real = client.get("/api/v1/example-cases").json()["examples"][0]["case"]
    applies = {
        way["route"]
        for goal in plan(real)["checklist"]["blocked"]
        for way in goal["routes"]
        if way["is_lead"]
    }
    assert applies
    assert all("only a lead" in refusal(real, start(route)) for route in applies)


@pytest.mark.parametrize(
    "changes",
    [
        {"paid_paise": 5},  # Paid, but not marked as paid.
        {"fee_paid": "yes"},
        {"time_left": "reported"},
        {"days_left": 3},
        {"time_left": "unknown", "days_left": 3},
        {"visits_done": -1},
        {"days_left": 123456789012, "time_left": "reported"},
        {"started_on": "1999-12-31"},
        {"started_on": 123412341234},
        {"reference": "ABC/123"},
        {"notes": "My number is"},
        {"started_on": None},
    ],
)
def test_reports_have_no_room_for_numbers_or_notes(changes: dict):
    send(demo(), start(REPORT) | changes, 422)


def test_a_forged_case_is_refused():
    entry = {"route": REPORT, "started_on": AGO[0], "reported_on": AGO[0]}

    def problem(*in_progress: dict, **more) -> str:
        body = {"case": demo(in_progress=list(in_progress), **more)}
        response = client.post("/api/v1/plan", json=body)
        assert response.status_code == 422
        return str(response.json()["error"]["details"])

    assert "unknown route" in problem(entry | {"route": "nope"})
    assert "in the future" in problem(entry | {"reported_on": AGO[-1]})
    assert "after the day" in problem(entry | {"reported_on": AGO[2]})
    assert "was refused" in problem(entry, refused_routes=[REPORT])
    assert "only one application" in problem(entry, entry)
    # Claiming an application without its papers opens nothing.
    forged = plan(demo(in_progress=[entry | {"route": CARD}]))
    assert CARD not in steps(forged)
    assert not forged["progress"][0]["relied_on"]
    assert "not marked as available" in forged["progress"][0]["note"]


# Time


def rule_with(days: int | None) -> Rule:
    rule = next(iter(get_catalogue().load(Mode.DEMO, "flood").rule_set.rules.values()))
    duration = None if days is None else rule.duration.model_copy(update={"days": days})
    return rule.model_copy(update={"duration": duration})


@pytest.mark.parametrize(
    ("usual", "report", "left", "overdue"),
    [
        (10, {"started_on": AGO[4]}, 6, False),
        (10, {"started_on": AGO[10]}, 0, False),
        (10, {"started_on": AGO[11]}, None, True),
        (0, {"started_on": AGO[1]}, None, True),
        (None, {"started_on": AGO[4]}, None, False),
        (10, {"started_on": AGO[30], "time_left": "reported", "days_left": 8}, 6, False),
        (10, {"started_on": AGO[30], "time_left": "reported", "days_left": 1}, None, True),
        (10, {"started_on": AGO[4], "time_left": "unknown"}, None, False),
    ],
)
def test_how_many_days_are_left(usual, report: dict, left: int | None, overdue: bool):
    entry = ApplicationInProgress(route="x", reported_on=AGO[2], **report)
    found = progress.forecast(entry, rule_with(usual), DAY)
    assert (found.days_left, found.is_overdue) == (left, overdue)


def test_time_that_passes_completes_nothing(monkeypatch: pytest.MonkeyPatch):
    case = send(demo(), start(REPORT))["case"]
    set_day(monkeypatch, DAY + timedelta(days=400))
    later = plan(case)
    summary = later["progress"][0]
    assert (summary["is_overdue"], summary["days_left"]) == (True, None)
    assert summary["days_so_far"] == 400
    assert "EX_LOSS_REPORT" not in later["case"]["held"]
    assert later["case"]["in_progress"] == case["in_progress"]
    assert later["result"]["plan"]["open_ended"] == [REPORT]
    assert steps(later)[BIRTH]["bucket"] == "do_next"
    assert steps(later)[BIRTH]["dates_open"]
    assert "at least" in later["result"]["plan"]["summary"]


def test_progress_that_no_goal_needs_is_explained():
    running = send(demo(), start(REPORT))["case"]
    goals = {"type": "goals_changed", "goals": ["EX_LOSS_REPORT"]}
    assert send(running, goals)["progress"][0]["relied_on"]
    found = send(running, {"type": "item_found", "item": "EX_LOSS_REPORT"})
    note = found["progress"][0]["note"]
    assert "already have" in note
    assert entries(found)[REPORT]["status"] == "in_progress"


def test_same_day_steps_with_an_application_in_progress():
    """A step that comes at once is still not there before the person says so."""
    before = plan(demo("same_day"))
    first = before["result"]["plan"]["steps"][0]["route"]
    running = send(demo("same_day"), start(first))
    follower = running["result"]["plan"]["steps"][1]
    assert steps(running)[first]["bucket"] == "in_progress"
    assert not steps(running)[first]["is_immediate"]
    assert (follower["start_day"], follower["order_in_day"]) == (0, 2)
    assert follower["bucket"] == "do_next"


def test_a_deadlock_stays_a_deadlock():
    case = demo("deadlock")
    route = next(r["id"] for r in plan(case)["result"]["analysis"]["routes"])
    assert "not there yet" in refusal(case, start(route))
    entry = {"route": route, "started_on": AGO[0], "reported_on": AGO[0]}
    assert plan(case | {"in_progress": [entry]})["result"]["outcome"] == "blocked"


# The checklist


def test_groups_stay_groups():
    """AND between groups, OR within one, and "2 of 3" stays 2 of 3."""
    for scenario in get_catalogue().scenarios():
        response = plan(demo(scenario.id))
        rules = get_catalogue().load(Mode.DEMO, scenario.id).rule_set.rules
        for route, entry in entries(response).items():
            rule, prepared = rules[route], entry["preparation"]
            assert [
                (group["purpose"], group["at_least"], tuple(o["item"] for o in group["options"]))
                for group in prepared["groups"]
            ] == [(group.purpose, group.at_least, group.items) for group in rule.requires]
            assert prepared["one_item_per_group"] == rule.one_item_per_group
            step = steps(response)[route]
            assert entry["step"] == step["number"]
            for group, use in zip(prepared["groups"], step["uses"], strict=True):
                assert [o["item"] for o in group["options"] if o["chosen"]] == sorted(
                    use["items"], key=[o["item"] for o in group["options"]].index
                )
            ready = all(group["still_needed"] == 0 for group in prepared["groups"])
            assert prepared["is_ready"] == (entry["status"] != "upcoming")
            if not rule.one_item_per_group:
                assert ready == prepared["is_ready"]


def test_options_say_where_they_come_from():
    states = {
        option["item"]: (option["state"], option["step"])
        for group in entries(plan(demo()))[CARD]["preparation"]["groups"]
        for option in group["options"]
    }
    assert states["EX_BIRTH_RECORD"] == ("planned", 2)
    running = send(with_report(), start(BIRTH))
    states = {
        option["item"]: option["state"]
        for group in entries(running)[CARD]["preparation"]["groups"]
        for option in group["options"]
    }
    assert states["EX_BIRTH_RECORD"] == "in_progress"


def test_other_ways_say_why_they_are_not_used():
    ways = {way["route"]: way for way in entries(plan(with_report()))[BIRTH]["other_routes"]}
    assert ways and all(way["why_not"] is None for way in ways.values())
    running = send(with_report(), start(BIRTH))
    ways = entries(running)[BIRTH]["other_routes"]
    assert all("in progress" in way["why_not"] for way in ways)


# Links


def test_every_address_comes_from_the_rule_and_is_named_for_what_it_is():
    official = get_catalogue().load(Mode.VERIFIED, None).rule_set
    known = {str(s.url) for r in official.rules.values() for s in r.sources}
    known |= {str(r.application_url) for r in official.rules.values() if r.application_url}
    seen = set()
    for example in get_catalogue().examples():
        response = plan(example.case().model_dump(mode="json"))
        for entry in response["checklist"]["entries"]:
            assert official.rules[entry["route"]].status == "verified"
            assert all(link["url"] in known for link in entry["links"])
            assert any(link["checked_on"] for link in entry["links"])
            assert not any(link["is_lead"] for link in entry["links"])
        for goal in response["checklist"]["blocked"]:
            for route in goal["routes"]:
                rule = official.rules[route["route"]]
                for link in route["links"]:
                    is_lead = rule.status != "verified"
                    assert link["url"] in known and link["is_lead"] == is_lead
                    if is_lead:
                        assert link["checked_on"] is None
                    elif link["kind"] == "evidence":
                        assert link["checked_on"] == "2026-12-31"
                    seen.add(link["kind"])
                    if link["kind"] in ("form", "portal"):
                        assert link["url"] == str(rule.application_url)
    assert seen == {"form", "portal", "information", "evidence"}


def test_an_instruction_page_is_not_called_a_form():
    rule = get_catalogue().load(Mode.VERIFIED, None).rule_set.rules["pan_new_card_same_number"]
    assert rule.application_page is ApplicationPage.INFORMATION
    with pytest.raises(ValueError, match="belong together"):
        Rule.model_validate(rule.model_dump() | {"application_page": None})
    with pytest.raises(ValueError, match="belong together"):
        Rule.model_validate(rule.model_dump() | {"application_url": None})


def test_what_to_confirm_comes_from_the_rule():
    rule = get_catalogue().load(Mode.VERIFIED, None).rule_set.rules["pan_reprint_protean"]
    found = _to_confirm(rule)
    assert rule.open_questions[0] in found
    assert any(text.startswith("The number of visits is an estimate") for text in found)


# Blocked goals


def blocked(response: dict) -> dict[str, dict]:
    return {entry["item"]: entry for entry in response["checklist"]["blocked"]}


def test_each_kind_of_block_has_its_own_guidance():
    deadlock = blocked(plan(demo("deadlock")))["DOC_A"]
    assert deadlock["kind"] == "deadlock"
    draft = blocked(plan(demo("draft_only")))["DOC_A"]
    assert draft["kind"] == "unverified_rules"  # A gap in our data, and never a deadlock.
    assert all(route["is_lead"] for route in draft["routes"])
    open_question = blocked(plan(demo("eligibility")))["DOC_A"]
    assert open_question["kind"] == "eligibility_unknown"
    assert "Answer the open questions" in open_question["next_steps"][0]
    kinds = {goal["kind"] for goal in blocked(plan(demo("two_deadlocks"))).values()}
    assert kinds == {"deadlock"}
    refused = plan(demo(goals=["EX_LOSS_REPORT"], refused_routes=[REPORT]))
    assert blocked(refused)["EX_LOSS_REPORT"]["kind"] == "refused"
    for goal in (deadlock, draft, open_question):
        assert goal["next_steps"] and goal["explanation"]


def test_a_lead_comes_before_what_is_for_other_people():
    example = next(e for e in get_catalogue().examples() if e.id == "flood_phone_only")
    ways = blocked(plan(example.case().model_dump(mode="json")))["AADHAAR_CARD"]["routes"]
    # The verified way lacks something, then come the leads to that, then what is for others.
    assert [way["is_lead"] for way in ways] == [False, True, True, True, False, False, False]
    assert ways[0]["route"] == "aadhaar_order_pvc_card"
    assert all(way["links"] for way in ways[1:4])
    assert all(way["why_not"].startswith("By your answers") for way in ways[4:])
    assert not any(way["links"] for way in ways[4:])


def test_unknown_values_are_named_and_not_filled_in():
    official = get_catalogue().load(Mode.VERIFIED, None).rule_set.rules
    example = next(e for e in get_catalogue().examples() if e.id == "flood_phone_only")
    goals = blocked(plan(example.case().model_dump(mode="json")))
    named = [route for goal in goals.values() for route in goal["routes"]]
    assert any(route["unknown_values"] for route in named)
    for route in named:
        rule = official[route["route"]]
        missing = [name for name in METRICS if getattr(rule, name) is None]
        assert route["unknown_values"] == missing
    assert any("do not say" in text for goal in goals.values() for text in goal["next_steps"])


def test_a_planner_that_ran_out_of_time_is_not_a_blocked_case():
    body = {"case": demo(), "time_limit_seconds": 1e-9}
    response = client.post("/api/v1/plan", json=body).json()
    assert response["result"]["outcome"] == "time_limit"
    kinds = {goal["kind"] for goal in response["checklist"]["blocked"]}
    assert kinds == {GuidanceKind.PLANNER_LIMIT}


# Real rules, as if approved. Only in tests.


def test_an_immediate_real_result_that_did_not_come():
    """The next day it is overdue. It is never taken as received."""
    rules = ApprovedCatalogue().load(Mode.VERIFIED, None)
    assert rules.rule_set.rules["aadhaar_download"].duration.days == 0
    entry = ApplicationInProgress(route="aadhaar_download", started_on=AGO[1], reported_on=AGO[1])
    found = progress.forecast(entry, rules.rule_set.rules["aadhaar_download"], DAY)
    assert found.is_overdue and found.days_left is None
