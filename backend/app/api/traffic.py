"""How much of this server one visitor, and all visitors together, may use.

A *rate* limits how often something is asked, for each network address. A *gate* limits how much
runs at the same time, and keeps places free, so that one visitor cannot occupy the server alone.
Both live in the memory of this process: several processes would each have their own.
"""

import asyncio
import math
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from ipaddress import IPv6Address, ip_address, ip_network
from threading import Lock
from typing import Annotated, Any

from fastapi import Depends, Request

from app.config import Settings, get_settings
from app.services.errors import Busy, TooManyRequests

MINUTE, HOUR, DAY = 60, 3_600, 86_400
MOST_CLIENTS = 20_000  # Remembered at once. Keeps the memory bounded if addresses are changed.
SECONDS_IN_LINE = 5.0
LOOK_AGAIN_AFTER = 0.02
STORED_AT_ONCE = 8  # Below the size of the connection pool, and far below the 40 worker threads.
UNKNOWN_CLIENT = "unknown"


class Use(StrEnum):
    READ = "read"
    PLAN = "plan"
    OPEN = "open"  # Reads the database.
    CHANGE = "change"  # Writes to the database.
    CHANGE_AND_PLAN = "change_and_plan"
    DESCRIBE = "describe"  # Costs quota at the AI service.


@dataclass(frozen=True)
class Rate:
    """At most `requests` at once, which then come back evenly over `seconds`."""

    name: str
    requests: int
    seconds: int


