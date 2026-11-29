"""The user-authored rule tree (S-6.9).

A discriminated union on node_type, with a node cap and a depth cap validated
at the model boundary: a rule tree is request input, so the limits of S-14
belong here rather than in the evaluator, which must not be reached by a tree
too large to walk.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.constants.strategies import (
    BOOLEAN_NOT,
    MAX_RULE_DEPTH,
    MAX_RULE_NODES,
    NODE_TYPE_BOOLEAN,
    NODE_TYPE_CONDITION,
    NOT_CHILD_COUNT,
)
from app.exceptions.rule_depth_exceeded_error import RuleDepthExceededError

MINIMUM_CHILDREN = 1
ROOT_DEPTH = 1


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    node_type: Literal["condition"] = NODE_TYPE_CONDITION
    column: str = Field(min_length=1)
    operator: str = Field(min_length=1)
    threshold: float


class BooleanNode(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    node_type: Literal["boolean"] = NODE_TYPE_BOOLEAN
    operator: Literal["and", "or", "not"]
    children: list[RuleNode] = Field(min_length=MINIMUM_CHILDREN)

    @field_validator("children")
    @classmethod
    def reject_empty_children(cls, children: list[RuleNode]) -> list[RuleNode]:
        if not children:
            raise ValueError("a boolean node needs at least one child")
        return children

    @model_validator(mode="after")
    def reject_multi_child_negation(self) -> BooleanNode:
        if self.operator == BOOLEAN_NOT and len(self.children) != NOT_CHILD_COUNT:
            raise ValueError("a not node takes exactly one child")
        return self


RuleNode = Annotated[Condition | BooleanNode, Field(discriminator="node_type")]

BooleanNode.model_rebuild()


def count_nodes(node: Condition | BooleanNode) -> int:
    if isinstance(node, Condition):
        return 1
    return 1 + sum(count_nodes(child) for child in node.children)


def measure_depth(node: Condition | BooleanNode, depth: int = ROOT_DEPTH) -> int:
    if isinstance(node, Condition):
        return depth
    return max(measure_depth(child, depth + 1) for child in node.children)


def assert_within_limits(node: Condition | BooleanNode) -> None:
    """Raised as a domain error rather than a validation error so the client
    sees which limit it hit, and sees it before any frame is loaded."""
    depth = measure_depth(node)
    nodes = count_nodes(node)
    if depth > MAX_RULE_DEPTH or nodes > MAX_RULE_NODES:
        raise RuleDepthExceededError(
            details={
                "depth": depth,
                "max_rule_depth": MAX_RULE_DEPTH,
                "nodes": nodes,
                "max_rule_nodes": MAX_RULE_NODES,
            }
        )
