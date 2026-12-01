/**
 * The unsaved manual strategy in front of the person (S-12.4).
 *
 * The draft lives here and is written only on Save, which is what makes "a
 * backtest always runs a saved version, never a draft" true: the rules that
 * produced a result cannot have changed underneath it. Switching tabs never
 * loses what was typed, because the draft outlives the tab.
 */
import { useState } from 'react';
import {
  BOOLEAN_AND,
  BOOLEAN_NOT,
  MAX_RULE_DEPTH,
  MAX_RULE_NODES,
  NOT_CHILD_COUNT,
} from '@/constants/rules';
import { COPY_BUILDER, DEFAULT_SEED } from '@/constants/copy-builder';
import type {
  BooleanRuleNode,
  IndicatorSelection,
  ManualRuleConfig,
  RuleTreeNode,
} from '@/types/strategy-config';
import type { StrategyVersion } from '@/types/domain';

const NO_NODES = 0;
const ONE_NODE = 1;
const ONE_LEVEL = 1;
const ROOT_DEPTH = 1;
const EMPTY_COLUMN = '';
const EMPTY_OPERATOR = '';

export interface ManualDraft {
  seed: number;
  allowShort: boolean;
  indicators: IndicatorSelection[];
  longEntry: BooleanRuleNode;
  shortEntry: BooleanRuleNode | null;
  exitRule: BooleanRuleNode | null;
}

/** An all-of or any-of group with nothing in it yet, which the editor fills. */
export const emptyRuleGroup = (operator: BooleanRuleNode['operator']): BooleanRuleNode => ({
  node_type: 'boolean',
  operator,
  children: [],
});

export const emptyManualDraft = (): ManualDraft => ({
  seed: DEFAULT_SEED,
  allowShort: false,
  indicators: [],
  longEntry: emptyRuleGroup(BOOLEAN_AND),
  shortEntry: null,
  exitRule: null,
});

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const asGroup = (value: unknown): BooleanRuleNode | null => {
  if (!isRecord(value) || value['node_type'] !== 'boolean') return null;
  const children = value['children'];
  const operator = value['operator'];
  if (!Array.isArray(children) || typeof operator !== 'string') return null;
  return {
    node_type: 'boolean',
    operator: operator as BooleanRuleNode['operator'],
    children: children as RuleTreeNode[],
  };
};

const asSelections = (value: unknown): IndicatorSelection[] =>
  Array.isArray(value)
    ? value.filter(isRecord).flatMap((entry) => {
        const indicatorKey = entry['indicator_key'];
        const columnName = entry['column_name'];
        if (typeof indicatorKey !== 'string' || typeof columnName !== 'string') return [];
        const configId = entry['indicator_config_id'];
        return [
          {
            indicator_key: indicatorKey,
            column_name: columnName,
            ...(typeof configId === 'number' ? { indicator_config_id: configId } : {}),
          },
        ];
      })
    : [];

/**
 * The saved version, read back as an editable draft. `config` is an untyped
 * document in the schema because the kind owns its shape, so every field is
 * checked here rather than trusted: a version saved by an older schema
 * version opens as a draft with the parts this builder understands.
 */
export const manualDraftFromVersion = (version: StrategyVersion): ManualDraft => {
  const config = version.config;
  const empty = emptyManualDraft();
  return {
    seed: version.seed,
    allowShort: version.allow_short,
    indicators: asSelections(config['indicators']),
    longEntry: asGroup(config['long_entry']) ?? empty.longEntry,
    shortEntry: asGroup(config['short_entry']),
    exitRule: asGroup(config['exit_rule']),
  };
};

/**
 * The config document the manual kind validates. `indicator_config_id` is
 * dropped on purpose: a version adopts whatever configuration is active at
 * save time, which is the only thing the builder offers (decision D-B).
 */
export const manualConfigOf = (draft: ManualDraft): ManualRuleConfig => ({
  indicators: draft.indicators.map((selection) => ({
    indicator_key: selection.indicator_key,
    column_name: selection.column_name,
  })),
  long_entry: draft.longEntry,
  short_entry: draft.allowShort ? draft.shortEntry : null,
  exit_rule: draft.exitRule,
  allow_short: draft.allowShort,
});

const countNodes = (node: RuleTreeNode): number =>
  node.node_type === 'condition'
    ? ONE_NODE
    : ONE_NODE + node.children.reduce((total, child) => total + countNodes(child), NO_NODES);

