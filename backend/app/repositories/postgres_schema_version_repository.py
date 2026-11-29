"""SchemaVersionRepository over Postgres (S-8.7).

A connection failure is translated here into the domain error of S-10.2,
because the health endpoint must report it as a 503 and no router converts an
exception into a response (S-10.1).
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.exceptions.database_unavailable_error import DatabaseUnavailableError
from app.repositories.schema_version_repository import SchemaVersionRepository

CURRENT_REVISION_STATEMENT = text("SELECT version_num FROM alembic_version")


class PostgresSchemaVersionRepository(SchemaVersionRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def current_revision(self) -> str | None:
        try:
            with self._session_factory() as session:
                row = session.execute(CURRENT_REVISION_STATEMENT).first()
        except SQLAlchemyError as error:
            raise DatabaseUnavailableError(details={"reason": type(error).__name__}) from None
        if row is None:
            return None
        return str(row[0])
