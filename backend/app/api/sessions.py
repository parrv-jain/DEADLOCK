"""Saved cases of the browser that asks. Unlike the rest of the API, these need the database.

The website must reach these addresses under its own origin, because the access key travels only in
a cookie that belongs to the website. See app/db/README.md.
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Path, Request, Response, status
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import error_response
from app.api.traffic import Use, limited
from app.config import Settings, get_settings
from app.db.repository import UnreadableRecord
from app.db.session import Database, DatabaseError, DatabaseUnavailable, get_database
from app.schemas.responses import ErrorCode, ErrorResponse
from app.schemas.sessions import (
    HistoricalPlan,
    RecordedEvent,
    RecordEventRequest,
    SaveCaseRequest,
    SavedCase,
    SavedCaseList,
    SavedHistory,
    UpdateCaseRequest,
)
from app.services.catalogue import RuleCatalogue, get_catalogue
from app.services.recovery_sessions import (
    OwnerNotFound,
    PlanNotFound,
    PlanOutdated,
    RecoverySessions,
    RequestReused,
    SessionChanged,
    SessionNotFound,
    TooManySessions,
)
from app.services.saved_cases import (
    describe_case,
    describe_event,
    describe_history,
    describe_list,
    describe_old_plan,
)

logger = logging.getLogger("deadlock.saved")
PREFIX = "/api/v1/sessions"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
LONGEST_KEY = 100
SECONDS_TO_WAIT_FOR_THE_DATABASE = 5


class ForeignOrigin(Exception):
    """The request does not come from our own website."""


ERRORS: dict[type[Exception], tuple[int, ErrorCode, str]] = {
    ForeignOrigin: (
        403,
        "origin_not_allowed",
        "Saved cases can only be used from the DEADLOCK website.",
    ),
    OwnerNotFound: (
        401,
        "no_saved_cases",
        "This browser has no access to saved cases. They may have expired, or its cookies were "
        "deleted.",
    ),
    SessionNotFound: (
        404,
        "saved_case_not_found",
        "This browser has no such saved case. It may have been deleted or have expired.",
    ),
    PlanNotFound: (404, "saved_plan_not_found", "This case has no such plan."),
    SessionChanged: (
        409,
        "saved_case_changed",
        "This case was changed somewhere else, for example in another tab. Nothing was "
        "overwritten.",
    ),
    PlanOutdated: (
        409,
        "saved_plan_outdated",
        "The plan does not fit the current answers or rules any more. Make a new plan first.",
    ),
    TooManySessions: (
        409,
        "too_many_saved_cases",
        "This browser has saved the most cases it can. Delete one that you do not need.",
    ),
    RequestReused: (409, "request_reused", "This request ID was already used for something else."),
    DatabaseUnavailable: (
        503,
        "storage_unavailable",
        "Saved cases cannot be reached right now. They are not lost. Try again in a moment.",
    ),
    DatabaseError: (500, "storage_failed", "The change could not be saved."),
    UnreadableRecord: (
        500,
        "saved_case_unreadable",
        "This case was saved by another version of the app and cannot be opened.",
    ),
}


def install_session_errors(app: FastAPI) -> None:
    def answer(request: Request, error: Exception) -> JSONResponse:
        kind = next(kind for kind in type(error).__mro__ if kind in ERRORS)
        response = error_response(*ERRORS[kind])
        if isinstance(error, DatabaseError | UnreadableRecord):
            # Its text names only the kind of error. See app/db/session.py.
            logger.error("%s: %s", type(error).__name__, error)
        if isinstance(error, DatabaseUnavailable):
            response.headers["Retry-After"] = str(SECONDS_TO_WAIT_FOR_THE_DATABASE)
        return response

    for kind in ERRORS:
        app.add_exception_handler(kind, answer)


class CloseConnections:
    """Ends the connection after every answer about saved cases.

    The website passes these requests on and keeps the connection for the next one. The server
    closes it after some idle seconds, and a request sent at that moment would be lost.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def closing_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Connection"] = "close"
            await send(message)

        concerned = scope["type"] == "http" and scope["path"].startswith(PREFIX)
        await self.app(scope, receive, closing_send if concerned else send)


# The cookie


def cookie_name(settings: Settings) -> str:
    """Browsers accept a `__Host-` cookie only over HTTPS and only from exactly this host, so no
    neighbouring site can plant a key of its own."""
    return "deadlock_key" if settings.uses_local_site else "__Host-deadlock_key"


