/**
 * Everything the manual builder shows that is derived rather than read
 * (S-12.4).
 *
 * The screen needs the rule columns, the operators, the warmup, whether the
 * saved version is pinned behind the registry, and every reason the draft
 * would be refused. All of it falls out of the draft and two reads, so it is
 * derived in one place instead of inline in the markup.
 */
import { useMemo } from 'react';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { useCatalog } from '@/hooks/use-catalog';
import { draftProblems, largestRuleTreeSize, type ManualDraft } from '@/hooks/use-manual-draft';
import type { RuleColumnOption, RuleOperatorOption } from '@/components/rule-tree-editor';
import type { IndicatorRegistryEntry } from '@/types/domain';

const NO_WARMUP = 0;
const NOTHING = 0;

export const useManualBuilderView = (
  draft: ManualDraft,
  entries: readonly IndicatorRegistryEntry[],
) => {
  const operators = useCatalog('rule-operators');

  const columns = useMemo<RuleColumnOption[]>(
    () =>
      draft.indicators.map((selection) => ({
        column: selection.column_name,
        label:
          entries.find((entry) => entry.indicator_key === selection.indicator_key)?.label ??
          selection.indicator_key,
      })),
    [draft.indicators, entries],
  );

  const operatorOptions = useMemo<RuleOperatorOption[]>(
    () =>
      (operators.data?.items ?? []).map((entry) => ({ key: entry.key, label: entry.label })),
    [operators.data],
  );

  const allowedColumns = useMemo(() => columns.map((one) => one.column), [columns]);

  const warmupSessions = draft.indicators.reduce((longest, selection) => {
    const entry = entries.find((one) => one.indicator_key === selection.indicator_key);
    return Math.max(longest, entry?.active_config.warmup_bars ?? NO_WARMUP);
  }, NO_WARMUP);

  /** A saved version pinned to a configuration the registry has replaced. */
  const isStalePinned = draft.indicators.some((selection) => {
    const entry = entries.find((one) => one.indicator_key === selection.indicator_key);
    return (
      selection.indicator_config_id !== undefined &&
      entry !== undefined &&
      selection.indicator_config_id !== entry.active_config.id
    );
  });

  const problems = draftProblems(draft, allowedColumns);
  const isAddDisabled = allowedColumns.length === NOTHING || operatorOptions.length === NOTHING;

  return {
    operators,
    columns,
    operatorOptions,
    allowedColumns,
    warmupSessions,
    isStalePinned,
    problems,
    isAddDisabled,
    largestTree: largestRuleTreeSize(draft),
    warmupNote:
      warmupSessions === NO_WARMUP
        ? COPY_BUILDER.rules.warmupUnknown
        : COPY_BUILDER.rules.warmupNote(warmupSessions),
  };
};
