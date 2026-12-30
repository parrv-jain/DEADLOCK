"""How fast does the whole application answer, over HTTP and with a real database?

    python -m benchmarks.application             (from `backend`, about two minutes)

Starts a backend of its own with a disposable database, and removes both. The limits for each
visitor are lifted, because one computer plays everybody here. The number of plans at a time is not.
Close other programs first: on a busy computer the figures say little.
"""

import argparse
import contextvars
import json
import math
import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from statistics import median
from uuid import uuid4

import httpx
from fastapi import FastAPI
from sqlalchemy import Engine, event

from app.config import get_settings
from app.db.session import build_engine, get_engine
from app.services.progress import current_day
from benchmarks.memory import peak_megabytes
from tests.disposable import disposable_database, migrate

PORT = 8210
SITE = "http://localhost:3000"
API = f"http://127.0.0.1:{PORT}/api/v1"
UNLIMITED = {
    name: "100000" for name in ("READS_PER_MINUTE", "PLANS_PER_MINUTE", "CHANGES_PER_HOUR")
}

Statements = list[float]
_statements: contextvars.ContextVar[Statements | None] = contextvars.ContextVar("s", default=None)


# The server


class CountStatements:
    """Tells in a header how much of an answer was the database."""

    def __init__(self, app: FastAPI) -> None:
        self._app = app

    async def __call__(self, scope, receive, send) -> None:
        found: Statements = []
        _statements.set(found)

        async def with_header(message) -> None:
            if message["type"] == "http.response.start":
                value = json.dumps([len(found), sum(found), peak_megabytes()])
                message["headers"] = [*message["headers"], (b"x-measured", value.encode())]
            await send(message)

        await self._app(scope, receive, with_header if scope["type"] == "http" else send)


def server() -> CountStatements:
    from app.services.catalogue import get_catalogue
    from tests.approved import app, approved_catalogue

    app.dependency_overrides[get_catalogue] = approved_catalogue  # Test only, nobody approved it.
    _watch(get_engine())
    return CountStatements(app)


def _watch(engine: Engine) -> None:
    @event.listens_for(engine, "before_cursor_execute")
    def before(_, __, ___, ____, context, _____) -> None:
        context.started = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after(_, __, ___, ____, context, _____) -> None:
        if (found := _statements.get()) is not None:
            found.append(time.perf_counter() - context.started)


# The measurements


def percentile(values: list[float], share: float) -> float:
    """The smallest value that at least this share of all values does not exceed."""
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * share) - 1]


class Figures:
    def __init__(self) -> None:
        self.megabytes = 0.0

    def measure(self, name: str, repeat: int, ask: Callable[[], httpx.Response]) -> httpx.Response:
        times, statements, database = [], [], []
        solver: Counter[str] = Counter()
        for _ in range(repeat):
            started = time.perf_counter()
            answer = ask()
            times.append((time.perf_counter() - started) * 1000)
            assert answer.status_code < 300, f"{name}: {answer.status_code} {answer.text[:300]}"
            number, seconds, megabytes = json.loads(answer.headers["x-measured"])
            statements.append(number)
            database.append(seconds * 1000)
            self.megabytes = max(self.megabytes, megabytes)
            result = answer.json().get("result") if answer.content else None
            for _, report in result["solver_runs"] if result else ():
                solver[report["status"]] += 1
        found = ", ".join(f"{count} {status}" for status, count in solver.items()) or "-"
        print(
            f"| {name} | {median(times):.0f} | {percentile(times, 0.95):.0f} | {max(times):.0f} "
            f"| {median(statements):.0f} | {median(database):.0f} | {found} |",
            flush=True,
        )
        return answer


def heading(title: str, columns: str) -> None:
    print(f"\n### {title}\n\n| {columns} |\n|{'---|' * (columns.count('|') + 1)}", flush=True)


TIMES = "Request | Median ms | p95 ms | Slowest ms | Statements | Database ms | Solver"


