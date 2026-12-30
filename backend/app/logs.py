"""What this server writes down about its work, and what it must not.

One line per request: a random ID, the route as it is defined (never the address with its IDs),
the status and the time. No network address, no key, no part of a case and no error text that
could contain one.
"""

import logging
import sys
import time
from contextvars import ContextVar
from secrets import token_hex

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("deadlock.request")
QUIET = {"/health/live"}  # Asked every few seconds by the platform.
_request_id: ContextVar[str] = ContextVar("request_id", default="-")


class _RequestId(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id.get()
        return True


def configure_logging() -> None:
    """Uvicorn sets up only its own loggers. Called when the server starts, never by tests."""
    ours = logging.getLogger("deadlock")
    if ours.handlers:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(_RequestId())
    line = "%(asctime)s %(levelname)s %(name)s request=%(request_id)s %(message)s"
    handler.setFormatter(logging.Formatter(line))
    ours.addHandler(handler)
    ours.setLevel(logging.INFO)
    ours.propagate = False


class RequestLog:
    """Gives every request an ID, in the log and in `X-Request-ID`, so that a report of a problem
    can be matched with the log. An ID that a client sends is ignored."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = token_hex(8)
        token = _request_id.set(request_id)
        started = time.perf_counter()
        status = 0  # No answer was sent.

        async def watched_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, watched_send)
        finally:
            route = getattr(scope.get("route"), "path", "(no such address)")
            if route not in QUIET:
                milliseconds = round((time.perf_counter() - started) * 1000)
                level = logging.WARNING if status >= 500 or not status else logging.INFO
                logger.log(
                    level,
                    "method=%s route=%s status=%d ms=%d",
                    scope["method"] if scope["method"].isalpha() else "?",
                    route,
                    status,
                    milliseconds,
                )
            _request_id.reset(token)
