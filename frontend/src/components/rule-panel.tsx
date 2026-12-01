/**
 * The Rules tab of the manual builder (S-12.4).
 *
 * Entry, short entry and exit are three trees over the same columns, so they
 * are one component parameterized three times rather than three near-copies.
 * The column list is exactly the indicators chosen below it, which is what
 * makes `ERR_UNKNOWN_RULE_COLUMN` unreachable from this screen.
 */
import {
  RuleTreeEditor,
  type RuleColumnOption,
  type RuleOperatorOption,
} from './rule-tree-editor';
import { COPY_BUILDER } from '@/constants/copy-builder';
import type { BooleanRuleNode, RuleTreeNode } from '@/types/strategy-config';

interface RulePanelProps {
  title: string;
  subtitle: string;
  node: BooleanRuleNode | null;
  columns: readonly RuleColumnOption[];
  operators: readonly RuleOperatorOption[];
  idPrefix: string;
  onChange: (node: BooleanRuleNode) => void;
  addLabel?: string;
  removeLabel?: string;
  onAdd?: () => void;
  onRemove?: () => void;
  /** True while no column or no registered operator exists to write on. */
  isAddDisabled?: boolean;
}

/** The root of each tree is a group, so a child replacing it is refused. */
const asGroup = (node: RuleTreeNode, fallback: BooleanRuleNode): BooleanRuleNode =>
  node.node_type === 'boolean' ? node : fallback;

export const RulePanel = ({
  title,
  subtitle,
  node,
  columns,
  operators,
  idPrefix,
  onChange,
  addLabel,
  removeLabel,
  onAdd,
  onRemove,
  isAddDisabled = false,
}: RulePanelProps) => (
  <div className="panel">
    <header>
      <h2>{title}</h2>
      <p>{subtitle}</p>
    </header>
    <div className="body">
      {columns.length === 0 ? <p className="note">{COPY_BUILDER.rules.noColumns}</p> : null}
      {node === null ? (
        <button type="button" className="btn quiet" disabled={isAddDisabled} onClick={onAdd}>
          {addLabel}
        </button>
      ) : (
        <>
          <RuleTreeEditor
            node={node}
            columns={columns}
            operators={operators}
            idPrefix={idPrefix}
            isAddDisabled={isAddDisabled}
            onChange={(updated) => {
              onChange(asGroup(updated, node));
            }}
          />
          {onRemove === undefined ? null : (
            <div className="row">
              <button type="button" className="btn quiet" onClick={onRemove}>
                {removeLabel}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  </div>
);
