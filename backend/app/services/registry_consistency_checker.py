"""The registry-consistency guard check of S-15.4.

Every plugin key in the schema is validated by its registry in the service
layer rather than by a database `CHECK`, because a `CHECK` there would make
"add an implementation" require a migration (S-24.0). The price of that choice
is that a key can outlive the member that wrote it - a row fitted by a learner
that has since been removed from `register_builtin_learners`, for instance.
This check is what pays it: it reads every distinct stored key and reports the
ones no registry can resolve, so the gap surfaces on `make check` or at
startup instead of as a failed job much later.

Reading the columns is the repository's job; this decides only which registry
owns which location, and a location with no entry raises rather than passing
unchecked.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Final

from app.exceptions.registry_inconsistent_error import RegistryInconsistentError
from app.models.api.plugin_key_location import PluginKeyLocation
from app.models.api.stored_plugin_key import StoredPluginKey
from app.repositories.plugin_key_repository import PluginKeyRepository
from app.services.plugin_registries import PluginRegistries

UNREGISTERED_KEYS_DETAIL: Final = "unregistered_keys"


class RegistryConsistencyChecker:
    def __init__(
        self, plugin_key_repository: PluginKeyRepository, registries: PluginRegistries
    ) -> None:
        self._plugin_key_repository = plugin_key_repository
        self._registries = registries

    def find_unregistered_keys(self) -> tuple[StoredPluginKey, ...]:
        """The stored keys no registry resolves, in location and key order."""
        registered = self._registered_keys_by_location()
        return tuple(
            stored
            for stored in self._plugin_key_repository.distinct_keys()
            if stored.key not in registered[stored.location]
        )

    def assert_consistent(self) -> None:
        """Raises carrying every offending (location, key), so one run of the
        check reports the whole gap rather than its first row."""
        findings = self.find_unregistered_keys()
        if findings:
            raise RegistryInconsistentError(
                details={UNREGISTERED_KEYS_DETAIL: [asdict(finding) for finding in findings]}
            )

    def _registered_keys_by_location(self) -> dict[PluginKeyLocation, frozenset[str]]:
        registries = self._registries
        vendor_keys = frozenset(source.vendor_key for source in registries.price_sources.all())
        learner_keys = frozenset(learner.key for learner in registries.learners.all())
        return {
            PluginKeyLocation.SYMBOL_VENDOR_KEY: vendor_keys,
            PluginKeyLocation.DAILY_BAR_VENDOR_KEY: vendor_keys,
            PluginKeyLocation.BACKTEST_RUN_COST_MODEL_KEY: frozenset(
                definition.key for definition in registries.cost_models.all()
            ),
            PluginKeyLocation.BACKTEST_RUN_IMPACT_MODEL_KEY: frozenset(
                definition.key for definition in registries.impact_models.all()
            ),
            PluginKeyLocation.BACKTEST_RUN_POSITION_SIZER_KEY: frozenset(
                definition.key for definition in registries.position_sizers.all()
            ),
            PluginKeyLocation.BACKTEST_RUN_BENCHMARK_POLICY_KEY: frozenset(
                definition.key for definition in registries.benchmark_policies.all()
            ),
            PluginKeyLocation.BACKTEST_RUN_TIMEFRAME: frozenset(
                str(repository.timeframe) for repository in registries.bar_repositories.all()
            ),
            PluginKeyLocation.TRAINED_MODEL_LEARNER_KEY: learner_keys,
            PluginKeyLocation.SEARCH_RUN_LEARNER_KEY: learner_keys,
            PluginKeyLocation.SEARCH_RUN_SEARCH_KEY: frozenset(
                search.search_key for search in registries.searches.all_methods()
            ),
            PluginKeyLocation.SEARCH_RUN_OBJECTIVE_KEY: frozenset(
                calculator.key for calculator in registries.metrics.all()
            ),
            PluginKeyLocation.JOB_TYPE: frozenset(
                handler.job_type for handler in registries.job_handlers.all()
            ),
        }
