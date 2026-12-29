from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.db.session import Database, DatabaseStatus, get_database

router = APIRouter()


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: DatabaseStatus


@router.get("/health")
def health(response: Response, database: Annotated[Database, Depends(get_database)]) -> Health:
    """Whether the database can be used. Planning works without it."""
    state = database.status()
    if state is DatabaseStatus.OK:
        return Health(status="ok", database=state)
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="degraded", database=state)
