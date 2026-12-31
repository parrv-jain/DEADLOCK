"""Hosting where the backend has a public address of its own: only the website gets an answer."""

import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import check_production, main
from app.api.traffic import Traffic, get_traffic
from app.config import Settings

SECRET = "s3cret-" * 6
SITE = "https://deadlock.example"
PROOF = {"X-Deadlock-Proxy": SECRET}


@pytest.fixture
def hosted(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    settings = Settings(
        _env_file=None, api_proxy_secret=SECRET, cors_origins=(SITE,), reads_per_minute=2
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app, traffic = main.create_app(), Traffic(settings)
    app.dependency_overrides[get_traffic] = lambda: traffic
    return TestClient(app)


def test_only_the_website_gets_an_answer(hosted: TestClient, caplog: pytest.LogCaptureFixture):
    logging.getLogger("deadlock").propagate = True
    for headers in ({}, {"X-Deadlock-Proxy": "guess"}, {"Origin": SITE}, {"X-Deadlock-Proxy": ""}):
        for path in ("/api/v1/health", "/api/v1/sessions", "/health", "/health/ready", "/x"):
            answer = hosted.get(path, headers=headers)
            assert (answer.status_code, answer.json()["error"]["code"]) == (
                403,
                "origin_not_allowed",
            )
            assert answer.headers["strict-transport-security"]
    assert hosted.post("/api/v1/plan", json={}).status_code == 403
    assert hosted.get("/health/live").json() == {"status": "ok"}  # For the platform.
    assert hosted.get("/api/v1/health", headers=PROOF).status_code == 200
    assert SECRET not in caplog.text


def test_limits_count_for_the_visitor_that_the_website_names(hosted: TestClient):
    def ask(visitor: str, **more: str) -> int:
        headers = PROOF | {"X-Deadlock-Visitor": visitor} | more
        return hosted.get("/api/v1/health", headers=headers).status_code

    assert [ask("192.0.2.1") for _ in range(3)] == [200, 200, 429]
    assert ask("192.0.2.1", **{"X-Forwarded-For": "192.0.2.77"}) == 429  # Not believed.
    assert ask("192.0.2.2") == 200
    # Without an address, all share one limit instead of having none.
    assert [ask("nonsense"), ask(""), ask("more nonsense")] == [200, 200, 429]


def test_the_secret_must_be_long_and_the_only_source_of_addresses():
    def settings(**values: object) -> Settings:
        return Settings(_env_file=None, **values)

    assert settings(api_proxy_secret=" ").api_proxy_secret is None
    with pytest.raises(ValidationError) as short:
        settings(api_proxy_secret="hunter2")
    assert "hunter2" not in str(short.value)
    with pytest.raises(ValidationError, match="TRUSTED_PROXY_HOPS must be 0"):
        settings(api_proxy_secret=SECRET, trusted_proxy_hops=1)
    good = settings(api_proxy_secret=SECRET, cors_origins=(SITE,))
    assert not [f for f in check_production.check_settings(good) if f.must]
