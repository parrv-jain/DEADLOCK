import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import RequestGuard, install_error_handlers
from app.api.headers import SecurityHeaders
from app.api.health import router as health_router
from app.api.sessions import CloseConnections, install_session_errors
from app.api.sessions import router as sessions_router
from app.api.v1 import router as v1_router
from app.api.website import OnlyThroughWebsite
from app.cleanup_sessions import clean_regularly
from app.config import get_settings
from app.db.session import get_database
from app.logs import RequestLog, configure_logging
from app.services.extraction import get_assistant

logger = logging.getLogger("deadlock")
DESCRIPTION = """
Plans the recovery of lost documents. A deterministic graph and solver decide every plan.

Planning is stateless: each request carries the whole case, and nothing is stored. Only
`/sessions` stores a case, when the user asks for it, and only that browser can open it again.
**Never send ID numbers, biometrics or document scans.** Record only that a number is known.

Demo mode uses synthetic data, which describes no real procedure.

`/extract` sends a description to an external AI service and returns suggestions to confirm. AI
never plans, and everything else works without it.
"""


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Prepares AI help in the background. If that fails, the first request reports it.

    The database is not contacted: planning must start without one, and `/health` reports it.
    """
    configure_logging()
    settings, assistant = get_settings(), get_assistant()
    logger.info(
        "started version=%s https=%s ai=%s cleanup_every_hours=%d",
        __version__, not settings.uses_local_site, assistant.state(), settings.cleanup_every_hours,
    )  # fmt: skip
    preparing = cleaning = None
    if assistant.status().available:
        preparing = asyncio.create_task(assistant.provider.prepare())
    if settings.cleanup_every_hours:
        cleaning = asyncio.create_task(
            clean_regularly(get_database(), settings.cleanup_every_hours)
        )
    yield
    if cleaning is not None:
        cleaning.cancel()
    for task in (preparing, cleaning):
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)
    await assistant.close()
    get_database().close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DEADLOCK API",
        version=__version__,
        description=DESCRIPTION,
        lifespan=lifespan,
        # Interactive pages are for developers. They load scripts from another website.
        docs_url="/docs" if settings.uses_local_site else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.uses_local_site else None,
        # The redirect would lead to whatever host the request names.
        redirect_slashes=False,
        # One schema per model, so a returned `case` has the same type as the one to send.
        separate_input_output_schemas=False,
    )
    install_error_handlers(app)
    install_session_errors(app)
    # The last one added runs first, so CORS headers are also on errors from the guard.
    app.add_middleware(RequestGuard, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After", "X-Request-ID"],
    )
    app.add_middleware(CloseConnections)
    if settings.api_proxy_secret is not None:
        app.add_middleware(OnlyThroughWebsite, secret=settings.api_proxy_secret.get_secret_value())
    app.add_middleware(SecurityHeaders, https=not settings.uses_local_site)
    app.add_middleware(RequestLog)
    app.include_router(health_router, tags=["Setup"])
    app.include_router(v1_router)
    app.include_router(sessions_router)
    return app


app = create_app()
