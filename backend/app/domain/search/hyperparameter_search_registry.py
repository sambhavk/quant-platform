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
        self._alternatives: dict[tuple[str, str], HyperparameterSearch] = {}

    def register(self, search: HyperparameterSearch) -> None:
        """The family's own method, and the one a search runs with when the
        caller names none."""
        self._searches[search.learner_key] = search

    def register_alternative(self, search: HyperparameterSearch) -> None:
        """A second method the same family offers, which only a caller naming
        its `search_key` gets. Separate from `register` so the default never
        depends on the order the call site registers in (S-25.2 G-5)."""
        self._alternatives[(search.learner_key, search.search_key)] = search

    def get(self, learner_key: str) -> HyperparameterSearch:
        try:
            return self._searches[learner_key]
        except KeyError:
            raise UnknownSearchMethodError(details={"learner_key": learner_key}) from None

    def get_by_search_key(self, learner_key: str, search_key: str) -> HyperparameterSearch:
        """The family's method of that name. The default counts as one of its
        own names, so a caller may name what it would have got anyway."""
        default = self.get(learner_key)
        if default.search_key == search_key:
            return default
        alternative = self._alternatives.get((learner_key, search_key))
        if alternative is None:
            raise UnknownSearchMethodError(
                details={"learner_key": learner_key, "search_key": search_key}
            )
        return alternative

    def methods_for(self, learner_key: str) -> tuple[HyperparameterSearch, ...]:
        """Every method this family offers, its own first.

        What the Search tab's Method list is: a family's default plus the
        alternatives registered for it, which is the one place that knows both
        halves. Without it a screen would have to name the opt-out itself, and
        a family that registered a second real method would never be offered
        it (S-25.2 G-5, R-18).
        """
        alternatives = tuple(
            search for (family, _), search in self._alternatives.items() if family == learner_key
        )
        return (self.get(learner_key), *alternatives)

    def all_methods(self) -> tuple[HyperparameterSearch, ...]:
        """Every registered method, defaults and alternatives alike.

        The key space a stored `search_key` is checked against: a search run
        that opted out holds `none`, which is an alternative and therefore
        absent from `all()`. Reading `all()` there would report every opted-out
        run as an unknown key (S-25.2 G-6).
        """
        return (*self._searches.values(), *self._alternatives.values())

    def all(self) -> tuple[HyperparameterSearch, ...]:
        """One member per family: the registry's key space is `learner_key`,
        which is what the catalog lists and what the consistency checker
        validates stored rows against. An alternative is reachable only by
        naming its `search_key`, and never collides with a family's default
        (S-24.19, S-25.2 G-5)."""
        return tuple(self._searches.values())


HYPERPARAMETER_SEARCH_REGISTRY = HyperparameterSearchRegistry()
