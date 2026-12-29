"""Saved cases over HTTP, against a real PostgreSQL. All cases are fictional."""

import logging
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import pytest
from approved import ApprovedCatalogue
from disposable import age
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, text

from app import cleanup_sessions
from app.api import sessions as sessions_api
from app.config import get_settings
from app.db.repository import count_expired
from app.db.session import Database, DatabaseError, build_engine, get_database
from app.main import app
from app.services import progress, recovery_sessions
from app.services.catalogue import RuleCatalogue, get_catalogue

pytestmark = pytest.mark.db
COOKIE = "deadlock_key"
ORIGIN = get_settings().cors_origins[0]
DEMOS = [entry.id for entry in get_catalogue().scenarios()]
REFUSAL = {"type": "route_refused", "route": "birth_record_express"}
STATEMENT = {"type": "item_found", "item": "EX_NEIGHBOUR_STATEMENT"}
CONTENT = ("recovery_sessions", "case_revisions", "plans", "replanning_events")


class Browser:
    """Keeps its own cookies and sends the headers that a real one sends from our website."""

    def __init__(self) -> None:
        self.http = TestClient(app, headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"})

    @property
    def key(self) -> str | None:
        return self.http.cookies.get(COOKIE)

    def send(self, method: str, path: str = "", body: dict | None = None, **more) -> Response:
        return self.http.request(method, f"/api/v1/sessions{path}", json=body, **more)

    def ok(self, method: str, path: str = "", body: dict | None = None, status: int = 200):
        response = self.send(method, path, body)
        assert response.status_code == status, response.text
        assert response.headers["cache-control"] == "no-store"
        return response.json() if response.content else None

    def error(self, method: str, path: str = "", body: dict | None = None) -> tuple[int, str]:
        response = self.send(method, path, body)
        return response.status_code, response.json()["error"]["code"]

    def save(self, scenario: str = "flood", **more) -> dict:
        return self.ok("POST", "", to_save(scenario, **more), status=201)

    def list(self) -> list[dict]:
        return self.ok("GET")["cases"]

    def record(self, saved: dict, event: dict) -> dict:
        return self.ok("POST", f"/{saved['id']}/events", to_record(saved, event))


def to_save(scenario: str = "flood", **more) -> dict:
    case = get_catalogue().scenario(scenario).case().model_dump(mode="json")
    return {"case": case, "preferences": {}, "request_id": str(uuid4())} | more


def to_record(saved: dict, event: dict) -> dict:
    return {
        "event": event,
        "based_on": saved["plan"]["version"],
        "request_id": str(uuid4()),
    }


def to_update(saved: dict, case: dict | None = None, **preferences) -> dict:
    return {
        "case": saved["case"] | (case or {}),
        "preferences": saved["preferences"] | preferences,
        "based_on": saved["revision"],
    }


def count(engine: Engine, table: str) -> int:
    with engine.connect() as connection:
        return connection.scalar(text(f"SELECT count(*) FROM {table}"))


def counts(engine: Engine) -> tuple[int, ...]:
    return tuple(count(engine, table) for table in CONTENT)


@pytest.fixture(autouse=True)
def stored_here(database: Database) -> Iterator[None]:
    app.dependency_overrides[get_database] = lambda: database
    yield
    app.dependency_overrides.pop(get_database)


@pytest.fixture
def browser() -> Browser:
    return Browser()


def use_rules(catalogue: RuleCatalogue) -> None:
    app.dependency_overrides[get_catalogue] = lambda: catalogue


@pytest.fixture
def other_rules() -> Iterator[Callable[[RuleCatalogue], None]]:
    yield use_rules
    app.dependency_overrides.pop(get_catalogue, None)


# Saving and coming back


def test_save_list_and_resume(browser: Browser):
    assert browser.ok("GET") == {"retention_days": 30, "most_cases": 20, "cases": []}
    assert browser.key is None  # Looking does not leave a cookie.

    saved = browser.save(incident="flood")
    assert (saved["revision"], saved["plan"]["version"]) == (1, 1)
    assert saved["plan"]["check"]["is_current"]

    returning = Browser()  # The same browser after it was closed: only the cookie is left.
    returning.http.cookies.set(COOKIE, browser.key)
    (entry,) = returning.list()
    assert (entry["id"], entry["status"], entry["incident"]) == (saved["id"], "under_way", "flood")
    assert entry["scenario_title"] == get_catalogue().scenario("flood").title
    assert {goal["state"] for goal in entry["goals"]} == {"planned"}
    assert entry["steps_left"] == len(saved["plan"]["response"]["result"]["plan"]["steps"])
    assert entry["days_left"] == 32
    assert returning.ok("GET", f"/{saved['id']}") == saved


@pytest.mark.parametrize("scenario", DEMOS)
def test_a_saved_plan_equals_the_stateless_one(browser: Browser, scenario: str):
    body = to_save(scenario)
    saved = browser.ok("POST", "", body, status=201)
    request = {"case": body["case"], "preferences": body["preferences"]}
    stateless = browser.http.post("/api/v1/plan", json=request).json()
    stored = browser.ok("GET", f"/{saved['id']}")["plan"]["response"]
    assert saved["plan"]["response"] == stored
    assert without_times(stored) == without_times(stateless)


def without_times(value: object) -> object:
    """How long a computation took differs each time."""
    if isinstance(value, dict):
        return {k: without_times(v) for k, v in value.items() if not k.endswith(("_ms", "seconds"))}
    return [without_times(v) for v in value] if isinstance(value, list) else value


def test_results_of_the_same_day_keep_their_order(browser: Browser):
    saved = browser.save("same_day")
    steps = browser.ok("GET", f"/{saved['id']}")["plan"]["response"]["result"]["plan"]["steps"]
    first_day = [step for step in steps if step["start_day"] == 0]
    assert [step["order_in_day"] for step in first_day] == [1, 2, 3, 3, 4]
    assert any(step["duration_days"] == 0 and step["is_immediate"] for step in first_day)


def test_one_browser_keeps_several_independent_cases(browser: Browser):
    first, second = browser.save("flood"), browser.save("deadlock")
    key = browser.key
    browser.record(first, REFUSAL)
    assert browser.key == key  # One key for all of them.
    assert browser.ok("GET", f"/{second['id']}")["plan"]["version"] == 1
    assert [entry["id"] for entry in browser.list()] == [first["id"], second["id"]]


# The six events


EVENTS = [
    REFUSAL,
    {
        "type": "item_recovered",
        "item": "EX_BIRTH_RECORD",
        "route": "birth_record_express",
        "paid_paise": 60_000,
        "visits": 2,
    },
    STATEMENT,
    {"type": "goals_changed", "goals": ["EX_BIRTH_RECORD"]},
    {"type": "preferences_changed", "preferences": {"objective": "cheapest"}},
    {"type": "application_started", "route": "loss_report_online", "started_on": "2026-01-05"},
]


@pytest.mark.parametrize("event", EVENTS, ids=lambda event: event["type"])
def test_an_event_is_saved_with_its_revised_plan(browser: Browser, event: dict):
    saved = browser.save()
    recorded = browser.record(saved, event)
    after = recorded["saved"]
    assert (after["revision"], after["plan"]["version"]) == (2, 2)
    assert recorded["event"]["type"] == event["type"]
    assert recorded["previous"]["plan"] == saved["plan"]["response"]["result"]["plan"]
    assert browser.ok("GET", f"/{saved['id']}") == after

    # The same event without saving gives the same plan.
    request = {"case": saved["case"], "preferences": saved["preferences"], "event": event}
    stateless = browser.http.post("/api/v1/replan", json=request).json()
    assert after["case"] == stateless["case"]
    assert without_times(after["plan"]["response"]["result"]) == without_times(stateless["result"])
    assert recorded["changes"] == stateless["changes"]


def test_a_corrected_answer_is_saved(browser: Browser):
    saved = browser.save("eligibility")
    rule_set = get_catalogue().load(saved["mode"], "eligibility").rule_set
    fact = next(e.fact for rule in rule_set.rules.values() for e in rule.eligibility)
    value = 40 if rule_set.items[fact].answer == "number" else True
    after = browser.record(saved, {"type": "fact_corrected", "fact": fact, "value": value})
    assert after["saved"]["case"]["facts"][fact] == value


def test_past_work_and_refusals_stay_through_later_plans(browser: Browser):
    saved = browser.save()
    saved = browser.record(saved, EVENTS[1])["saved"]
    saved = browser.record(saved, {"type": "route_refused", "route": "citizen_card_interview"})
    saved = browser.record(saved["saved"], STATEMENT)["saved"]
    saved = browser.record(saved, EVENTS[4])["saved"]
    past = saved["plan"]["response"]["history"]
    assert (past["paid_paise"], past["visits"]) == (60_000, 2)
    plans = saved["plan"]["response"]["result"]
    routes = {
        step["route"] for plan in (plans["plan"], *plans["alternatives"]) for step in plan["steps"]
    }
    assert "citizen_card_interview" not in routes  # Refused.
    assert "birth_record_express" not in routes  # Finished.
    (entry,) = browser.list()
    assert entry["applications_done"] == 2
    assert {g["item"] for g in entry["goals"] if g["state"] == "recovered"} == {"EX_BIRTH_RECORD"}


# Editing


def test_editing_outdates_the_plan_until_there_is_a_new_one(browser: Browser):
    saved = browser.save(incident="flood")
    path = f"/{saved['id']}"
    edited = browser.ok("PUT", path, to_update(saved, objective="cheapest") | {"incident": "fire"})
    assert (edited["revision"], edited["incident"]) == (2, "fire")
    assert edited["plan"]["version"] == 1
    assert edited["plan"]["check"] | {"is_current": False} == edited["plan"]["check"]
    assert edited["plan"]["check"]["case_changed"]
    (entry,) = browser.list()
    assert (entry["status"], entry["steps_left"]) == ("needs_plan", None)
    assert browser.error("POST", f"{path}/events", to_record(edited, REFUSAL)) == (
        409,
        "saved_plan_outdated",
    )

    planned = browser.ok("POST", f"{path}/plans")
    assert (planned["plan"]["version"], planned["plan"]["check"]["is_current"]) == (2, True)
    assert browser.ok("POST", f"{path}/plans") == planned  # Nothing new to plan.


def test_an_edit_that_was_sent_twice_counts_once(browser: Browser, engine: Engine):
    saved = browser.save()
    body = to_update(saved, objective="cheapest")
    for _ in range(2):
        assert browser.ok("PUT", f"/{saved['id']}", body)["revision"] == 2
    assert count(engine, "case_revisions") == 2


# History


def test_history_says_what_happened_and_what_changed(browser: Browser):
    saved = browser.save()
    path = f"/{saved['id']}"
    browser.record(saved, REFUSAL)
    current = browser.ok("GET", path)
    browser.ok("PUT", path, to_update(current, objective="cheapest"))
    browser.ok("POST", f"{path}/plans")

    history = browser.ok("GET", f"{path}/history")
    assert [e["version"] for e in history["entries"]] == [3, 2, 1]
    assert [e["cause"] for e in history["entries"]] == ["case_edited", "event", "first"]
    assert [e["is_newest"] for e in history["entries"]] == [True, False, False]
    edited, refused, first = history["entries"]
    assert refused["event"]["route"] == "birth_record_express"
    assert history["names"]["birth_record_express"]
    assert (first["totals"]["elapsed_days"], refused["totals"]["elapsed_days"]) == (32, 45)
    assert first["changes"] is None
    assert refused["changes"] is not None and edited["changes"] is not None
    assert not any(e["rules_changed"] for e in history["entries"])

    old = browser.ok("GET", f"{path}/plans/1")
    assert old["plan"]["response"] == saved["plan"]["response"]  # Exactly as it was.
    assert not old["is_newest"] and not old["plan"]["check"]["is_current"]
    assert old["comparison"]["previous"]["plan"] == saved["plan"]["response"]["result"]["plan"]
    newest = browser.ok("GET", f"{path}/plans/3")
    assert newest["is_newest"] and newest["comparison"] is None
    assert browser.ok("GET", path)["plan"]["version"] == 3  # Looking back changed nothing.
    assert browser.error("GET", f"{path}/plans/4") == (404, "saved_plan_not_found")


# Whose case it is


def every_request(saved: dict) -> list[tuple[str, str, dict | None]]:
    path = f"/{saved['id']}"
    return [
        ("GET", path, None),
        ("GET", f"{path}/history", None),
        ("GET", f"{path}/plans/1", None),
        ("POST", f"{path}/plans", None),
        ("PUT", path, to_update(saved, objective="cheapest")),
        ("POST", f"{path}/events", to_record(saved, REFUSAL)),
        ("DELETE", path, None),
    ]


def test_every_protected_address_is_covered_here():
    paths = app.openapi()["paths"]
    protected = {
        (method.upper(), path.removeprefix("/api/v1/sessions"))
        for path, methods in paths.items()
        if path.startswith("/api/v1/sessions/{")
        for method in methods
    }
    sample = {"id": "{case_id}", "case": {}, "preferences": {}, "revision": 1}
    sample["plan"] = {"version": 1}
    tested = {(m, p.replace("plans/1", "plans/{version}")) for m, p, _ in every_request(sample)}
    assert tested == protected


def test_another_browser_cannot_reach_a_case(browser: Browser, engine: Engine):
    saved = browser.save()
    stranger = Browser()
    stranger.save("deadlock")  # Has a valid key of its own.
    before = counts(engine)
    for method, path, body in every_request(saved):
        assert stranger.error(method, path, body) == (404, "saved_case_not_found")
        unknown = path.replace(saved["id"], str(uuid4()))
        theirs, nobodys = stranger.send(method, path, body), stranger.send(method, unknown, body)
        assert theirs.text == nobodys.text  # Does not reveal that the case exists.
    assert saved["id"] not in {entry["id"] for entry in stranger.list()}
    assert counts(engine) == before
    assert browser.ok("GET", f"/{saved['id']}") == saved


@pytest.mark.parametrize("key", [None, "", "wrong", "x" * 43, "x" * 5000])
def test_without_a_valid_key_nothing_opens(browser: Browser, key: str | None):
    saved = browser.save()
    stranger = Browser()
    if key is not None:
        stranger.http.cookies.set(COOKIE, key)
    for method, path, body in every_request(saved):
        assert stranger.error(method, path, body) == (401, "no_saved_cases")
    assert stranger.list() == []
    assert browser.ok("GET", f"/{saved['id']}") == saved


def test_the_case_id_in_other_places_is_no_key(browser: Browser):
    saved = browser.save()
    stranger = Browser()
    for attempt in (
        {"headers": {"Authorization": f"Bearer {browser.key}"}},
        {"params": {COOKIE: browser.key}},
        {"headers": {"Cookie": f"{COOKIE}={saved['id']}"}},
    ):
        assert stranger.send("GET", f"/{saved['id']}", **attempt).status_code == 401


# The cookie


def test_the_cookie_is_out_of_reach_for_scripts(browser: Browser, engine: Engine):
    response = browser.send("POST", "", to_save())
    cookie = response.headers["set-cookie"]
    attributes = {part.strip().lower() for part in cookie.split(";")[1:]}
    assert attributes == {"httponly", "max-age=2592000", "path=/", "samesite=strict"}
    assert len(browser.key) >= 43  # 256 random bits.
    assert browser.key not in response.text
    with engine.connect() as connection:
        stored = str(connection.execute(text("SELECT o::text FROM session_owners o")).all())
    assert browser.key not in stored
    assert browser.key.encode().hex() not in stored


def test_a_real_website_gets_a_secure_cookie(monkeypatch: pytest.MonkeyPatch):
    website = "https://deadlock.example"
    settings = get_settings().model_copy(update={"cors_origins": [website]})
    monkeypatch.setattr(sessions_api, "get_settings", lambda: settings)
    http = TestClient(app, base_url=website, headers={"Origin": website})
    response = http.post("/api/v1/sessions", json=to_save())
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("__Host-deadlock_key=")
    assert {"secure", "httponly", "path=/", "samesite=strict"} <= {
        part.strip().lower() for part in cookie.split(";")
    }
    assert "domain" not in cookie.lower()
    case = f"/api/v1/sessions/{response.json()['id']}"
    assert http.get(case).status_code == 200
    # The cookie without protection is not accepted there.
    http.cookies = {COOKIE: http.cookies["__Host-deadlock_key"]}
    assert http.get(case).status_code == 401


def test_a_planted_key_is_never_adopted(browser: Browser):
    planted = "A" * 43
    browser.http.cookies.set(COOKIE, planted, domain="testserver.local", path="/")
    response = browser.send("POST", "", to_save())
    assert response.status_code == 201
    assert planted not in response.headers["set-cookie"]
    attacker = Browser()
    attacker.http.cookies.set(COOKIE, planted)
    assert attacker.error("GET", f"/{response.json()['id']}") == (401, "no_saved_cases")


# Requests from other websites


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Origin": ""},
        {"Origin": f"{ORIGIN}.evil.example"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
    ],
    ids=str,
)
def test_another_website_can_change_nothing(browser: Browser, engine: Engine, headers: dict):
    saved = browser.save()
    before = counts(engine)
    changes = [entry for entry in every_request(saved) if entry[0] != "GET"]
    for method, path, body in [("POST", "", to_save()), *changes]:
        response = browser.send(method, path, body, headers=headers)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "origin_not_allowed"
    assert counts(engine) == before


