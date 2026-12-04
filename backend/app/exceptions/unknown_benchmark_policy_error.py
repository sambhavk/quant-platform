"""No benchmark policy is registered under the requested key."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_BENCHMARK_POLICY
from app.exceptions.domain_error import DomainError


class UnknownBenchmarkPolicyError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_BENCHMARK_POLICY
