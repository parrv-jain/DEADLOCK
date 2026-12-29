"""Limits for one visitor and for everybody. See app/api/traffic.py."""

import asyncio
import json
import threading
from collections.abc import Callable, Iterator

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.requests import Request
from test_extraction import FakeModel, answer

from app.api import errors, traffic
from app.api.traffic import (
    HOUR,
    MINUTE,
    MOST_CLIENTS,
    Gate,
    Rate,
    Rates,
    Traffic,
    client_of,
    get_traffic,
)
from app.config import get_settings
from app.extraction.limits import Limits
from app.main import app
from app.services import planning
from app.services.catalogue import get_catalogue
from app.services.errors import Busy
from app.services.extraction import Assistant, get_assistant

FLOOD = {"case": get_catalogue().scenario("flood").case().model_dump(mode="json")}


@pytest.fixture
def limit() -> Iterator[Callable[..., None]]:
    def use(**settings: int) -> None:
        limited = Traffic(get_settings().model_copy(update=settings))
        app.dependency_overrides[get_traffic] = lambda: limited

    yield use


def visitor(address: str = "203.0.113.5") -> TestClient:
    return TestClient(app, client=(address, 50_000))


# Rates


def test_requests_come_back_evenly():
    now = [0.0]
    rates = Rates(clock=lambda: now[0])
    three = (Rate("r", 3, MINUTE),)
    assert [rates.seconds_to_wait("a", three) for _ in range(5)] == [0, 0, 0, 20, 20]
    assert rates.seconds_to_wait("b", three) == 0  # Somebody else.
    now[0] = 19.0
    assert rates.seconds_to_wait("a", three) == 1
    now[0] = 20.0
    assert [rates.seconds_to_wait("a", three) for _ in range(2)] == [0, 20]


def test_a_refused_request_is_not_counted():
    now = [0.0]
    rates = Rates(clock=lambda: now[0])
    both = (Rate("minute", 2, MINUTE), Rate("hour", 3, HOUR))
    assert [rates.seconds_to_wait("a", both) for _ in range(9)][:3] == [0, 0, 30]
    now[0] = 30.0
    assert rates.seconds_to_wait("a", both) == 0  # The third of the hour, despite the refusals.
    now[0] = 90.0
    assert rates.seconds_to_wait("a", both) == HOUR // 3 - 90


def test_memory_stays_bounded_and_the_busiest_are_remembered():
    rates = Rates(clock=lambda: 0.0)
    ten = (Rate("r", 10, MINUTE),)
    for _ in range(10):
        assert rates.seconds_to_wait("busy", ten) == 0
    for number in range(MOST_CLIENTS + 10):
        rates.seconds_to_wait(str(number), ten)
    assert len(rates._full_at) <= MOST_CLIENTS
    assert rates.seconds_to_wait("busy", ten) > 0


# Who is asking


def request_from(address: str | None, *forwarded: str) -> Request:
    headers = [(b"x-forwarded-for", entry.encode()) for entry in forwarded]
    client = (address, 1) if address else None
    return Request({"type": "http", "headers": headers, "client": client})


@pytest.mark.parametrize(
    ("hops", "address", "forwarded", "client"),
    [
        (0, "203.0.113.5", (), "203.0.113.5"),
        # Without a proxy of ours the header is an invention. It gives nobody a limit of their own.
        (0, "203.0.113.5", ("1.2.3.4",), "forwarded"),
        (0, "1.2.3.4", ("1.2.3.4",), "forwarded"),
        # Our proxy adds the true address at the end. What comes before it is what the visitor sent.
        (1, "10.0.0.1", ("203.0.113.5",), "203.0.113.5"),
        (1, "10.0.0.1", ("1.2.3.4, 203.0.113.5",), "203.0.113.5"),
        (1, "10.0.0.1", ("1.2.3.4", "203.0.113.5"), "203.0.113.5"),
        (2, "10.0.0.1", ("1.2.3.4, 203.0.113.5, 10.9.9.9",), "203.0.113.5"),
        # Fewer entries than proxies: it did not come through them.
        (1, "203.0.113.5", (), "unknown"),
        (2, "10.0.0.1", ("203.0.113.5",), "unknown"),
        (1, "10.0.0.1", ("<script>",), "unknown"),
        (0, None, (), "unknown"),
        # A household has a whole network of these.
        (0, "2001:db8:1:2:3:4:5:6", (), "2001:db8:1:2::/64"),
        (0, "2001:db8:1:2:ffff::1", (), "2001:db8:1:2::/64"),
        (0, "::ffff:203.0.113.5", (), "203.0.113.5"),
    ],
)
def test_who_a_limit_counts_for(hops: int, address: str | None, forwarded: tuple, client: str):
    assert client_of(request_from(address, *forwarded), hops) == client


# Over HTTP


def test_too_many_plans_from_one_address(limit: Callable[..., None]):
    limit(plans_per_minute=2)
    first = visitor()
    assert [first.post("/api/v1/plan", json=FLOOD).status_code for _ in range(2)] == [200, 200]
    refused = first.post("/api/v1/analyse", json=FLOOD)  # The same limit: both do the same work.
    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "too_many_requests"
    assert 0 < int(refused.headers["retry-after"]) <= 30
    assert visitor("203.0.113.6").post("/api/v1/plan", json=FLOOD).status_code == 200
    assert first.get("/api/v1/scenarios").status_code == 200  # Reading has a limit of its own.


def test_inventing_addresses_gains_nothing(limit: Callable[..., None]):
    limit(reads_per_minute=3)
    answers = [
        visitor().get("/api/v1/scenarios", headers={"X-Forwarded-For": f"198.51.100.{n}"})
        for n in range(5)
    ]
    assert [answer.status_code for answer in answers] == [200, 200, 200, 429, 429]


