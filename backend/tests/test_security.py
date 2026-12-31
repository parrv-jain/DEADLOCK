"""Headers, addresses, logs and secrets. Saved cases have their own tests in test_sessions_api.py,
and limits in test_traffic.py. What each protects against: SECURITY.md."""

import json
import logging
import re
import subprocess
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_extraction import FakeModel

from app import check_production, main
from app.config import BACKEND_DIR, Settings, get_settings
from app.db.session import Database, get_database
from app.extraction.limits import Limits
from app.extraction.provider import Failure, ProviderError
from app.logs import _RequestId
from app.main import app, create_app
from app.services import planning
from app.services.catalogue import get_catalogue
from app.services.extraction import Assistant, get_assistant

WEBSITE = "https://deadlock.example"
FLOOD = get_catalogue().scenario("flood").case().model_dump(mode="json")
client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    settings = get_settings().model_copy(update={"cors_origins": (WEBSITE,)})
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return create_app()


# Headers


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/api/v1/scenarios", 200),
        ("GET", "/api/v1/sessions", 503),
        ("GET", "/health/live", 200),
        ("GET", "/nowhere", 404),
        ("POST", "/api/v1/plan", 422),
        ("DELETE", "/api/v1/plan", 405),
    ],
)
def test_every_answer_is_private_and_harmless(method: str, path: str, status: int):
    app.dependency_overrides[get_database] = lambda: Database(None)
    try:
        response = client.request(method, path)
    finally:
        app.dependency_overrides.pop(get_database)
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "strict-transport-security" not in response.headers  # Not without HTTPS.


def test_an_unexpected_error_has_the_headers_and_no_details(monkeypatch: pytest.MonkeyPatch):
    def broken(*_: object, **__: object):
        raise RuntimeError("password=hunter2 C:/secret/path")

    monkeypatch.setattr(planning, "make_plan", broken)
    response = client.post("/api/v1/plan", json={"case": FLOOD})
    assert (response.status_code, response.json()["error"]["code"]) == (500, "internal_error")
    assert response.headers["cache-control"] == "no-store"
    assert "hunter2" not in response.text and "secret" not in response.text


def test_production_asks_for_https_and_has_no_developer_pages(production: FastAPI):
    http = TestClient(production)
    response = http.get("/api/v1/health")
    assert response.headers["strict-transport-security"] == "max-age=31536000"
    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert http.get(path).status_code == 404
    assert client.get("/docs").status_code == 200  # On a developer's computer.


# Other websites


