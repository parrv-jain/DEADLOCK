"""Whether this server works. The answers name states, never versions, addresses or errors."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.api.traffic import Use, limited
from app.db.session import Database, DatabaseStatus, get_database
from app.engine.case import Mode
from app.services.catalogue import RuleCatalogue, get_catalogue
from app.services.extraction import AiState, Assistant, get_assistant

router = APIRouter(prefix="/health")
Stored = Annotated[Database, Depends(get_database)]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: DatabaseStatus


class Running(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    """`planning` is what this server is for. The other two may be missing without stopping it."""

    planning: Literal["ok"]
    database: DatabaseStatus
    ai: AiState


@router.get("", dependencies=[limited(Use.OPEN)])
def health(response: Response, database: Stored) -> Health:
    """Whether the database can be used. Planning works without it."""
    state = database.status()
    if state is DatabaseStatus.OK:
        return Health(status="ok", database=state)
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="degraded", database=state)


@router.get("/live")
async def live() -> Running:
    """Whether the process runs. If this gets no answer, restart it. Asks nothing else."""
    return Running()


@router.get("/ready", dependencies=[limited(Use.OPEN)])
def ready(
    database: Stored,
    catalogue: Annotated[RuleCatalogue, Depends(get_catalogue)],
    assistant: Annotated[Assistant, Depends(get_assistant)],
) -> Readiness:
    """200 as soon as plans can be made, also while the database or the AI service is down."""
    catalogue.load(Mode.VERIFIED, None)  # Fails if the rule files are missing or invalid.
    return Readiness(planning="ok", database=database.status(), ai=assistant.state())