def test_a_request_without_an_origin_changes_nothing(browser: Browser):
    saved = browser.save()
    del browser.http.headers["Origin"]
    assert browser.error("DELETE", f"/{saved['id']}") == (403, "origin_not_allowed")
    assert browser.ok("GET", f"/{saved['id']}") == saved  # Browsers send none when reading.


def test_another_website_cannot_read(browser: Browser):
    saved = browser.save()
    headers = {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}
    assert browser.send("GET", f"/{saved['id']}", headers=headers).status_code == 403
    # Not even the development website may use the cookie across ports.
    response = browser.send("GET", f"/{saved['id']}")
    assert "access-control-allow-credentials" not in response.headers


def test_a_form_of_another_website_is_not_understood(browser: Browser):
    form = {"Content-Type": "text/plain"}
    body = '{"case": {}, "preferences": {}, "request_id": "x"}'
    response = browser.http.post("/api/v1/sessions", content=body, headers=form)
    assert response.status_code == 422


# Two tabs, and requests that are sent twice


def test_a_change_from_another_tab_is_not_overwritten(browser: Browser, engine: Engine):
    saved = browser.save()
    path = f"/{saved['id']}"
    browser.record(saved, STATEMENT)
    before = counts(engine)
    changed = (409, "saved_case_changed")
    assert browser.error("POST", f"{path}/events", to_record(saved, REFUSAL)) == changed
    assert browser.error("PUT", path, to_update(saved, objective="cheapest")) == changed
    assert counts(engine) == before