@pytest.mark.parametrize(
    "origin",
    ["https://evil.example", "null", f"{WEBSITE}.evil.example", "http://deadlock.example",
     "https://deadlock.example:444", "http://localhost:3000"],
)  # fmt: skip
def test_only_our_website_may_read_answers(production: FastAPI, origin: str):
    http = TestClient(production)
    answer = http.get("/api/v1/scenarios", headers={"Origin": origin})
    assert "access-control-allow-origin" not in answer.headers
    preflight = http.options(
        "/api/v1/plan", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert preflight.status_code == 400

    allowed = http.get("/api/v1/scenarios", headers={"Origin": WEBSITE}).headers
    assert allowed["access-control-allow-origin"] == WEBSITE
    assert "access-control-allow-credentials" not in allowed


def test_host_and_forwarded_headers_change_nothing():
    plain = client.get("/api/v1/scenarios")
    invented = {
        "Host": "evil.example",
        "X-Forwarded-Host": "evil.example",
        "X-Forwarded-Proto": "https",
        "X-Forwarded-For": "127.0.0.1",
        "Forwarded": "for=127.0.0.1;host=evil.example",
        "X-Original-URL": "/api/v1/sessions",
        "X-HTTP-Method-Override": "DELETE",
    }
    changed = client.get("/api/v1/scenarios", headers=invented)
    assert (changed.status_code, changed.content) == (plain.status_code, plain.content)
    assert "evil.example" not in str(changed.headers)
    # A redirect to the address without the slash would lead to the host that the request names.
    for path in ("/api/v1/scenarios/", "/api/v1/sessions/", "/health/"):
        answer = client.get(path, headers=invented, follow_redirects=False)
        assert answer.status_code == 404 and "location" not in answer.headers


# Logs


@pytest.fixture
def lines(caplog: pytest.LogCaptureFixture) -> Iterator[list[str]]:
    """As they would be written, with the ID of the request."""
    written: list[str] = []

    class Keep(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            written.append(f"{record.request_id} {record.name} {record.getMessage()}")

    handler, logger = Keep(), logging.getLogger("deadlock")
    handler.addFilter(_RequestId())
    logger.addHandler(handler)
    caplog.set_level(logging.INFO, "deadlock")
    yield written
    logger.removeHandler(handler)


def test_a_request_can_be_found_in_the_log(lines: list[str]):
    response = client.post(
        "/api/v1/plan", json={"case": FLOOD}, headers={"X-Request-ID": "chosen-by-client"}
    )
    request_id = response.headers["x-request-id"]
    assert re.fullmatch(r"[0-9a-f]{16}", request_id)
    plan, request = lines
    assert re.fullmatch(
        rf"{request_id} deadlock.plan outcome=complete solver=optimal objective=fastest ms=\d+",
        plan,
    )
    line = rf"{request_id} deadlock.request method=POST route=/api/v1/plan status=200 ms=\d+"
    assert re.fullmatch(line, request)


def test_the_log_has_no_address_and_no_content(lines: list[str]):
    client.get("/api/v1/scenarios/flood?name=Somebody")
    client.get("/somebody/ABCDE1234F")
    client.post("/api/v1/plan", json={"case": FLOOD | {"held": ["ABCDE1234F"]}})
    client.post("/api/v1/plan", content=b"{ABCDE1234F", headers={"Content-Type": "text/plain"})
    client.request("ABCDE1234F", "/api/v1/plan")
    client.get("/health/live")  # Asked all the time, so it is not written down.
    text = "\n".join(lines)
    assert len(lines) == 5
    assert "route=/api/v1/scenarios/{scenario_id}" in text and "(no such address)" in text
    for private in ("ABCDE1234F", "omebody", "EX_", "testclient", "flood"):
        assert private not in text


# Health


def ready() -> dict:
    response = client.get("/health/ready")
    assert response.status_code == 200
    return response.json()


def test_the_server_is_ready_without_a_database_or_ai():
    app.dependency_overrides[get_database] = lambda: Database(None)
    app.dependency_overrides[get_assistant] = lambda: Assistant(
        False, None, Limits(per_minute=1, at_once=1), 2_000
    )
    try:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert ready() == {"planning": "ok", "database": "not_configured", "ai": "off"}
    finally:
        app.dependency_overrides.pop(get_database)


def test_readiness_says_whether_ai_answers_without_asking_it():
    model = FakeModel(ProviderError(Failure.UNAVAILABLE, "HTTP 503"))
    assistant = Assistant(True, model, Limits(per_minute=9, at_once=2), 2_000)
    app.dependency_overrides[get_assistant] = lambda: assistant
    app.dependency_overrides[get_database] = lambda: Database(None)
    story = {"description": "A flood.", "case": {"mode": "demo", "scenario_id": "flood"}}
    try:
        assert ready()["ai"] == "configured"
        assert client.post("/api/v1/extract", json=story).status_code == 503
        assert ready()["ai"] == "failing"
        assistant.failed_at -= 301
        assert ready()["ai"] == "configured"
        model.answer = ProviderError(Failure.REFUSED)  # About the text, not about the service.
        client.post("/api/v1/extract", json=story)
        assert ready()["ai"] == "configured"
    finally:
        app.dependency_overrides.pop(get_database)
    assert len(model.prompts) == 2


# Configuration


def settings_with(**changes: object) -> Settings:
    return Settings(_env_file=None, **changes)


def test_the_check_before_deployment_finds_unsafe_settings():
    local = {f.text.split()[0] for f in check_production.check_settings(settings_with()) if f.must}
    assert local == {"CORS_ORIGINS", "Every", "TRUSTED_PROXY_HOPS"}
    good = settings_with(
        cors_origins=WEBSITE, trusted_proxy_hops=1, cleanup_every_hours=24,
        database_url="postgresql+psycopg://a:b@localhost/c", max_concurrent_plans=1,
    )  # fmt: skip
    assert {f.kind for f in check_production.check_settings(good)} == {"ok"}
    for change, kind in (
        ({"ai_real_cases": True}, "MUST FIX"),
        ({"trusted_proxy_hops": 0}, "MUST FIX"),
        ({"cors_origins": (*WEBSITE, "http://other.example")}, "MUST FIX"),
        ({"plans_per_minute": 100_000}, "advice"),
        ({"solver_time_limit_seconds": 60}, "advice"),
        ({"cleanup_every_hours": 0}, "advice"),
        ({"database_url": None}, "advice"),
    ):
        changed = good.model_copy(update=change)
        assert kind in {f.kind for f in check_production.check_settings(changed)}, change


def test_the_check_notices_missing_demonstrations(monkeypatch):
    found = list(check_production.check_rules(get_catalogue()))
    assert {f.kind for f in found} == {"ok"}
    assert "Verified by a person: 2." in found[-1].text
    monkeypatch.setattr(type(get_catalogue()), "scenarios", lambda _: [])
    (missing,) = [f for f in check_production.check_rules(get_catalogue()) if f.must]
    assert "tests/fixtures/rules" in missing.text


def test_the_check_never_claims_what_only_a_person_can_see(monkeypatch, capsys):
    good = settings_with(cors_origins=WEBSITE, trusted_proxy_hops=1, cleanup_every_hours=24)
    monkeypatch.setattr(check_production, "get_settings", lambda: good)
    monkeypatch.setattr(check_production, "get_database", lambda: Database(None))
    assert check_production.main() == 0
    lines = capsys.readouterr().out.splitlines()
    for word in ("Backups are made", "Only ports 80 and 443", "certificate is renewed"):
        (line,) = [line for line in lines if word in line]
        assert line.startswith("confirm")


# Secrets

SECRETS = {
    "Google API key": re.compile(rb"AIza[0-9A-Za-z_\-]{35}|\bAQ\.[0-9A-Za-z_\-]{30,}"),
    "GitHub token": re.compile(rb"\bgh[pousr]_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{50,}"),
    "private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/]"),
}
ADDRESS = re.compile(rb"postgres(?:ql)?(?:\+\w+)?://[^\s:/@]+:([^\s@{}]+)@([\w.\-]+)")
HARMLESS = {b"localhost", b"127.0.0.1", b"host"}  # Examples and tests of the settings.
PRIVATE_FILES = re.compile(r"(^|/)\.env(\.local|\.production)?$|\.(dump|sql\.gz|pem|key|log)$")


def test_no_secret_is_tracked():
    """Looks at every file that Git tracks, and at new ones that are not ignored."""
    root = BACKEND_DIR.parent
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(command, cwd=root, capture_output=True, check=True).stdout
    names = [name for name in listed.decode().split("\0") if name and (root / name).is_file()]
    assert len(names) > 100
    assert [name for name in names if PRIVATE_FILES.search(name)] == []
    own = get_settings()
    real = [
        secret.get_secret_value().encode()
        for secret in (own.gemini_api_key, own.database_url)
        if secret and len(secret.get_secret_value()) > 10
    ]
    found = []
    for name in names:
        content = (root / name).read_bytes()
        found += [f"{name}: {kind}" for kind, pattern in SECRETS.items() if pattern.search(content)]
        found += [
            f"{name}: database address"
            for match in ADDRESS.finditer(content)
            if match[2] not in HARMLESS and not match[2].endswith((b".example", b".invalid"))
        ]
        found += [f"{name}: a secret from .env" for secret in real if secret in content]
    assert found == []


def test_the_example_settings_contain_no_secret_and_switch_nothing_dangerous_on():
    lines = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8").splitlines()
    example = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))
    assert example["GEMINI_API_KEY"] == ""
    assert "CHANGE_ME" in example["DATABASE_URL"]
    assert example["AI_REAL_CASES"] == "false"
    assert example.keys() <= {name.upper() for name in Settings.model_fields}