def test_every_address_of_the_api_has_a_limit():
    """A new endpoint without one fails here."""
    free = {"/health/live"}

    def uses(dependant) -> bool:
        return any(hasattr(d.call, "use") or uses(d) for d in dependant.dependencies)

    routes = [route for route in _routes(app.router) if isinstance(route, APIRoute)]
    assert len(routes) > 20
    assert {route.path for route in routes if not uses(route.dependant)} <= free


def _routes(router) -> Iterator:
    for route in router.routes:
        nested = getattr(route, "original_router", None) or getattr(route, "router", None)
        yield from _routes(nested) if nested else [route]


def test_one_visitor_cannot_use_up_the_descriptions(limit: Callable[..., None]):
    limit(ai_requests_per_client_minute=2)
    model = FakeModel(json.dumps(answer()))
    assistant = Assistant(True, model, Limits(per_minute=100, at_once=2), 2_000)
    app.dependency_overrides[get_assistant] = lambda: assistant
    story = {"description": "A flood.", "case": {"mode": "demo", "scenario_id": "flood"}}
    first = visitor()
    codes = [first.post("/api/v1/extract", json=story).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert visitor("203.0.113.6").post("/api/v1/extract", json=story).status_code == 200
    assert len(model.prompts) == 3


def test_waiting_plans_do_not_stop_the_rest(monkeypatch: pytest.MonkeyPatch, limit):
    """Each waiting request used to hold one of 40 threads, which every other request needs."""
    limit(max_concurrent_plans=2)
    release = threading.Event()
    make_plan = planning.make_plan

    def slow(*args, **kwargs):
        release.wait(10)
        return make_plan(*args, **kwargs)

    monkeypatch.setattr(planning, "make_plan", slow)

    async def story() -> list[int]:
        transport = httpx.ASGITransport(app, client=("203.0.113.5", 1))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            plans = [
                asyncio.create_task(http.post("/api/v1/plan", json=FLOOD, timeout=30))
                for _ in range(60)
            ]
            await asyncio.sleep(0.5)
            async with asyncio.timeout(2):
                assert (await http.get("/api/v1/scenarios")).status_code == 200
            release.set()
            return [answer.status_code for answer in await asyncio.gather(*plans)]

    codes = asyncio.run(story())
    assert set(codes) == {200, 503}
    assert codes.count(503) >= 50  # Told at once to come back, instead of waiting without end.


# The gate


def test_one_visitor_leaves_a_place_for_others():
    async def story():
        gate = Gate(places=2, per_client=1, in_line=4)
        order = []

        async def work(client: str, hold: asyncio.Event) -> None:
            async with gate.enter(client):
                order.append(client)
                await hold.wait()

        first, others = asyncio.Event(), asyncio.Event()
        tasks = [asyncio.create_task(work("greedy", first)) for _ in range(3)]
        await asyncio.sleep(0.1)
        tasks.append(asyncio.create_task(work("patient", others)))
        await asyncio.sleep(0.1)
        assert order == ["greedy", "patient"]  # Not behind the two that wait for their own place.
        first.set()
        others.set()
        await asyncio.gather(*tasks)
        assert order == ["greedy", "patient", "greedy", "greedy"]
        assert not gate._running and not gate._line

    asyncio.run(story())


def test_places_are_given_back_after_errors_and_cancellation(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(traffic, "SECONDS_IN_LINE", 0.1)

    async def story():
        gate = Gate(places=1, per_client=1, in_line=2)
        with pytest.raises(ZeroDivisionError):
            async with gate.enter("a"):
                raise ZeroDivisionError
        async with gate.enter("a"):
            with pytest.raises(Busy):  # Waited too long.
                async with gate.enter("b"):
                    raise AssertionError("must not run")
            waiting = asyncio.create_task(gate.enter("c").__aenter__())
            await asyncio.sleep(0.03)
            waiting.cancel()
            await asyncio.gather(waiting, return_exceptions=True)
        assert not gate._running and not gate._line

    asyncio.run(story())


def test_one_visitor_cannot_fill_the_line():
    async def story():
        gate = Gate(places=1, per_client=1, in_line=4)
        hold = asyncio.Event()

        async def work(client: str) -> str:
            try:
                async with gate.enter(client):
                    await hold.wait()
                    return "done"
            except Busy:
                return "busy"

        greedy = [asyncio.create_task(work("greedy")) for _ in range(6)]
        await asyncio.sleep(0.05)
        patient = asyncio.create_task(work("patient"))
        await asyncio.sleep(0.05)
        hold.set()
        assert await patient == "done"
        assert sorted(await asyncio.gather(*greedy)) == ["busy"] * 3 + ["done"] * 3

    asyncio.run(story())


# Requests that arrive slowly


def test_a_request_that_does_not_arrive_is_given_up(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(errors, "SECONDS_TO_ARRIVE", 0.2)
    sent = []

    async def story():
        parts = iter([{"type": "http.request", "body": b'{"case"', "more_body": True}])

        async def receive():
            if part := next(parts, None):
                return part
            await asyncio.sleep(60)

        async def send(message):
            sent.append(message)

        path = "/api/v1/plan"
        scope = {
            "type": "http", "method": "POST", "path": path, "raw_path": path.encode(),
            "query_string": b"", "root_path": "", "scheme": "http", "http_version": "1.1",
            "headers": [(b"content-type", b"application/json")],
            "client": ("203.0.113.5", 1), "server": ("testserver", 80),
        }  # fmt: skip
        await asyncio.wait_for(app(scope, receive, send), 5)

    asyncio.run(story())
    assert sent[0]["status"] == 408
    assert b"request_too_slow" in sent[1]["body"]
