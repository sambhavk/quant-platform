"""What POST /api/strategies/{id}/versions/{version_id}/search accepts
(S-8.5). The objective defaults to the platform's, so the body may be empty.

`search_key` names which of the family's methods to run - the Search tab
offers the family's own grid and "None - use the learner values". Omitted, the
family's own method runs, which is what every caller before S-25.2 G-5 got.

`candidate_grid` names the values the method should vary over, one list per
hyperparameter it searches. Omitted, or naming only some of them, the method's
own candidate lists stand for the rest: the request says what to change, not
what the whole grid is.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective_key: str | None = Field(default=None, min_length=1)
    search_key: str | None = Field(default=None, min_length=1)
    # `int | float` rather than `float`: a leaf size of 10 must stay the
    # integer 10 all the way to the learner, and a plain `float` annotation
    # would make it 10.0 again after the spec had coerced it.
    candidate_grid: dict[str, list[int | float]] | None = Field(default=None)
    idempotency_key: str | None = Field(default=None, min_length=1)