def _set_key(response: Response, access_key: str, settings: Settings) -> None:
    response.set_cookie(
        cookie_name(settings),
        access_key,
        max_age=settings.session_retention_days * 24 * 60 * 60,
        path="/",
        secure=not settings.uses_local_site,
        httponly=True,
        samesite="strict",
    )


def _forget_key(response: Response, settings: Settings) -> None:
    """Only after deleting the last case. An invalid key opens nothing, and removing it because of
    a late request could remove a new key that another tab has just received."""
    response.delete_cookie(
        cookie_name(settings),
        path="/",
        secure=not settings.uses_local_site,
        httponly=True,
        samesite="strict",
    )


# Dependencies


def _own_website_only(request: Request) -> None:
    """Against cross-site requests, in addition to SameSite=Strict and the CORS rules.

    Browsers set both headers themselves and always send an Origin with a request that changes
    something. A page cannot fake either.
    """
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        raise ForeignOrigin
    if request.method not in SAFE_METHODS:
        if request.headers.get("origin") not in get_settings().cors_origins:
            raise ForeignOrigin


def _key_if_any(request: Request) -> str | None:
    key = request.cookies.get(cookie_name(get_settings()))
    return key if key and len(key) <= LONGEST_KEY else None


def _key(key: Annotated[str | None, Depends(_key_if_any)]) -> str:
    if key is None:
        raise OwnerNotFound
    return key


def _sessions(
    database: Annotated[Database, Depends(get_database)],
    catalogue: Annotated[RuleCatalogue, Depends(get_catalogue)],
) -> RecoverySessions:
    return RecoverySessions(database, catalogue)


Key = Annotated[str, Depends(_key)]
KeyIfAny = Annotated[str | None, Depends(_key_if_any)]
Sessions = Annotated[RecoverySessions, Depends(_sessions)]
Rules = Annotated[RuleCatalogue, Depends(get_catalogue)]
CaseId = Annotated[UUID, Path(description="Not a secret, and no proof of ownership.")]


def _errors(**codes: str) -> dict[int | str, dict]:
    return {
        int(code.removeprefix("e")): {"model": ErrorResponse, "description": text}
        for code, text in codes.items()
    }


INVALID = _errors(e422="Invalid request or case")
NOT_YOURS = INVALID | _errors(
    e401="No valid access key", e404="Not a saved case of this browser, or no such plan"
)
CONFLICT = _errors(e409="Changed elsewhere, or the plan is out of date. Nothing was saved")

OPENS, CHANGES = [limited(Use.OPEN)], [limited(Use.CHANGE)]
CHANGES_AND_PLANS = [limited(Use.CHANGE_AND_PLAN)]

router = APIRouter(
    prefix=PREFIX,
    tags=["Saved cases"],
    dependencies=[Depends(_own_website_only)],
    responses=_errors(
        e403="Not from the website",
        e429="Too many requests from one address. Nothing was saved",
        e500="Unexpected error. Nothing was saved",
        e503="The database cannot be reached, or too many plans are being made",
    ),
)


@router.get("", operation_id="listSavedCases", dependencies=OPENS)
def list_cases(
    key: KeyIfAny, sessions: Sessions, rules: Rules, response: Response
) -> SavedCaseList:
    """The saved cases of this browser. A browser without a valid key has none."""
    try:
        entries = sessions.overview(key)
    except OwnerNotFound:
        return describe_list((), rules)
    assert key is not None
    _set_key(response, key, get_settings())
    return describe_list(entries, rules)


@router.post(
    "",
    operation_id="saveCase",
    dependencies=CHANGES_AND_PLANS,
    status_code=status.HTTP_201_CREATED,
    responses=INVALID | _errors(e409="Too many saved cases, or a reused request ID"),
)
def save_case(
    request: SaveCaseRequest, key: KeyIfAny, sessions: Sessions, rules: Rules, response: Response
) -> SavedCase:
    """Plans a confirmed case, saves both, and gives this browser the only access.

    **Ask the user first.** The access key is set as an HttpOnly cookie. If it is lost, nobody can
    open the case again. Sending the same `request_id` again saves nothing twice.
    """
    saved = sessions.save(
        request.case,
        request.preferences,
        access_key=key,
        request_id=request.request_id,
        incident=request.incident,
    )
    _set_key(response, saved.access_key, get_settings())
    return describe_case(sessions.load(saved.session.id, saved.access_key), rules)