def test_a_repeated_request_saves_nothing_twice(browser: Browser, engine: Engine):
    body = to_save()
    first = browser.ok("POST", "", body, status=201)
    assert browser.ok("POST", "", body, status=201) == first
    event = to_record(first, REFUSAL)
    recorded = browser.ok("POST", f"/{first['id']}/events", event)
    assert browser.ok("POST", f"/{first['id']}/events", event) == recorded
    assert counts(engine) == (1, 2, 2, 1)

    reused = (409, "request_reused")
    assert browser.error("POST", f"/{first['id']}/events", event | {"event": STATEMENT}) == reused
    other = to_save("deadlock", request_id=body["request_id"])
    assert browser.error("POST", "", other) == reused
    assert counts(engine) == (1, 2, 2, 1)


def test_requests_at_the_same_time(browser: Browser, engine: Engine):
    """Real threads and connections. A double click counts once; of two events, one wins."""
    saved = browser.save()
    path = f"/{saved['id']}/events"
    twice = to_record(saved, REFUSAL)
    bodies = [twice, twice, to_record(saved, STATEMENT), to_record(saved, EVENTS[4])]

    def send(body: dict) -> tuple[int, dict]:
        same = Browser()
        same.http.cookies.set(COOKIE, browser.key)
        response = same.send("POST", path, body)
        return response.status_code, response.json()

    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(send, bodies))
    assert {code for code, _ in answers} == {200, 409}
    assert answers[0][0] == answers[1][0]
    assert counts(engine) == (1, 2, 2, 1)
    winner = next(answer for code, answer in answers if code == 200)
    assert browser.ok("GET", f"/{saved['id']}") == winner["saved"]


