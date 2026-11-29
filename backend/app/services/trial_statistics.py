"""The mean and standard error over one candidate's repeats (S-6.22.4).

The standard error is the sample standard deviation over the square root of
the count, which is what the band in S-6.22.7 is measured in. A single repeat
has a standard error of zero by definition, not an undefined one: a
deterministic family asks for one fit and its band is then the point itself.
"""

from __future__ import annotations

import math

SINGLE_REPEAT_STANDARD_ERROR = 0.0
SAMPLE_DEGREES_OF_FREEDOM = 1


def summarize_repeats(values: tuple[float | None, ...]) -> tuple[float | None, float | None]:
    """Returns (mean, standard error), or (None, None) when every repeat
    failed, which is how an unfittable candidate is kept in the table and out
    of the ranking."""
    scored = [value for value in values if value is not None and math.isfinite(value)]
    if not scored:
        return None, None
    mean = sum(scored) / len(scored)
    if len(scored) == SAMPLE_DEGREES_OF_FREEDOM:
        return mean, SINGLE_REPEAT_STANDARD_ERROR
    variance = sum((value - mean) ** 2 for value in scored) / (
        len(scored) - SAMPLE_DEGREES_OF_FREEDOM
    )
    return mean, math.sqrt(variance) / math.sqrt(len(scored))
