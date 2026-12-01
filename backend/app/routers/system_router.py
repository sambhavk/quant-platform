"""The System screen's endpoints (S-15.4, S-25.2 G-6).

`ArtifactReconciliationChecker` and `RegistryConsistencyChecker` were services
with integration tests and no HTTP surface at all, so nothing a person could
open told them the artifact store and the database still agreed. These are
that surface.

Both checks report and never repair. The one deletion here is of an orphan
file - one the walk has just said no row references - and it is a separate,
explicit call for exactly that reason.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.constants.endpoints import (
    HTTP_STATUS_NO_CONTENT,
    SYSTEM_ARTIFACT_ORPHANS,
    SYSTEM_ARTIFACTS,
    SYSTEM_ARTIFACTS_CHECK,
    SYSTEM_BARS,
    SYSTEM_REGISTRY_CONSISTENCY,
)
from app.models.api.artifact_store_response import ArtifactStoreResponse
from app.models.api.bar_storage_response import BarStorageResponse
from app.models.api.orphan_deletion_request import OrphanDeletionRequest
from app.models.api.page import Page
from app.models.api.registry_consistency_response import RegistryConsistencyResponse
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
)
from app.routers.providers import (
    get_artifact_store_service,
    get_bar_storage_service,
    get_registry_consistency_checker,
)
from app.services.artifact_store_service import ArtifactStoreService
from app.services.bar_storage_service import BarStorageService
from app.services.registry_consistency_checker import RegistryConsistencyChecker

router = APIRouter(tags=["system"])

InjectedArtifacts = Annotated[ArtifactStoreService, Depends(get_artifact_store_service)]
InjectedConsistency = Annotated[
    RegistryConsistencyChecker, Depends(get_registry_consistency_checker)
]
InjectedBarStorage = Annotated[BarStorageService, Depends(get_bar_storage_service)]


@router.get(SYSTEM_ARTIFACTS, response_model=ArtifactStoreResponse)
def read_artifact_store(artifacts: InjectedArtifacts) -> ArtifactStoreResponse:
    """Every artifact with its state, and what the store is using. The walk is
    a filesystem crawl plus one digest per artifact, so it happens because the
    screen asked and never on the side of another read."""
    return artifacts.describe()


@router.post(SYSTEM_ARTIFACTS_CHECK, response_model=ArtifactStoreResponse)
def check_artifact_store(artifacts: InjectedArtifacts) -> ArtifactStoreResponse:
    """The same answer, re-walked. A POST because it is work the person asked
    for rather than a cached read, which is the difference the Storage tab's
    "Run check" button makes."""
    return artifacts.describe()


@router.delete(SYSTEM_ARTIFACT_ORPHANS, status_code=HTTP_STATUS_NO_CONTENT)
def delete_artifact_orphan(
    request: OrphanDeletionRequest, artifacts: InjectedArtifacts
) -> Response:
    """Refuses anything a trained model still references, including a
    superseded one: that artifact is what some run was measured on."""
    artifacts.delete_orphan(request.relative_path)
    return Response(status_code=HTTP_STATUS_NO_CONTENT)


@router.get(SYSTEM_REGISTRY_CONSISTENCY, response_model=RegistryConsistencyResponse)
def read_registry_consistency(consistency: InjectedConsistency) -> RegistryConsistencyResponse:
    """Reported rather than raised: a stored key that no registry resolves is
    something to see and decide about, not a reason to refuse the screen."""
    return RegistryConsistencyResponse.from_findings(consistency.find_unregistered_keys())


@router.get(SYSTEM_BARS, response_model=Page[BarStorageResponse])
def list_bar_storage(
    storage: InjectedBarStorage,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[BarStorageResponse]:
    """Largest first, because the list exists to answer what is taking the
    space. `estimated_bytes` is labelled an estimate because it counts stored
    row widths, not pages or indexes."""
    return paginate(list(storage.list_rows(limit, offset)), storage.count_rows(), limit, offset)