class Rates:
    """Remembers one number for each client and rate: when the client has all of it back."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._full_at: dict[tuple[str, str], float] = {}
        self._lock = Lock()

    def seconds_to_wait(self, client: str, rates: tuple[Rate, ...]) -> int:
        """0 if the request may go on. Only then is it counted."""
        with self._lock:
            now = self._clock()
            waits = [self._full(client, rate, now) + _each(rate) - rate.seconds for rate in rates]
            if (longest := max(waits, default=0.0)) > 1e-6:
                return math.ceil(longest)
            for rate in rates:
                full_in = self._full(client, rate, now) + _each(rate)
                self._full_at[(client, rate.name)] = now + full_in
            self._forget(now)
            return 0

    def _full(self, client: str, rate: Rate, now: float) -> float:
        return max(self._full_at.get((client, rate.name), now) - now, 0.0)

    def _forget(self, now: float) -> None:
        if len(self._full_at) <= MOST_CLIENTS:
            return
        self._full_at = {key: at for key, at in self._full_at.items() if at > now}
        if len(self._full_at) > MOST_CLIENTS:  # Keep those that have used the most.
            most_used = sorted(self._full_at.items(), key=lambda entry: -entry[1])
            self._full_at = dict(most_used[: MOST_CLIENTS // 2])


def _each(rate: Rate) -> float:
    return rate.seconds / rate.requests


@dataclass(eq=False)  # Two requests of one client are still two.
class _Waiting:
    client: str


class Gate:
    """Lets a few requests run at a time. The others wait in line, but not for long."""

    def __init__(self, places: int, per_client: int, in_line: int) -> None:
        self._places = places
        self._per_client = per_client
        self._in_line = in_line
        self._running: Counter[str] = Counter()
        self._line: list[_Waiting] = []
        self._lock = Lock()

    @asynccontextmanager
    async def enter(self, client: str) -> AsyncIterator[None]:
        await self._wait(client)
        try:
            yield
        finally:
            with self._lock:
                self._running[client] -= 1
                if not self._running[client]:
                    del self._running[client]

    async def _wait(self, client: str) -> None:
        request = _Waiting(client)
        with self._lock:
            if self._may_start(client):
                self._running[client] += 1
                return
            mine = sum(waiting.client == client for waiting in self._line)
            if len(self._line) >= self._in_line or mine >= math.ceil(self._in_line / 2):
                raise Busy(TRY_AGAIN)
            self._line.append(request)
        give_up_at = time.monotonic() + SECONDS_IN_LINE
        try:
            while time.monotonic() < give_up_at:
                await asyncio.sleep(LOOK_AGAIN_AFTER)
                with self._lock:
                    if self._next() is request:
                        self._running[client] += 1
                        return
            raise Busy(TRY_AGAIN)
        finally:
            with self._lock:
                self._line = [waiting for waiting in self._line if waiting is not request]

    def _next(self) -> _Waiting | None:
        """The first in line whose client has a place left."""
        return next((r for r in self._line if self._has_place(r.client)), None)

    def _may_start(self, client: str) -> bool:
        return self._next() is None and self._has_place(client)

    def _has_place(self, client: str) -> bool:
        return self._running.total() < self._places and self._running[client] < self._per_client


TRY_AGAIN = "Too many people are using this right now. Try again in a few seconds."


class Traffic:
    def __init__(self, settings: Settings, clock: Callable[[], float] = time.monotonic) -> None:
        self._hops = settings.trusted_proxy_hops
        self._rates = Rates(clock)
        read = Rate("read", settings.reads_per_minute, MINUTE)
        plan = Rate("plan", settings.plans_per_minute, MINUTE)
        change = Rate("change", settings.changes_per_hour, HOUR)
        self._allowed: dict[Use, tuple[Rate, ...]] = {
            Use.READ: (read,),
            Use.PLAN: (plan,),
            Use.OPEN: (read,),
            Use.CHANGE: (change,),
            Use.CHANGE_AND_PLAN: (change, plan),
            Use.DESCRIBE: (
                Rate("describe", settings.ai_requests_per_client_minute, MINUTE),
                Rate("describe_day", settings.ai_requests_per_client_day, DAY),
            ),
        }
        plans, ai = settings.max_concurrent_plans, settings.ai_max_concurrent
        stored = Gate(STORED_AT_ONCE, STORED_AT_ONCE // 2, in_line=2 * STORED_AT_ONCE)
        self._gates: dict[Use, Gate] = {
            Use.PLAN: Gate(plans, _share(plans), in_line=4 * plans),
            Use.OPEN: stored,
            Use.CHANGE: stored,
            Use.CHANGE_AND_PLAN: stored,
            Use.DESCRIBE: Gate(ai, _share(ai), in_line=0),
        }

    @asynccontextmanager
    async def admit(self, request: Request, use: Use) -> AsyncIterator[None]:
        client = client_of(request, self._hops)
        if wait := self._rates.seconds_to_wait(client, self._allowed[use]):
            raise TooManyRequests(wait)
        gate = self._gates.get(use)
        if gate is None:
            yield
            return
        async with gate.enter(client):
            yield


def _share(places: int) -> int:
    """All but one, so that somebody else always finds a place."""
    return max(1, places - 1)


def client_of(request: Request, hops: int) -> str:
    """The address that a limit counts for. Never logged or stored.

    Anybody can send `X-Forwarded-For`. Only the entries that our own proxies added at its end are
    true, and `hops` says how many those are. Without a proxy (0), whoever sends the header anyway
    shares one limit with all others who do, so inventing addresses gains nothing. That includes
    requests that uvicorn has already given an address from this header.
    """
    header = ",".join(request.headers.getlist("x-forwarded-for"))
    if hops == 0:
        address = "forwarded" if header else (request.client.host if request.client else "")
    else:
        entries = [entry.strip() for entry in header.split(",") if entry.strip()]
        address = entries[-hops] if len(entries) >= hops else ""
    return _network(address)


def _network(address: str) -> str:
    """One household gets a whole /64 of IPv6 addresses, so that counts as one client."""
    if address in ("forwarded", "testclient"):
        return address
    try:
        ip = ip_address(address)
    except ValueError:
        return UNKNOWN_CLIENT
    if isinstance(ip, IPv6Address):
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ip_network((ip.packed[:8] + bytes(8), 64)))
    return str(ip)


@lru_cache
def get_traffic() -> Traffic:
    return Traffic(get_settings())


def limited(use: Use) -> Any:
    """For the `dependencies` of a route. The place is given back before the answer is sent, so a
    slow reader does not keep it."""

    async def admitted(
        request: Request, traffic: Annotated[Traffic, Depends(get_traffic)]
    ) -> AsyncIterator[None]:
        async with traffic.admit(request, use):
            yield

    admitted.use = use  # type: ignore[attr-defined]  # Lets a test find routes without a limit.
    return Depends(admitted, scope="function")
