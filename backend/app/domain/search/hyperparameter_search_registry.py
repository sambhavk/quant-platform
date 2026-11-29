"""HyperparameterSearchRegistry (S-24.19).

Keyed by `learner_key`, because D-14 makes the method a property of the family:
a family has exactly one method, the user never chooses one, and the service
never branches on which family it is holding. A key is only ever a dictionary
lookup, never a module path or an import, so an unknown key is an error rather
than an import failure (S-14).
"""

from __future__ import annotations

from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.exceptions.unknown_search_method_error import UnknownSearchMethodError


class HyperparameterSearchRegistry:
    def __init__(self) -> None:
        self._searches: dict[str, HyperparameterSearch] = {}

    def register(self, search: HyperparameterSearch) -> None:
        self._searches[search.learner_key] = search

    def get(self, learner_key: str) -> HyperparameterSearch:
        try:
            return self._searches[learner_key]
        except KeyError:
            raise UnknownSearchMethodError(details={"learner_key": learner_key}) from None

    def all(self) -> tuple[HyperparameterSearch, ...]:
        return tuple(self._searches.values())


HYPERPARAMETER_SEARCH_REGISTRY = HyperparameterSearchRegistry()
