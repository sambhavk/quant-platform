/**
 * The nested rule editor (S-12.4).
 *
 * Each leaf is a column, an operator and a threshold; each branch is an
 * all-of, any-of or not group. The column dropdown lists exactly the indicator
 * columns chosen for this strategy, which is what makes
 * `ERR_UNKNOWN_RULE_COLUMN` unreachable from the UI rather than merely
 * unlikely. Add group stops at the depth the request would be refused at, so
 * the editor and the server agree on the limit without the editor owning it.
 */
import { COPY } from '@/constants/copy';
import { COPY_BUILDER } from '@/constants/copy-builder';
import {
  BOOLEAN_AND,
  BOOLEAN_LABELS,
  BOOLEAN_NOT,
  BOOLEAN_OPERATORS,
  MAX_RULE_DEPTH,
  NEW_CONDITION_THRESHOLD,
} from '@/constants/rules';
import type { BooleanRuleNode, ConditionNode, RuleTreeNode } from '@/types/strategy-config';

const ROOT_DEPTH = 1;
const ONLY_CHILD = 1;
const CONDITION_LEVEL = 1;

export interface RuleColumnOption {
  column: string;
  label: string;
}

export interface RuleOperatorOption {
  key: string;
  label: string;
}

interface RuleTreeEditorProps {
  node: RuleTreeNode;
  columns: readonly RuleColumnOption[];
  operators: readonly RuleOperatorOption[];
  onChange: (node: RuleTreeNode) => void;
  idPrefix: string;
  depth?: number;
  /** True while there is nothing to write a rule on: no column, or no
   * operator registered. Adding then would create a condition the server
   * refuses for an empty column or operator. */
  isAddDisabled?: boolean;
}

export const newCondition = (column: string, operator: string): ConditionNode => ({
  node_type: 'condition',
  column,
  operator,
  threshold: NEW_CONDITION_THRESHOLD,
});

export const newGroup = (child: RuleTreeNode): BooleanRuleNode => ({
  node_type: 'boolean',
  operator: BOOLEAN_AND,
  children: [child],
});

const ConditionRow = ({
  node,
  columns,
  operators,
  onChange,
  idPrefix,
}: Omit<RuleTreeEditorProps, 'depth'> & { node: ConditionNode }) => (
  <div className="rule">
    <label className="visually-hidden" htmlFor={`${idPrefix}-column`}>
      {COPY_BUILDER.rules.columnLabel}
    </label>
    <select
      id={`${idPrefix}-column`}
      value={node.column}
      onChange={(event) => {
        onChange({ ...node, column: event.target.value });
      }}
    >
      {columns.map((option) => (
        <option key={option.column} value={option.column}>
          {option.label}
        </option>
      ))}
    </select>
    <label className="visually-hidden" htmlFor={`${idPrefix}-operator`}>
      {COPY_BUILDER.rules.operatorLabel}
    </label>
    <select
      id={`${idPrefix}-operator`}
      value={node.operator}
      onChange={(event) => {
        onChange({ ...node, operator: event.target.value });
      }}
    >
      {operators.map((option) => (
        <option key={option.key} value={option.key}>
          {option.label}
        </option>
      ))}
    </select>
    <label className="visually-hidden" htmlFor={`${idPrefix}-threshold`}>
      {COPY_BUILDER.rules.thresholdLabel}
    </label>
    <input
      id={`${idPrefix}-threshold`}
      inputMode="decimal"
      value={String(node.threshold)}
      onChange={(event) => {
        onChange({ ...node, threshold: Number(event.target.value) });
      }}
    />
  </div>
);

export const RuleTreeEditor = ({
  node,
  columns,
  operators,
  onChange,
  idPrefix,
  depth = ROOT_DEPTH,
  isAddDisabled = false,
}: RuleTreeEditorProps) => {
  if (node.node_type === 'condition') {
    return (
      <ConditionRow
        node={node}
        columns={columns}
        operators={operators}
        onChange={onChange}
        idPrefix={idPrefix}
      />
    );
  }

  /**
   * A group added here holds conditions one level below it, and the server
   * measures depth down to the condition: a group at the cap would carry a
   * condition past it.
   */
  const canNest = depth + CONDITION_LEVEL < MAX_RULE_DEPTH;
  const replaceChild = (index: number, child: RuleTreeNode) => {
    onChange({
      ...node,
      children: node.children.map((existing, position) =>
        position === index ? child : existing,
      ),
    });
  };
  const removeChild = (index: number) => {
    onChange({
      ...node,
      children: node.children.filter((_child, position) => position !== index),
    });
  };
  const firstColumn = columns[0]?.column ?? '';
  const firstOperator = operators[0]?.key ?? '';

  return (
    <div className="rules">
      <div className="row">
        <label className="visually-hidden" htmlFor={`${idPrefix}-joint`}>
          Group operator
        </label>
        <select
          id={`${idPrefix}-joint`}
          value={node.operator}
          onChange={(event) => {
            onChange({
              ...node,
              operator: event.target.value as BooleanRuleNode['operator'],
              children:
                event.target.value === BOOLEAN_NOT
                  ? node.children.slice(0, ONLY_CHILD)
                  : node.children,
            });
          }}
        >
          {BOOLEAN_OPERATORS.map((operator) => (
            <option key={operator} value={operator}>
              {BOOLEAN_LABELS[operator] ?? operator}
            </option>
          ))}
        </select>
      </div>
      {node.children.map((child, index) => (
        <div className="rule" key={`${idPrefix}-${String(index)}`}>
          <RuleTreeEditor
            node={child}
            columns={columns}
            operators={operators}
            idPrefix={`${idPrefix}-${String(index)}`}
            depth={depth + ONLY_CHILD}
            isAddDisabled={isAddDisabled}
            onChange={(updated) => {
              replaceChild(index, updated);
            }}
          />
          <button
            type="button"
            className="x"
            aria-label="Remove rule"
            onClick={() => {
              removeChild(index);
            }}
          >
            ×
          </button>
        </div>
      ))}
      <div className="row">
        <button
          type="button"
          className="btn quiet"
          disabled={
            isAddDisabled ||
            (node.operator === BOOLEAN_NOT && node.children.length >= ONLY_CHILD)
          }
          onClick={() => {
            onChange({
              ...node,
              children: [...node.children, newCondition(firstColumn, firstOperator)],
            });
          }}
        >
          {COPY.builder.addCondition}
        </button>
        <button
          type="button"
          className="btn quiet"
          disabled={!canNest || isAddDisabled}
          title={canNest ? undefined : COPY.builder.depthReached}
          onClick={() => {
            onChange({
              ...node,
              children: [...node.children, newGroup(newCondition(firstColumn, firstOperator))],
            });
          }}
        >
          {COPY.builder.addGroup}
        </button>
      </div>
    </div>
  );
};