# Requests that try to decide what only the server decides


@pytest.mark.parametrize(
    "change",
    [
        {"rules": [{"id": "x", "status": "verified"}]},
        {"rule_status": "verified"},
        {"today": "2026-01-01"},
        {"plan": {"steps": []}},
        {"available": ["EX_CITIZEN_CARD"]},
        {"mode": "official"},
        {"scenario_id": "../../rules/pan"},
        {"facts": {"EX_AGE_YEARS": 123456789012}},
        {"facts": {"EX_AGE_YEARS": "34"}},
        {"facts": {"EX_BIRTH_REGISTERED": "yes"}},
        {"held": ["1234 5678 9012"]},
        {"held": [f"A{n}" for n in range(201)]},
        {"goals": "EX_CITIZEN_CARD"},
    ],
    ids=lambda change: next(iter(change)),
)
def test_a_case_cannot_bring_rules_plans_or_numbers(change: dict):
    response = client.post("/api/v1/plan", json={"case": FLOOD | change})
    assert response.status_code == 422
    assert "1234" not in response.text


def test_preferences_and_limits_cannot_be_overstretched():
    for extra in (
        {"time_limit_seconds": 61},
        {"time_limit_seconds": 0},
        {"preferences": {"objective": "free"}},
        {"preferences": {"objective": "balanced", "weights": {"time": 101}}},
        {"preferences": {"objective": "balanced", "weights": {"time": 0, "cost": 0, "visits": 0}}},
        {"preferences": {"objective": "balanced", "weights": {"time": -1}}},
    ):
        assert client.post("/api/v1/plan", json={"case": FLOOD} | extra).status_code == 422