/** The trees this draft would actually send, which is what the server checks. */
const reachableTrees = (draft: ManualDraft): RuleTreeNode[] =>
  [draft.longEntry, draft.allowShort ? draft.shortEntry : null, draft.exitRule].filter(
    (tree): tree is BooleanRuleNode => tree !== null,
  );

/**
 * The biggest single tree, because the server caps each tree on its own: two
 * valid trees do not add up to an invalid one.
 */
export const largestRuleTreeSize = (draft: ManualDraft): number =>
  reachableTrees(draft).reduce(
    (largest, tree) => Math.max(largest, countNodes(tree)),
    NO_NODES,
  );

const depthOf = (node: RuleTreeNode, depth: number = ROOT_DEPTH): number =>
  node.node_type === 'condition'
    ? depth
    : Math.max(...node.children.map((child) => depthOf(child, depth + ONE_LEVEL)), depth);

/**
 * Every reason this draft would be refused, in the words the screen shows.
 *
 * The server refuses an empty group, a `not` with more than one child, a
 * condition with no column or operator, a column it does not know, a tree over
 * the node cap and a tree over the depth cap. Each of those is checked here
 * so Save is disabled with a reason rather than enabled into a refusal.
 */
export const draftProblems = (
  draft: ManualDraft,
  allowedColumns: readonly string[],
): readonly string[] => {
  const problems: string[] = [];
  const walk = (node: RuleTreeNode) => {
    if (node.node_type === 'condition') {
      if (node.column === EMPTY_COLUMN || node.operator === EMPTY_OPERATOR) {
        problems.push(COPY_BUILDER.rules.problemIncompleteCondition);
      } else if (!allowedColumns.includes(node.column)) {
        problems.push(COPY_BUILDER.rules.problemUnknownColumn(node.column));
      }
      return;
    }
    if (node.children.length === NO_NODES) {
      problems.push(COPY_BUILDER.rules.problemEmptyGroup);
      return;
    }
    if (node.operator === BOOLEAN_NOT && node.children.length > NOT_CHILD_COUNT) {
      problems.push(COPY_BUILDER.rules.problemNegationChildren);
    }
    for (const child of node.children) walk(child);
  };
  for (const tree of reachableTrees(draft)) {
    walk(tree);
    if (countNodes(tree) > MAX_RULE_NODES) {
      problems.push(COPY_BUILDER.rules.problemNodeCap(MAX_RULE_NODES));
    }
    if (depthOf(tree) > MAX_RULE_DEPTH) {
      problems.push(COPY_BUILDER.rules.problemDepthCap(MAX_RULE_DEPTH));
    }
  }
  return [...new Set(problems)];
};

/**
 * The draft with every condition on a column that is no longer chosen taken
 * out. Unchecking an indicator must not leave a rule reading a column the
 * strategy does not compute, which is the one way `ERR_UNKNOWN_RULE_COLUMN`
 * could be reached from this screen.
 */
export const prunedToColumns = (
  draft: ManualDraft,
  allowedColumns: readonly string[],
): ManualDraft => {
  const prune = (node: RuleTreeNode): RuleTreeNode | null => {
    if (node.node_type === 'condition') {
      return allowedColumns.includes(node.column) ? node : null;
    }
    return {
      ...node,
      children: node.children
        .map(prune)
        .filter((child): child is RuleTreeNode => child !== null),
    };
  };
  const pruneGroup = (group: BooleanRuleNode | null): BooleanRuleNode | null => {
    if (group === null) return null;
    const pruned = prune(group);
    return pruned !== null && pruned.node_type === 'boolean' ? pruned : null;
  };
  return {
    ...draft,
    longEntry: pruneGroup(draft.longEntry) ?? emptyRuleGroup(draft.longEntry.operator),
    shortEntry: pruneGroup(draft.shortEntry),
    exitRule: pruneGroup(draft.exitRule),
  };
};

/**
 * The draft starts from whatever the screen seeds it with, so the saved
 * version is in the editor on the first render rather than arriving through an
 * effect. The screen remounts this hook when the version changes.
 */
export const useManualDraft = (initial: ManualDraft) => {
  const [draft, setDraft] = useState<ManualDraft>(initial);
  const update = <TKey extends keyof ManualDraft>(key: TKey, value: ManualDraft[TKey]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };
  return { draft, update, setDraft };
};
