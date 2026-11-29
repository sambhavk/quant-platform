"""AC-ext-2, the mechanical form of "the branch lives in the registry, not the
caller" (S-15.4).

An AST check over every module under `app/services/` and `app/routers/`: a
comparison - `==`, `!=`, `in`, `not in`, or a `match` case - between an entity
key and a string literal is a branch on a plugin key, which is exactly what
R-18 forbids. The identifiers it watches are any ending in `_key` plus `kind`,
`job_type` and `timeframe`, the four names S-24.0 lists as validated by a
registry rather than by a caller.

The check reports the module path and the line number, because a violation is
only actionable if the owner can find it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[2]
SCANNED_PACKAGES = ("app/services", "app/routers")
PYTHON_GLOB = "*.py"
ENTITY_KEY_SUFFIX = "_key"
ENTITY_KEY_NAMES = frozenset({"kind", "job_type", "timeframe"})
BRANCHING_OPERATORS = (ast.Eq, ast.NotEq, ast.In, ast.NotIn)
COMPARISON_KIND = "comparison"
MATCH_KIND = "match"
SAMPLE_MODULE_PATH = "app/services/forbidden_branching_service.py"
FORBIDDEN_COMPARISON_SOURCE = """
def choose(cost_model_key: str) -> int:
    if cost_model_key == "india_equity":
        return 1
    return 0
"""
FORBIDDEN_MATCH_SOURCE = """
def choose(job_type: str) -> int:
    match job_type:
        case "backtest":
            return 1
        case _:
            return 0
"""
ALLOWED_REGISTRY_LOOKUP_SOURCE = """
def choose(registry, cost_model_key: str, kind: str) -> object:
    if cost_model_key not in registry.keys():
        raise LookupError(cost_model_key)
    return registry.get(kind)
"""


@dataclass(frozen=True, slots=True)
class EntityBranch:
    """One branch on an entity key, named by where it is written."""

    path: str
    line: int
    kind: str
    source: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.kind} on an entity key: {self.source}"


def _is_entity_key(node: ast.expr) -> bool:
    if isinstance(node, ast.Name):
        identifier = node.id
    elif isinstance(node, ast.Attribute):
        identifier = node.attr
    else:
        return False
    return identifier.endswith(ENTITY_KEY_SUFFIX) or identifier in ENTITY_KEY_NAMES


def _is_string_literal(node: ast.expr) -> bool:
    """A bare string, or a collection of them: `key in ("a", "b")` is the same
    branch written once instead of twice."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return bool(node.elts) and all(_is_string_literal(element) for element in node.elts)
    return False


def _compares_entity_key_to_literal(node: ast.Compare) -> bool:
    operands = [node.left, *node.comparators]
    pairs = zip(operands, operands[1:], strict=False)
    return any(
        isinstance(operator, BRANCHING_OPERATORS)
        and (
            (_is_entity_key(left) and _is_string_literal(right))
            or (_is_entity_key(right) and _is_string_literal(left))
        )
        for operator, (left, right) in zip(node.ops, pairs, strict=False)
    )


def _matches_entity_key_against_literal(node: ast.Match) -> bool:
    if not _is_entity_key(node.subject):
        return False
    return any(
        isinstance(pattern, ast.MatchValue) and _is_string_literal(pattern.value)
        for case in node.cases
        for pattern in ast.walk(case.pattern)
    )


def find_entity_branches(source: str, path: str) -> tuple[EntityBranch, ...]:
    tree = ast.parse(source, filename=path)
    found: list[EntityBranch] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and _compares_entity_key_to_literal(node):
            found.append(
                EntityBranch(
                    path=path, line=node.lineno, kind=COMPARISON_KIND, source=ast.unparse(node)
                )
            )
        elif isinstance(node, ast.Match) and _matches_entity_key_against_literal(node):
            found.append(
                EntityBranch(
                    path=path,
                    line=node.lineno,
                    kind=MATCH_KIND,
                    source=ast.unparse(node.subject),
                )
            )
    return tuple(found)


def _scanned_modules() -> tuple[Path, ...]:
    return tuple(
        sorted(
            path
            for package in SCANNED_PACKAGES
            for path in (BACKEND_ROOT / package).rglob(PYTHON_GLOB)
        )
    )


def test_the_scan_covers_the_service_and_router_packages() -> None:
    assert _scanned_modules(), f"no module found under {SCANNED_PACKAGES}"


def test_no_service_or_router_module_branches_on_an_entity_key() -> None:
    violations = [
        branch
        for path in _scanned_modules()
        for branch in find_entity_branches(path.read_text(), str(path.relative_to(BACKEND_ROOT)))
    ]
    assert not violations, "a branch on an entity key belongs in a registry (R-18):\n" + "\n".join(
        str(violation) for violation in violations
    )


@pytest.mark.parametrize(
    ("source", "expected_kind", "expected_line"),
    [
        (FORBIDDEN_COMPARISON_SOURCE, COMPARISON_KIND, 3),
        (FORBIDDEN_MATCH_SOURCE, MATCH_KIND, 3),
    ],
    ids=(COMPARISON_KIND, MATCH_KIND),
)
def test_a_module_branching_on_an_entity_key_is_reported_with_its_path_and_line(
    source: str, expected_kind: str, expected_line: int
) -> None:
    """AC-ext-2 itself: the check must fail, and name the file and the line, for
    a module that compares an entity key against a string literal."""
    found = find_entity_branches(source, SAMPLE_MODULE_PATH)

    assert len(found) == 1
    assert found[0].kind == expected_kind
    assert found[0].path == SAMPLE_MODULE_PATH
    assert found[0].line == expected_line
    assert SAMPLE_MODULE_PATH in str(found[0])
    assert str(expected_line) in str(found[0])


def test_a_registry_lookup_on_an_entity_key_is_not_a_violation() -> None:
    """The check must not punish the shape R-18 asks for: a key handed to a
    registry, and a membership test against the registry's own key set."""
    assert find_entity_branches(ALLOWED_REGISTRY_LOOKUP_SOURCE, SAMPLE_MODULE_PATH) == ()