@router.post(
    "/key",
    operation_id="prepareSaving",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=CHANGES,
)
def prepare_saving(key: KeyIfAny, sessions: Sessions, response: Response) -> None:
    """Gives this browser its key, if it has none. Call it when the user has decided to save.

    Then a save whose answer was lost can be repeated safely. Stores nothing about a case.
    """
    new_key = sessions.prepare(key)
    if new_key is not None:
        _set_key(response, new_key, get_settings())


@router.get("/{case_id}", operation_id="getSavedCase", dependencies=OPENS, responses=NOT_YOURS)
def get_case(
    case_id: CaseId, key: Key, sessions: Sessions, rules: Rules, response: Response
) -> SavedCase:
    """The current case with its newest plan. Read `plan.check` before following the plan."""
    current = sessions.load(case_id, key)
    _set_key(response, key, get_settings())
    return describe_case(current, rules)


@router.put(
    "/{case_id}",
    operation_id="updateSavedCase",
    dependencies=CHANGES,
    responses=NOT_YOURS | CONFLICT,
)
def update_case(
    case_id: CaseId,
    request: UpdateCaseRequest,
    key: Key,
    sessions: Sessions,
    rules: Rules,
    response: Response,
) -> SavedCase:
    """Replaces the answers. The newest plan is then out of date: make a new one next."""
    sessions.update_case(
        case_id,
        key,
        request.case,
        request.preferences,
        based_on=request.based_on,
        incident=request.incident,
    )
    _set_key(response, key, get_settings())
    return describe_case(sessions.load(case_id, key), rules)


@router.delete(
    "/{case_id}",
    operation_id="deleteSavedCase",
    dependencies=CHANGES,
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_YOURS,
)
def delete_case(case_id: CaseId, key: Key, sessions: Sessions, response: Response) -> None:
    """Deletes the case with all its plans and events, for good."""
    if sessions.delete(case_id, key):
        _forget_key(response, get_settings())


@router.post(
    "/{case_id}/plans",
    operation_id="planSavedCase",
    dependencies=CHANGES_AND_PLANS,
    responses=NOT_YOURS | CONFLICT,
)
def plan_case(
    case_id: CaseId, key: Key, sessions: Sessions, rules: Rules, response: Response
) -> SavedCase:
    """Plans the current answers with the current rules. The earlier plan stays in the history.

    Changes nothing if the newest plan is still current.
    """
    sessions.make_plan(case_id, key)
    _set_key(response, key, get_settings())
    return describe_case(sessions.load(case_id, key), rules)


@router.get(
    "/{case_id}/plans/{version}",
    operation_id="getSavedPlan",
    dependencies=OPENS,
    responses=NOT_YOURS,
)
def get_plan(
    case_id: CaseId, version: Annotated[int, Path(ge=1, le=1_000_000)], key: Key, sessions: Sessions
) -> HistoricalPlan:
    """One version as it was, and how the newest plan differs from it."""
    return describe_old_plan(sessions, case_id, key, version)


@router.post(
    "/{case_id}/events",
    operation_id="recordEvent",
    dependencies=CHANGES_AND_PLANS,
    responses=NOT_YOURS | CONFLICT,
)
def record_event(
    case_id: CaseId,
    request: RecordEventRequest,
    key: Key,
    sessions: Sessions,
    rules: Rules,
    response: Response,
) -> RecordedEvent:
    """Applies one event, plans again, and saves both together.

    The events are those of `/replan`. Sending the same `request_id` again records nothing twice.
    """
    event, _ = sessions.record_event(
        case_id, key, request.event, based_on=request.based_on, request_id=request.request_id
    )
    before = sessions.plan(case_id, key, event.previous_version)
    _set_key(response, key, get_settings())
    return describe_event(event, before, sessions.load(case_id, key), rules)


@router.get(
    "/{case_id}/history",
    operation_id="getSavedHistory",
    dependencies=OPENS,
    responses=NOT_YOURS,
)
def get_history(case_id: CaseId, key: Key, sessions: Sessions, rules: Rules) -> SavedHistory:
    """Every plan that was made, what led to it, and what changed. The newest first."""
    return describe_history(sessions, case_id, key, rules)