def test_the_second_of_two_clicks_never_reports_a_conflict(
    browser: Browser, engine: Engine, monkeypatch: pytest.MonkeyPatch
):
    """The first click is saved right after the second one has looked for it."""
    saved = browser.save()
    path, body = f"/{saved['id']}/events", to_record(saved, REFUSAL)
    look, first = recovery_sessions._already_recorded, []

    def look_too_early(*arguments: Any) -> Any:
        found = look(*arguments)
        if not first:
            first.append(None)
            first[0] = browser.ok("POST", path, body)
        return found

    monkeypatch.setattr(recovery_sessions, "_already_recorded", look_too_early)
    assert browser.ok("POST", path, body) == first[0]
    assert counts(engine) == (1, 2, 2, 1)


def test_a_first_save_whose_answer_was_lost_can_be_repeated(browser: Browser, engine: Engine):
    browser.ok("POST", "/key", status=204)
    key, body = browser.key, to_save()
    assert key is not None and browser.list() == []
    first = browser.ok("POST", "", body, status=201)
    # The answer never arrived, so the browser knows only what it had before.
    again = Browser()
    again.http.cookies.set(COOKIE, key)
    again.ok("POST", "/key", status=204)
    assert again.ok("POST", "", body, status=201) == first
    assert (count(engine, "recovery_sessions"), count(engine, "session_owners")) == (1, 1)


