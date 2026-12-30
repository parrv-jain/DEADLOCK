"""Does the public website work? python -m app.smoke_test https://your.address [--ca FILE]

Asks from outside, like a browser, with a fictional demonstration. It saves one case and deletes
it again, so nothing is left. Run it after every installation, update and rollback. `--ca` trusts
one more certificate authority, for a trial with a certificate of one's own.

It uses only what Python brings along, so it also runs where the backend is not installed.
"""

import argparse
import json
import ssl
import sys
from collections.abc import Callable
from http.client import HTTPConnection, HTTPException, HTTPMessage, HTTPSConnection
from http.cookies import SimpleCookie
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

SCENARIO = "flood"
REFUSAL = {"type": "route_refused", "route": "birth_record_express"}


class Failed(Exception):
    pass


def expect(condition: object, otherwise: str) -> None:
    if not condition:
        raise Failed(otherwise)


class Website:
    def __init__(self, address: str, ca: str | None) -> None:
        parts = urlsplit(address)
        if parts.scheme != "https" or not parts.hostname or parts.path not in ("", "/"):
            raise SystemExit("Give the address as https://name, without a path")
        self.host, self.port = parts.hostname, parts.port or 443
        self.origin = f"https://{parts.netloc}"
        self.tls = ssl.create_default_context()
        if ca:
            self.tls.load_verify_locations(ca)
        self.cookie = ""

    def ask(
        self, method: str, path: str, body: Any = None, **headers: str
    ) -> tuple[int, HTTPMessage, bytes]:
        """As this website's own page would. Give `origin` or `cookie` to be somebody else."""
        connection = HTTPSConnection(self.host, self.port, timeout=70, context=self.tls)
        sent = {"origin": self.origin, "cookie": self.cookie, "content-type": "application/json"}
        try:
            data = None if body is None else json.dumps(body)
            connection.request(method, path, data, sent | headers)
            answer = connection.getresponse()
            return answer.status, answer.headers, answer.read()
        finally:
            connection.close()

    def api(self, method: str, path: str, body: Any = None, status: int = 200) -> Any:
        got, _, content = self.ask(method, f"/api/v1/{path}", body)
        expect(got == status, f"{method} /api/v1/{path.split('/')[0]} answered {got}")
        return json.loads(content) if content else None


def pages(site: Website) -> None:
    for path in ("/", "/demo", "/start", "/rules", "/cases", "/plan"):
        status, headers, content = site.ask("GET", path)
        expect(status == 200 and b"DEADLOCK" in content, f"{path} answered {status}")
        policy = headers.get("content-security-policy", "")
        expect("'sha256-" in policy, f"{path}: its scripts are not pinned. Use `npm run build`")
        expect("unsafe" not in policy, f"{path}: the policy allows unsafe scripts")
        for name in ("strict-transport-security", "x-content-type-options", "x-frame-options"):
            expect(headers.get(name), f"{path} has no {name}")


def plain_http(site: Website) -> None:
    connection = HTTPConnection(site.host, 80, timeout=10)
    try:
        connection.request("GET", "/")
        answer = connection.getresponse()
    finally:
        connection.close()
    expect(answer.status in (301, 308), f"HTTP answered {answer.status}")
    expect(answer.headers.get("location", "").startswith("https://"), "It does not lead to HTTPS")


def private_addresses(site: Website) -> None:
    for path in ("/health", "/health/ready", "/docs", "/openapi.json", "/api/docs", "/.env"):
        status, _, _ = site.ask("GET", path)
        expect(status == 404, f"{path} answered {status}")


def planning(site: Website) -> None:
    expect(site.api("GET", "health")["status"] == "ok", "The API is not well")
    demo = site.api("GET", f"scenarios/{SCENARIO}")
    state = {"case": demo["case"], "preferences": demo["preferences"]}
    first = site.api("POST", "plan", state)["result"]
    expect(first["outcome"] == "complete", f"The plan is {first['outcome']}")
    again = site.api("POST", "replan", state | {"event": REFUSAL})["result"]
    days = [result["plan"]["totals"]["elapsed_days"] for result in (first, again)]
    expect(days == [32, 45], f"The plans take {days} days instead of [32, 45]")


def ai_limits(site: Website) -> None:
    expect(site.api("GET", "ai/status")["real_cases"] is False, "Real people can be described")


def saving(site: Website) -> None:
    demo = site.api("GET", f"scenarios/{SCENARIO}")
    status, headers, _ = site.ask("POST", "/api/v1/sessions/key")
    expect(status == 204, f"No key was given: {status}")
    set_cookie = headers.get("set-cookie", "")
    for part in ("__Host-deadlock_key=", "Secure", "HttpOnly", "SameSite=strict"):
        expect(part.lower() in set_cookie.lower(), f"The cookie lacks {part}")
    site.cookie = "; ".join(f"{k}={v.value}" for k, v in SimpleCookie(set_cookie).items())
    case = {"case": demo["case"], "preferences": demo["preferences"], "request_id": str(uuid4())}
    mine = f"sessions/{site.api('POST', 'sessions', case, 201)['id']}"
    try:
        event = {"event": REFUSAL, "based_on": 1, "request_id": str(uuid4())}
        site.api("POST", f"{mine}/events", event)
        expect(site.api("GET", mine)["plan"], "The saved case has no plan")
        expect(site.api("GET", f"{mine}/history"), "The saved case has no history")
        stranger, _, _ = site.ask("GET", f"/api/v1/{mine}", cookie="")
        expect(stranger in (401, 404), f"A stranger got {stranger}")
        foreign, _, _ = site.ask("DELETE", f"/api/v1/{mine}", origin="https://other.example")
        expect(foreign == 403, f"Another website got {foreign}")
    finally:
        site.api("DELETE", mine, status=204)
    status, _, _ = site.ask("GET", f"/api/v1/{mine}")
    expect(status in (401, 404), "The deleted case can still be opened")


CHECKS: dict[str, Callable[[Website], None]] = {
    "Pages arrive with their protections": pages,
    "HTTP leads to HTTPS": plain_http,
    "Health and developer pages are not public": private_addresses,
    "A fictional case is planned, refused and planned again": planning,
    "Real people cannot be described to the AI service": ai_limits,
    "A case is saved, opened only by its owner, and deleted": saving,
}


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a running website from outside.")
    parser.add_argument("address", help="for example https://your.address")
    parser.add_argument("--ca", help="certificate authority to trust in addition")
    chosen = parser.parse_args(arguments)
    site, failed = Website(chosen.address, chosen.ca), 0
    for name, check in CHECKS.items():
        try:
            check(site)
            print(f"ok      {name}")
        except (Failed, OSError, HTTPException, KeyError, TypeError, ValueError) as error:
            failed += 1
            print(f"FAILED  {name}: {error if isinstance(error, Failed) else repr(error)}")
    print(f"{len(CHECKS) - failed} of {len(CHECKS)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