def planning(client: httpx.Client, figures: Figures, repeat: int) -> None:
    heading("Planning", TIMES)
    figures.measure("list of demonstrations", repeat, lambda: client.get(f"{API}/scenarios"))
    figures.measure("real rules", repeat, lambda: client.get(f"{API}/rules?mode=verified"))
    for scenario in client.get(f"{API}/scenarios").json()["scenarios"]:
        case = client.get(f"{API}/scenarios/{scenario['id']}").json()["case"]
        body = {"case": case}
        figures.measure(
            f"plan: {scenario['id']}",
            repeat,
            lambda body=body: client.post(f"{API}/plan", json=body),
        )
    phone = {
        "mode": "verified",
        "held": ["AADHAAR_LINKED_MOBILE", "AADHAAR_NUMBER_KNOWN", "WORKING_MOBILE"],
        "facts": {"ENROLLED_FOR_AADHAAR": True, "AADHAAR_ADDRESS_GETS_POST": True},
        "goals": ["E_AADHAAR", "AADHAAR_CARD"],
    }
    immediate = {"case": phone}
    answer = figures.measure(
        "plan: real rules, immediate step",
        repeat,
        lambda: client.post(f"{API}/plan", json=immediate),
    )
    running = running_case(phone, answer.json())
    figures.measure(
        "plan: with an application in progress",
        repeat,
        lambda: client.post(f"{API}/plan", json={"case": running}),
    )
    flood = client.get(f"{API}/scenarios/flood").json()
    refusal = {"case": flood["case"], "event": first_refusal(client, flood["case"])}
    figures.measure(
        "replan: a refusal in the flood", repeat, lambda: client.post(f"{API}/replan", json=refusal)
    )


def steps(answer: dict) -> list[dict]:
    return answer["result"]["plan"]["steps"]


def running_case(case: dict, answer: dict) -> dict:
    slow = next(step for step in steps(answer) if step["finish_day"] > step["start_day"])
    since = (current_day() - timedelta(days=2)).isoformat()
    application = {"route": slow["route"], "started_on": since, "reported_on": since}
    return case | {"in_progress": [application]}


def first_refusal(client: httpx.Client, case: dict) -> dict:
    answer = client.post(f"{API}/plan", json={"case": case}).json()
    return {"type": "route_refused", "route": steps(answer)[1]["route"]}


def saved_cases(client: httpx.Client, figures: Figures, repeat: int) -> None:
    heading("Saved cases", TIMES)
    client.post(f"{API}/sessions/key", json={}).raise_for_status()
    flood = client.get(f"{API}/scenarios/flood").json()
    made: list[dict] = []

    def save() -> httpx.Response:
        answer = client.post(
            f"{API}/sessions",
            json={"case": flood["case"], "preferences": {}, "request_id": str(uuid4())},
        )
        made.append(answer.json())
        return answer

    figures.measure("save a case (with its plan)", min(repeat, 15), save)
    where = [f"{API}/sessions/{saved['id']}" for saved in made]
    figures.measure("list of saved cases", repeat, lambda: client.get(f"{API}/sessions"))
    figures.measure("open a saved case", repeat, lambda: client.get(where[0]))
    refusal = first_refusal(client, flood["case"])
    unused = iter(where)

    def record() -> httpx.Response:
        body = {"event": refusal, "based_on": 1, "request_id": str(uuid4())}
        return client.post(f"{next(unused)}/events", json=body)

    figures.measure("report a refusal and plan again", min(repeat, 15), record)
    wishes = ("cheapest", "fastest")
    for number in range(2, 22):  # A long history: twenty more plans.
        event = {"type": "preferences_changed", "preferences": {"objective": wishes[number % 2]}}
        body = {"event": event, "based_on": number, "request_id": str(uuid4())}
        client.post(f"{where[0]}/events", json=body).raise_for_status()
    history = figures.measure(
        "history of a long case", repeat, lambda: client.get(f"{where[0]}/history")
    ).json()
    print(f"\nThe long case has {len(history['entries'])} plans.")
    heading("Earlier plans", TIMES)
    figures.measure("one earlier plan", repeat, lambda: client.get(f"{where[0]}/plans/1"))
    figures.measure("delete a case", len(where), lambda: client.delete(where.pop()))