def test_preparing_adopts_no_key_and_leaves_nothing_behind(browser: Browser, engine: Engine):
    browser.http.cookies.set(COOKIE, "A" * 43, domain="testserver.local", path="/")
    browser.ok("POST", "/key", status=204)
    assert "A" * 43 not in {cookie.value for cookie in browser.http.cookies.jar}
    evil = browser.send("POST", "/key", headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    with engine.connect() as connection:  # An unused key is kept for a day, not for a month.
        left = "SELECT max(expires_at) - now() FROM session_owners"
        assert connection.scalar(text(left)) < timedelta(days=1, minutes=1)
    browser.save()
    with engine.connect() as connection:
        assert connection.scalar(text(left)) > timedelta(days=29)


# Limits and invalid content


def test_a_browser_can_save_only_so_many(browser: Browser, monkeypatch: pytest.MonkeyPatch):
    settings = get_settings().model_copy(update={"sessions_per_browser": 2})
    monkeypatch.setattr(recovery_sessions, "get_settings", lambda: settings)
    first, _ = browser.save(), browser.save()
    assert browser.error("POST", "", to_save()) == (409, "too_many_saved_cases")
    browser.ok("DELETE", f"/{first['id']}", status=204)
    browser.save()


@pytest.mark.parametrize(
    "changes",
    [
        {"incident": "My Aadhaar number is 1234 5678 9012"},
        {"title": "A title of my own"},
        {"notes": "What happened to me"},
        {"case": {"mode": "demo", "scenario_id": "flood", "held": ["ABCDE1234F"]}},
        {"case": {"mode": "demo", "scenario_id": "flood", "description": "A long story"}},
        {"case": {"mode": "demo", "scenario_id": "flood", "facts": {"PHONE": 9876543210}}},
        {"request_id": "not a uuid"},
    ],
    ids=str,
)
def test_nothing_personal_can_be_stored(browser: Browser, engine: Engine, changes: dict):
    response = browser.send("POST", "", to_save() | changes)
    assert response.status_code == 422
    for secret in ("1234 5678 9012", "9876543210", "A long story", "What happened to me"):
        assert secret not in response.text
    assert counts(engine) == (0, 0, 0, 0)
    assert browser.key is None


def test_an_event_cannot_carry_a_story(browser: Browser, engine: Engine):
    saved = browser.save()
    before = counts(engine)
    for event in (
        REFUSAL | {"reason": "The officer said that"},
        {"type": "in_progress", "route": "birth_record_express"},
        {"type": "route_refused", "route": "no_such_route"},
    ):
        response = browser.send("POST", f"/{saved['id']}/events", to_record(saved, event))
        assert response.status_code == 422
    assert counts(engine) == before


def test_logs_contain_neither_the_key_nor_the_case(
    browser: Browser, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)
    saved = browser.save()
    browser.record(saved, REFUSAL)
    browser.error("GET", f"/{uuid4()}")
    for value in (browser.key, "EX_BIRTH_RECORD", "birth_record_express"):
        assert value not in caplog.text


# When something fails


def test_a_planning_failure_saves_nothing(
    browser: Browser, engine: Engine, monkeypatch: pytest.MonkeyPatch
):
    saved = browser.save()
    before = counts(engine)

    def broken(*_):
        raise RuntimeError("A detail that nobody should see")

    monkeypatch.setattr(recovery_sessions, "plan_with_rules", broken)
    monkeypatch.setattr(recovery_sessions, "replan_from", broken)
    browser.http = TestClient(
        app,
        headers=browser.http.headers,
        cookies=browser.http.cookies,
        raise_server_exceptions=False,
    )
    for path, body in (("", to_save()), (f"/{saved['id']}/events", to_record(saved, REFUSAL))):
        response = browser.send("POST", path, body)
        assert response.status_code == 500
        assert "nobody should see" not in response.text
    assert counts(engine) == before


def test_a_time_limit_is_saved_as_unfinished_and_can_be_repeated(
    browser: Browser, monkeypatch: pytest.MonkeyPatch
):
    from app.services import planning

    limited = get_settings().model_copy(update={"solver_time_limit_seconds": 0.000_001})
    with monkeypatch.context() as patch:
        patch.setattr(planning, "get_settings", lambda: limited)
        saved = browser.save()
    result = saved["plan"]["response"]["result"]
    if result["outcome"] != "time_limit":
        pytest.skip("The solver was faster than its limit")
    assert result["plan"] is None
    assert browser.list()[0]["status"] == "needs_plan"
    again = browser.ok("POST", f"/{saved['id']}/plans")
    assert again["plan"]["version"] == 2
    assert again["plan"]["response"]["result"]["outcome"] == "complete"
    entries = browser.ok("GET", f"/{saved['id']}/history")["entries"]
    assert [entry["cause"] for entry in entries] == ["planned_again", "first"]


def test_a_failed_write_is_rolled_back(browser: Browser, engine: Engine):
    saved = browser.save()
    before = counts(engine)
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE replanning_events ADD CONSTRAINT refuse CHECK (format = 99)")
        )
    try:
        body = to_record(saved, REFUSAL)
        assert browser.error("POST", f"/{saved['id']}/events", body) == (500, "storage_failed")
    finally:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE replanning_events DROP CONSTRAINT refuse"))
    assert counts(engine) == before
    assert browser.ok("GET", f"/{saved['id']}") == saved
    browser.ok("POST", f"/{saved['id']}/events", body)  # The same request again.


