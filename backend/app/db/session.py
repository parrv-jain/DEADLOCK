from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings


class DatabaseNotConfigured(SQLAlchemyError):
    pass


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if url is None:
        raise DatabaseNotConfigured("DATABASE_URL is not set")
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})


def get_session() -> Iterator[Session]:
    """Without DATABASE_URL the session has no connection, and any query raises SQLAlchemyError."""
    try:
        engine = get_engine()
    except DatabaseNotConfigured:
        engine = None
    with Session(engine) as session:
        yield session
