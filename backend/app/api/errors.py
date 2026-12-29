"""One error format for every failure. Clients never see stack traces, paths or their own input."""

import asyncio
import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.schemas.responses import ErrorBody, ErrorDetail, ErrorResponse
from app.services.errors import ServiceError

logger = logging.getLogger("deadlock.api")
HTTP_ERRORS = {
    404: ("not_found", "There is nothing at this address."),
    405: ("method_not_allowed", "This address does not support that method."),
    408: ("request_too_slow", "The request did not arrive in time."),
    413: ("request_too_large", "The request is too large."),
}
SECONDS_TO_ARRIVE = 15
# Parts of an error location that say where the value was, not which field it was.
LOCATIONS = {"body", "query", "path"}


def error_response(
    status: int, code: str, message: str, details: list[ErrorDetail] | None = None
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details or []))
    return JSONResponse(body.model_dump(), status_code=status)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    def service_error(_: Request, error: ServiceError) -> JSONResponse:
        details = [ErrorDetail(field=d.field, message=d.message) for d in error.details]
        response = error_response(error.status, error.code, error.message, details)
        if error.retry_after is not None:
            response.headers["Retry-After"] = str(error.retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            ErrorDetail(
                field=_field(problem["loc"]),
                message=problem["msg"].removeprefix("Value error, "),
            )
            for problem in error.errors()[:20]
        ]
        return error_response(422, "invalid_request", "The request is not valid.", details)

    @app.exception_handler(HTTPException)
    def http_error(_: Request, error: HTTPException) -> JSONResponse:
        default = ("bad_request", "The request could not be read.")
        response = error_response(error.status_code, *HTTP_ERRORS.get(error.status_code, default))
        response.headers.update(error.headers or {})
        return response


def _field(location: tuple[int | str, ...]) -> str | None:
    if len(location) > 1 and location[0] in LOCATIONS:
        location = location[1:]
    if location and isinstance(location[0], int):  # Position of a JSON syntax error.
        return None
    text = "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in location)
    return text.removeprefix(".") or None


class RequestGuard:
    """Limits the size of a request and how slowly it may arrive, and turns any unexpected error
    into a plain 500."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if length.isdigit() and int(length) > self.max_bytes:
            await error_response(413, *HTTP_ERRORS[413])(scope, receive, send)
            return

        received = 0
        arrived = False
        started = False
        latest = asyncio.get_running_loop().time() + SECONDS_TO_ARRIVE

        async def limited_receive() -> Message:
            """Also covers requests that do not announce their size."""
            nonlocal received, arrived
            if arrived:  # Now it waits for the end of the connection, however long that takes.
                return await receive()
            try:
                async with asyncio.timeout_at(latest):
                    message = await receive()
            except TimeoutError:
                raise HTTPException(408, headers={"Connection": "close"}) from None
            arrived = not message.get("more_body", False)
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                raise HTTPException(413)
            return message

        async def watched_send(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, watched_send)
        except Exception as error:
            # The message of an error can contain user input, so only its type and place are logged.
            place = "".join(traceback.format_tb(error.__traceback__))
            logger.error("Unexpected %s\n%s", type(error).__name__, place)
            if started:
                raise
            message = "Something went wrong on our side."
            await error_response(500, "internal_error", message)(scope, receive, send)