def test_without_a_database_only_saving_stops(browser: Browser):
    saved = browser.save()
    settings = get_settings().model_copy(update={"database_connect_timeout_seconds": 1})
    address = "postgresql+psycopg://secret_user:secret_password@127.0.0.1:1/none"
    down = Database(build_engine(address, settings))
    working = app.dependency_overrides[get_database]
    app.dependency_overrides[get_database] = lambda: down
    unavailable = (503, "storage_unavailable")
    requests = [("GET", "", None), ("POST", "", to_save()), *every_request(saved)]
    with ThreadPoolExecutor(5) as pool:  # Each waits until the connection attempt is given up.
        responses = list(pool.map(lambda request: browser.send(*request), requests))
    for response in responses:
        assert (response.status_code, response.json()["error"]["code"]) == unavailable
        assert response.headers["retry-after"]
        assert "set-cookie" not in response.headers
        assert "secret" not in response.text and "127.0.0.1" not in response.text
    # Nobody is told "nothing is saved" while that is unknown.
    assert Browser().error("GET") == unavailable

    for path in ("scenarios", "rules?mode=demo&scenario_id=flood", "scenarios/flood"):
        assert browser.http.get(f"/api/v1/{path}").status_code == 200, path
    request = {"case": saved["case"], "preferences": {}}
    for path, body in (
        ("analyse", {"case": saved["case"]}),
        ("plan", request),
        ("replan", request | {"event": REFUSAL}),
    ):
        assert browser.http.post(f"/api/v1/{path}", json=body).status_code == 200, path

    app.dependency_overrides[get_database] = working
    assert browser.ok("GET", f"/{saved['id']}") == saved


def test_a_case_from_another_version_is_reported(browser: Browser, engine: Engine):
    saved = browser.save()
    with engine.begin() as connection:
        connection.execute(text("UPDATE plans SET format = 99"))
    assert browser.error("GET", f"/{saved['id']}") == (500, "saved_case_unreadable")


# Rules that change


def shorter(catalogue: RuleCatalogue) -> RuleCatalogue:
    """The same demonstration after one of its rules was corrected."""

    class Corrected(RuleCatalogue):
        def load(self, mode, scenario_id):
            loaded = catalogue.load(mode, scenario_id)
            rules = dict(loaded.rule_set.rules)
            rule = rules["birth_record_express"]
            fee = rule.fee.model_copy(update={"paise": 99_900})
            rules[rule.id] = rule.model_copy(update={"fee": fee})
            return replace(loaded, rule_set=replace(loaded.rule_set, rules=rules))

    return Corrected()


def test_changed_rules_ask_for_a_new_plan_and_keep_the_old_one(browser: Browser, other_rules):
    saved = browser.save()
    path = f"/{saved['id']}"
    other_rules(shorter(get_catalogue()))
    outdated = browser.ok("GET", path)
    check = outdated["plan"]["check"]
    assert (check["is_current"], check["case_changed"], check["rules_changed"]) == (
        False,
        False,
        True,
    )
    assert check["changed_routes"] == ["birth_record_express"]
    assert outdated["plan"]["response"] == saved["plan"]["response"]
    assert browser.list()[0]["status"] == "needs_plan"
    assert browser.error("POST", f"{path}/events", to_record(saved, REFUSAL)) == (
        409,
        "saved_plan_outdated",
    )

    renewed = browser.ok("POST", f"{path}/plans")
    assert renewed["plan"]["version"] == 2
    assert renewed["plan"]["check"]["is_current"]
    assert renewed["plan"]["rules_version"] != saved["plan"]["rules_version"]
    newest, first = browser.ok("GET", f"{path}/history")["entries"]
    assert (newest["cause"], newest["rules_changed"]) == ("planned_again", True)
    old = browser.ok("GET", f"{path}/plans/1")["plan"]
    assert old["response"] == saved["plan"]["response"]
    assert old["rules_version"] == first["rules_version"] == saved["plan"]["rules_version"]


def test_real_cases_stay_without_a_plan_until_rules_are_verified(browser: Browser, other_rules):
    case = get_catalogue().examples()[0].case().model_dump(mode="json")
    body = {"case": case, "preferences": {}, "request_id": str(uuid4())}
    saved = browser.ok("POST", "", body, status=201)
    assert saved["mode"] == "verified"
    assert saved["plan"]["response"]["result"]["plan"] is None
    assert browser.list()[0]["status"] == "on_hold"

    # Once a rule is verified (here: TEST ONLY, in memory) the plan is out of date.
    other_rules(ApprovedCatalogue())
    check = browser.ok("GET", f"/{saved['id']}")["plan"]["check"]
    assert not check["is_current"]
    planned = browser.ok("POST", f"/{saved['id']}/plans")
    assert planned["plan"]["response"]["result"]["plan"] is not None
    # And back: a plan with rules that are no longer verified may not be followed.
    other_rules(get_catalogue())
    check = browser.ok("GET", f"/{saved['id']}")["plan"]["check"]
    assert not check["is_current"]
    assert check["unusable_routes"]


def test_a_saved_case_cannot_change_between_real_and_fictional(browser: Browser):
    saved = browser.save()
    real = get_catalogue().examples()[0].case().model_dump(mode="json")
    body = to_update(saved) | {"case": real}
    assert browser.error("PUT", f"/{saved['id']}", body) == (422, "invalid_case")


# Expiry and deletion


def test_use_extends_the_time_and_absence_ends_it(browser: Browser, engine: Engine):
    saved = browser.save()
    age(engine, 29)
    response = browser.send("GET", f"/{saved['id']}")
    assert response.json()["expires_at"] > saved["expires_at"][:16]  # 30 days from now again.
    assert "Max-Age=2592000" in response.headers["set-cookie"]

    age(engine, 31)
    for method, path, body in every_request(saved):
        assert browser.error(method, path, body) == (401, "no_saved_cases")
    assert browser.list() == []


def test_one_case_can_expire_before_the_others(browser: Browser, engine: Engine):
    old, used = browser.save(), browser.save("deadlock")
    age(engine, 31, only=old["id"])
    assert browser.error("GET", f"/{old['id']}") == (404, "saved_case_not_found")
    assert [entry["id"] for entry in browser.list()] == [used["id"]]


