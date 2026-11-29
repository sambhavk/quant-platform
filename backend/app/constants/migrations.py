"""The migration head this build expects (S-8.7, AC-boot-1).

`GET /health` compares the database's `alembic_version` row against this, so a
process started against an un-migrated database reports
ERR_MIGRATION_PENDING rather than failing later inside a query. The value is
asserted against the real migration scripts by the API suite, so it cannot
drift from `migrations/versions/` unnoticed.
"""

from __future__ import annotations

from typing import Final

ALEMBIC_HEAD_REVISION: Final = "0005_validation_period_and_search"

HEALTH_STATUS_OK: Final = "ok"
