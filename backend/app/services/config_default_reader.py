"""The values a config model applies when a field is left out.

Published on the catalog so a builder screen starts from the backend's own
defaults rather than from a second copy of them: a copy is what drifts, and a
drifted copy wins silently, because the screen always sends the field.

Read off the model's own fields rather than restated here, so a default changes
in exactly one place - the constant the field is declared with - and the
catalog follows it.

Only a field whose resolved default is already a scalar is published. A
required field has no default to serve, and a nested or factory-built default
is a document rather than a value one input can hold; `None` says the field is
absent rather than naming a value.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

SCALAR_DEFAULT_TYPES: Final[tuple[type, ...]] = (bool, int, float, str)


def read_scalar_defaults(model: type[BaseModel]) -> dict[str, Any]:
    defaults: dict[str, Any] = {}
    for field_name, field in model.model_fields.items():
        if field.is_required():
            continue
        default = field.get_default(call_default_factory=False)
        if default is PydanticUndefined or not isinstance(default, SCALAR_DEFAULT_TYPES):
            continue
        defaults[field_name] = default
    return defaults
