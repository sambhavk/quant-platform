"""The validated `fitted_on` field, shared by the two requests that carry it
(S-6.24, S-25.2 G-5).

An annotated type rather than a validator copied into both models: the span is
recorded on the artifact and printed on every run made from it, so the one
rule that decides which spans exist has to live in one place.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator

from app.constants.search import FITTED_ON_VALUES, UNKNOWN_FITTED_ON_MESSAGE


def _reject_unknown_span(fitted_on: str) -> str:
    if fitted_on not in FITTED_ON_VALUES:
        raise ValueError(UNKNOWN_FITTED_ON_MESSAGE)
    return fitted_on


FittedOnValue = Annotated[str, AfterValidator(_reject_unknown_span)]