def test_an_expired_key_is_replaced(browser: Browser, engine: Engine):
    browser.save()
    before = browser.key
    age(engine, 31)
    browser.save("deadlock")
    assert browser.key != before
    assert len(browser.list()) == 1


def test_cleaning_up_removes_only_what_expired(
    browser: Browser, engine: Engine, database: Database, monkeypatch: pytest.MonkeyPatch, capsys
):
    monkeypatch.setattr(cleanup_sessions, "BATCH", 2)
    monkeypatch.setattr(cleanup_sessions, "get_database", lambda: database)
    for _ in range(5):
        browser.save()
    age(engine, 31)
    fresh = Browser()
    kept, old = fresh.save(), fresh.save("deadlock")
    age(engine, 31, only=old["id"])
    rules = count(engine, "rule_catalogues")

    assert cleanup_sessions.main(["--dry-run"]) == 0
    assert "Expired: 6 cases, 1 browser keys" in capsys.readouterr().out
    assert count(engine, "recovery_sessions") == 7
    assert cleanup_sessions.main([]) == 0
    assert "Deleted: 6 cases, 1 browser keys" in capsys.readouterr().out

    assert counts(engine) == (1, 1, 1, 0)
    assert count(engine, "rule_catalogues") == rules
    assert fresh.ok("GET", f"/{kept['id']}") == kept
    with database.transaction() as db:
        assert count_expired(db) == (0, 0)


def test_cleaning_up_reports_a_database_that_is_down(monkeypatch: pytest.MonkeyPatch, capsys):
    class Down:
        def transaction(self):
            raise DatabaseError("cannot connect")

        def close(self):
            pass

    monkeypatch.setattr(cleanup_sessions, "get_database", Down)
    assert cleanup_sessions.main([]) == 1
    assert "Not done" in capsys.readouterr().err


def test_deleting_is_for_good(browser: Browser, engine: Engine):
    saved, other = browser.save(), browser.save("deadlock")
    browser.record(saved, REFUSAL)
    key = browser.key
    browser.ok("DELETE", f"/{saved['id']}", status=204)
    for method, path, body in every_request(saved):
        assert browser.error(method, path, body) == (404, "saved_case_not_found")
    assert [entry["id"] for entry in browser.list()] == [other["id"]]
    assert counts(engine) == (1, 1, 1, 0)

    # With the last case, the key goes as well: here and in the browser.
    browser.ok("DELETE", f"/{other['id']}", status=204)
    assert browser.key is None
    assert count(engine, "session_owners") == 0
    browser.http.cookies.set(COOKIE, key)
    assert browser.error("GET", f"/{other['id']}") == (401, "no_saved_cases")


def test_no_connection_is_kept_that_the_server_may_close_at_any_moment(browser: Browser):
    """Next.js would use it again, and lose the request without telling why."""
    saved = browser.save()
    for method, path, body, status in (
        ("GET", "", None, 200),
        ("PUT", f"/{saved['id']}", {}, 422),
        ("GET", f"/{uuid4()}", None, 404),
        ("DELETE", f"/{saved['id']}", None, 204),
    ):
        response = browser.send(method, path, body)
        assert (response.status_code, response.headers["connection"]) == (status, "close")
    assert "connection" not in browser.http.get("/api/v1/scenarios").headers


# Applications in progress

REPORT = "loss_report_online"
STARTED = {
    "type": "application_started",
    "route": REPORT,
    "started_on": "2026-12-01",
    "visits_done": 1,
    "time_left": "reported",
    "days_left": 6,
}
UPDATED = STARTED | {"type": "progress_updated", "fee_paid": True, "days_left": 2}
RECOVERED = {"type": "item_recovered", "item": "EX_LOSS_REPORT", "route": REPORT}


@pytest.fixture
def on_day(monkeypatch: pytest.MonkeyPatch) -> Callable[[date], None]:
    def change(day: date) -> None:
        monkeypatch.setattr(progress, "current_day", lambda: day)
        monkeypatch.setattr(recovery_sessions, "current_day", lambda: day)

    change(date(2026, 12, 29))
    return change


def test_progress_is_saved_and_every_earlier_plan_stays(browser: Browser, on_day):
    saved = browser.save()
    path = f"/{saved['id']}"
    plans = [saved["plan"]["response"]]
    for event in (STARTED, UPDATED, RECOVERED):
        saved = browser.record(saved, event)["saved"]
        plans.append(saved["plan"]["response"])
        assert browser.ok("GET", path) == saved
    assert [len(p["case"]["in_progress"]) for p in plans] == [0, 1, 1, 0]
    assert [entry["days_left"] for p in plans for entry in p["progress"]] == [6, 2]
    assert "EX_LOSS_REPORT" in saved["case"]["held"]
    for version, response in enumerate(plans, start=1):
        old = browser.ok("GET", f"{path}/plans/{version}")
        assert old["plan"]["response"] == response
    history = browser.ok("GET", f"{path}/history")
    events = [entry["event"]["type"] for entry in history["entries"][:-1]]
    assert events == ["item_recovered", "progress_updated", "application_started"]
    assert history["names"][REPORT]


def test_the_list_counts_applications_in_progress(browser: Browser, on_day):
    saved = browser.record(browser.save(), STARTED)["saved"]
    (entry,) = browser.list()
    assert (entry["applications_in_progress"], entry["applications_done"]) == (1, 0)
    browser.record(saved, RECOVERED)
    (entry,) = browser.list()
    assert (entry["applications_in_progress"], entry["applications_done"]) == (0, 1)


