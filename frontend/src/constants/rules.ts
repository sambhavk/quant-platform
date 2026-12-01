/**
 * The rule tree's own limits and vocabulary (S-6.9, S-14).
 *
 * The caps mirror the backend's `MAX_RULE_DEPTH` and `MAX_RULE_NODES`, so the
 * editor disables Add group at the depth the request would be refused at
 * rather than letting the person build a tree the server throws away. The
 * operator keys come from `GET /api/catalog/rule-operators`, never from here:
 * registering an operator must not need a frontend change (R-18).
 */
export const MAX_RULE_DEPTH = 6;
export const MAX_RULE_NODES = 40;

export const BOOLEAN_AND = 'and';
export const BOOLEAN_OR = 'or';
export const BOOLEAN_NOT = 'not';
export const BOOLEAN_OPERATORS = [BOOLEAN_AND, BOOLEAN_OR, BOOLEAN_NOT] as const;

export const BOOLEAN_LABELS: Record<string, string> = {
  [BOOLEAN_AND]: 'All of',
  [BOOLEAN_OR]: 'Any of',
  [BOOLEAN_NOT]: 'Not',
};

export const NODE_TYPE_CONDITION = 'condition';
export const NODE_TYPE_BOOLEAN = 'boolean';

/** The threshold a new condition starts at, which the person then types over. */
export const NEW_CONDITION_THRESHOLD = 0;

/** A `not` group takes exactly one child, as the backend's node model does. */
export const NOT_CHILD_COUNT = 1;
