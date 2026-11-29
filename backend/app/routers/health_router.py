"""GET /health (S-8.7, AC-boot-1, AC-boot-2).

Outside /api, because a readiness probe is not part of the API surface. The
database's own Alembic revision is compared with the one this build expects:
behind it, the service is not ready and says which revision it wanted.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.constants.endpoints import HEALTH
from app.constants.migrations import ALEMBIC_HEAD_REVISION, HEALTH_STATUS_OK
from app.exceptions.migration_pending_error import MigrationPendingError
from app.models.api.health_response import HealthResponse
from app.repositories.schema_version_repository import SchemaVersionRepository
from app.routers.providers import get_schema_version_repository

router = APIRouter(tags=["health"])

InjectedSchemaVersions = Annotated[SchemaVersionRepository, Depends(get_schema_version_repository)]


@router.get(HEALTH, response_model=HealthResponse)
def read_health(schema_versions: InjectedSchemaVersions) -> HealthResponse:
    revision = schema_versions.current_revision()
    if revision != ALEMBIC_HEAD_REVISION:
        raise MigrationPendingError(
            details={"expected_revision": ALEMBIC_HEAD_REVISION, "actual_revision": revision}
        )
    return HealthResponse(status=HEALTH_STATUS_OK, database=HEALTH_STATUS_OK, alembic_head=revision)