def crowd(figures: Figures, seconds: float) -> None:
    heading(
        "Many visitors at once",
        "Visitors | Plans a second | Median ms | p95 ms | Told to wait | Reading meanwhile, p95 ms",
    )
    with httpx.Client(timeout=60) as client:
        case = client.get(f"{API}/scenarios/flood").json()["case"]
    # Made beforehand, because opening one takes longer than planning.
    clients = [
        httpx.Client(timeout=60, headers={"X-Forwarded-For": f"10.0.0.{number}"})
        for number in range(33)
    ]
    for visitors in (1, 2, 4, 8, 16, 32):
        end = time.perf_counter() + seconds
        times: list[float] = []
        reads: list[float] = []
        refused = Counter()

        def visit(client: httpx.Client, end=end, times=times, refused=refused) -> None:
            while time.perf_counter() < end:
                started = time.perf_counter()
                answer = client.post(f"{API}/plan", json={"case": case})
                if answer.status_code == 200:
                    times.append((time.perf_counter() - started) * 1000)
                else:
                    assert answer.status_code == 503, answer.text
                    refused["busy"] += 1

        def read(client: httpx.Client, end=end, reads=reads) -> None:
            while time.perf_counter() < end:
                started = time.perf_counter()
                client.get(f"{API}/scenarios").raise_for_status()
                reads.append((time.perf_counter() - started) * 1000)
                time.sleep(0.05)

        with ThreadPoolExecutor(visitors + 1) as pool:
            work = [pool.submit(visit, client) for client in clients[:visitors]]
            for done in [*work, pool.submit(read, clients[-1])]:
                done.result()
        print(
            f"| {visitors} | {len(times) / seconds:.1f} | {median(times):.0f} "
            f"| {percentile(times, 0.95):.0f} | {refused['busy']} "
            f"| {percentile(reads, 0.95):.0f} |",
            flush=True,
        )
    for client in clients:
        client.close()
    with httpx.Client() as client:
        measured = client.get(f"{API}/scenarios").headers["x-measured"]
        figures.megabytes = max(figures.megabytes, json.loads(measured)[2])


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.application")
    parser.add_argument("--repeat", type=int, default=20)
    parser.add_argument("--seconds", type=float, default=6, help="for each number of visitors")
    arguments = parser.parse_args()
    with disposable_database() as url:
        address = url.render_as_string(hide_password=False)
        engine = build_engine(address, get_settings())
        migrate(engine, "head")
        engine.dispose()
        own = {"DATABASE_URL": address, "TRUSTED_PROXY_HOPS": "1", "CORS_ORIGINS": SITE}
        command = ["uvicorn", "--factory", "benchmarks.application:server", "--port", str(PORT)]
        process = subprocess.Popen(
            [sys.executable, "-m", *command, "--no-access-log", "--log-level", "warning"],
            env=os.environ | UNLIMITED | own,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_for_server()
            figures = Figures()
            with httpx.Client(timeout=60, headers={"Origin": SITE}) as client:
                planning(client, figures, arguments.repeat)
                saved_cases(client, figures, arguments.repeat)
            crowd(figures, arguments.seconds)
            print(f"\nMost memory of the server: {figures.megabytes:.0f} MB")
        finally:
            process.kill()
            process.wait()


def wait_for_server() -> None:
    for _ in range(300):
        try:
            if httpx.get(f"{API}/health").status_code == 200:
                return
        except httpx.TransportError:
            time.sleep(0.1)
    raise RuntimeError("The server did not start")


if __name__ == "__main__":
    main()