def test_days_that_are_only_a_minimum_are_marked_as_such(browser: Browser, on_day):
    unknown = UPDATED | {"time_left": "unknown", "days_left": None}
    saved = browser.record(browser.save(), STARTED)["saved"]
    assert [e["days_are_minimum"] for e in browser.list()] == [False]
    reply = browser.record(saved, unknown)
    days = reply["changes"]["remaining_days"]
    assert (days["before_is_minimum"], days["after_is_minimum"]) == (False, True)
    assert "at least" in reply["changes"]["notifications"][-1]["text"]
    assert [e["days_are_minimum"] for e in browser.list()] == [True]
    browser.record(reply["saved"], UPDATED)
    history = browser.ok("GET", f"/{saved['id']}/history")["entries"]
    assert [e["days_are_minimum"] for e in history] == [False, True, False, False]


def test_progress_changes_only_through_events(browser: Browser, on_day):
    saved = browser.record(browser.save(), STARTED)["saved"]
    path = f"/{saved['id']}"
    assert browser.error("PUT", path, to_update(saved, {"in_progress": []})) == (
        422,
        "invalid_case",
    )
    # Other answers can be corrected, and the application stays.
    edited = browser.ok("PUT", path, to_update(saved, {"facts": {}}))
    assert edited["case"]["in_progress"] == saved["case"]["in_progress"]


def test_two_tabs_cannot_both_start_an_application(browser: Browser, engine: Engine, on_day):
    saved = browser.save()
    path = f"/{saved['id']}/events"
    with ThreadPoolExecutor(2) as pool:
        sent = [pool.submit(browser.send, "POST", path, to_record(saved, STARTED)) for _ in "ab"]
        answers = sorted(entry.result().status_code for entry in sent)
    assert answers == [200, 409]
    assert count(engine, "replanning_events") == 1
    assert len(browser.ok("GET", f"/{saved['id']}")["case"]["in_progress"]) == 1


def test_a_lost_reply_does_not_start_it_twice(browser: Browser, engine: Engine, on_day):
    saved = browser.save()
    body = to_record(saved, STARTED)
    path = f"/{saved['id']}/events"
    assert browser.ok("POST", path, body) == browser.ok("POST", path, body)
    assert count(engine, "replanning_events") == 1


def test_a_plan_with_progress_is_counted_anew_each_day(browser: Browser, on_day):
    saved = browser.record(browser.save(), STARTED)["saved"]
    path = f"/{saved['id']}/plans"
    assert browser.ok("POST", path)["plan"]["version"] == 2  # Still the same day.
    on_day(date(2027, 1, 1))
    later = browser.ok("POST", path)
    assert later["plan"]["version"] == 3
    assert later["plan"]["response"]["counted_from"] == "2027-01-01"
    assert later["plan"]["response"]["progress"][0]["days_left"] == 3
    on_day(date(2027, 2, 1))
    overdue = browser.ok("POST", path)
    assert overdue["plan"]["response"]["progress"][0]["is_overdue"]
    assert overdue["case"]["in_progress"] == saved["case"]["in_progress"]


def test_without_progress_a_plan_is_not_made_again_each_day(browser: Browser, on_day):
    saved = browser.save()
    on_day(date(2027, 1, 1))
    assert browser.ok("POST", f"/{saved['id']}/plans")["plan"]["version"] == 1


def test_cases_saved_before_there_was_progress_stay_usable(
    browser: Browser, engine: Engine, on_day
):
    """Rows as the earlier version wrote them: none of the new fields exists."""
    saved = browser.save()
    step = "{result,plan,steps,0,%s}"
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE case_revisions SET case_state = case_state - 'in_progress'")
        )
        connection.execute(
            text(
                "UPDATE plans SET snapshot = (snapshot - 'progress' - 'checklist' - 'counted_from')"
                f" #- '{step % 'progress'}' #- '{step % 'dates_open'}'"
                " #- '{result,plan,open_ended}' #- '{board,in_progress}'"
            )
        )
    path = f"/{saved['id']}"
    opened = browser.ok("GET", path)
    assert opened["case"]["in_progress"] == []
    assert opened["plan"]["check"]["is_current"]
    # Worked out again from the same rules, so nothing is missing on the page.
    checklist = saved["plan"]["response"]["checklist"]
    assert opened["plan"]["response"]["checklist"] == checklist
    assert browser.ok("GET", f"{path}/plans/1")["plan"]["response"]["checklist"] is None
    started = browser.record(opened, STARTED)["saved"]
    assert started["plan"]["response"]["board"]["in_progress"] == [REPORT]


def test_another_browser_cannot_touch_progress(browser: Browser, engine: Engine, on_day):
    saved = browser.record(browser.save(), STARTED)["saved"]
    before = counts(engine)
    stranger = Browser()
    stranger.save()
    for event in (UPDATED, RECOVERED, {"type": "application_stopped", "route": REPORT}):
        answer = stranger.error("POST", f"/{saved['id']}/events", to_record(saved, event))
        assert answer == (404, "saved_case_not_found")
    assert browser.ok("GET", f"/{saved['id']}") == saved
    assert counts(engine)[3] == before[3]


def test_nothing_personal_is_stored_with_progress(browser: Browser, engine: Engine, on_day):
    saved = browser.save()
    path = f"/{saved['id']}/events"
    for extra in ({"reference": "AB12345"}, {"notes": "call me"}, {"phone": "9999999999"}):
        assert browser.send("POST", path, to_record(saved, STARTED | extra)).status_code == 422
    browser.record(saved, STARTED)
    with engine.connect() as connection:
        stored = connection.scalar(
            text("SELECT case_state->'in_progress'->0 FROM case_revisions WHERE number = 2")
        )
    assert set(stored) == {
        "route", "started_on", "reported_on", "fee_paid", "paid_paise", "visits_done",
        "time_left", "days_left",
    }  # fmt: skip
