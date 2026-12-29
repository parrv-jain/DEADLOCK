import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import RequestGuard, install_error_handlers
from app.api.health import router as health_router
from app.api.sessions import CloseConnections, install_session_errors
from app.api.sessions import router as sessions_router
from app.api.v1 import router as v1_router
from app.config import get_settings
from app.db.session import get_database
from app.services.extraction import get_assistant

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
    assistant = get_assistant()
    preparing = None
    if assistant.status().available:
        preparing = asyncio.create_task(assistant.provider.prepare())
    yield
    if preparing is not None:
        await asyncio.gather(preparing, return_exceptions=True)
    await assistant.close()
    get_database().close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DEADLOCK API",
        version=__version__,
        description=DESCRIPTION,
        lifespan=lifespan,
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
    )
    app.add_middleware(CloseConnections)
    app.include_router(health_router, tags=["Setup"])
    app.include_router(v1_router)
    app.include_router(sessions_router)
    return app


app = create_app()