def test_unverified_rules_give_no_plan_whatever_a_request_claims():
    """Claiming an application or a history must not bring an unverified rule into a plan."""
    listing = client.get("/api/v1/rules").json()["rules"]
    rules = [rule for rule in listing if rule["status"] != "verified"]
    assert len(rules) == 33
    day = {"started_on": "2026-01-02", "reported_on": "2026-01-02"}
    for route in rules:
        case = {
            "mode": "verified",
            "goals": [route["obtains"]],
            "in_progress": [{"route": route["id"], **day, "time_left": "reported", "days_left": 0}],
        }
        response = client.post("/api/v1/plan", json={"case": case})
        assert response.status_code == 200, response.text
        result = response.json()["result"]
        assert (result["outcome"], result["plan"]) == ("blocked", None)
    started = {
        "case": {"mode": "verified", "goals": [rules[0]["obtains"]]},
        "event": {
            "type": "application_started",
            "route": rules[0]["id"],
            "started_on": "2026-01-02",
        },
    }
    assert client.post("/api/v1/replan", json=started).status_code == 422


def test_the_api_has_no_way_to_change_rules():
    specification = json.dumps(sorted(app.openapi()["paths"]))
    changing = [
        (method, path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if method in ("put", "patch", "delete") or (method == "post" and "sessions" in path)
    ]
    assert "rules" in specification
    assert {path.split("/")[3] for _, path in changing} == {"sessions"}
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert client.request(method, "/api/v1/rules", json={}).status_code == 405
