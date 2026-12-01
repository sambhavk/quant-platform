/**
 * The Rules tab of the manual builder (S-12.4).
 *
 * Entry, short entry and exit are the same editor over the same columns, and
 * the columns are exactly the indicators chosen below them: that is what makes
 * `ERR_UNKNOWN_RULE_COLUMN` unreachable from this screen. Unchecking an
 * indicator prunes the rules that read it rather than leaving them pointing at
 * a column the strategy no longer computes.
 */
import { AsyncSection } from './async-section';
import { ErrorState } from './error-state';
import { IndicatorSelectionPanel } from './indicator-selection-panel';
import { RulePanel } from './rule-panel';
import { NO_ITEMS } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { BOOLEAN_AND, BOOLEAN_OR } from '@/constants/rules';
import { emptyRuleGroup, prunedToColumns, type ManualDraft } from '@/hooks/use-manual-draft';
import type { useManualBuilderView } from '@/hooks/use-manual-builder-view';
import type { IndicatorRegistryEntry, Page } from '@/types/domain';
import type { UseQueryResult } from '@tanstack/react-query';
import type { IndicatorSelection } from '@/types/strategy-config';

interface ManualRulesTabProps {
  draft: ManualDraft;
  view: ReturnType<typeof useManualBuilderView>;
  indicators: UseQueryResult<Page<IndicatorRegistryEntry>>;
  onChange: (draft: ManualDraft) => void;
}

export const ManualRulesTab = ({ draft, view, indicators, onChange }: ManualRulesTabProps) => {
  const patch = <TKey extends keyof ManualDraft>(key: TKey, value: ManualDraft[TKey]) => {
    onChange({ ...draft, [key]: value });
  };

  const onSelectIndicators = (selected: IndicatorSelection[]) => {
    onChange(
      prunedToColumns(
        { ...draft, indicators: selected },
        selected.map((one) => one.column_name),
      ),
    );
  };

  return (
    <>
      {view.operators.error === null ? null : (
        <ErrorState
          error={view.operators.error}
          onRetry={() => void view.operators.refetch()}
        />
      )}
      {view.operators.error === null && view.operatorOptions.length === NO_ITEMS ? (
        <p className="note warnnote">{COPY_BUILDER.rules.operatorsEmpty}</p>
      ) : null}

      <RulePanel
        title={COPY_BUILDER.rules.entryTitle}
        subtitle={COPY_BUILDER.rules.entrySubtitle}
        node={draft.longEntry}
        columns={view.columns}
        operators={view.operatorOptions}
        idPrefix="long-entry"
        isAddDisabled={view.isAddDisabled}
        onChange={(node) => {
          patch('longEntry', node);
        }}
      />

      <div className="panel">
        <div className="body row">
          <div className="field">
            <label htmlFor="allow-short">{COPY.builder.allowShortLabel}</label>
            <input
              id="allow-short"
              type="checkbox"
              checked={draft.allowShort}
              onChange={(event) => {
                patch('allowShort', event.target.checked);
              }}
            />
          </div>
        </div>
      </div>

      {draft.allowShort ? (
        <RulePanel
          title={COPY_BUILDER.rules.shortEntryTitle}
          subtitle={COPY_BUILDER.rules.shortEntrySubtitle}
          node={draft.shortEntry}
          columns={view.columns}
          operators={view.operatorOptions}
          idPrefix="short-entry"
          isAddDisabled={view.isAddDisabled}
          addLabel={COPY_BUILDER.rules.addShortEntry}
          removeLabel={COPY_BUILDER.rules.removeShortEntry}
          onAdd={() => {
            patch('shortEntry', emptyRuleGroup(BOOLEAN_AND));
          }}
          onRemove={() => {
            patch('shortEntry', null);
          }}
          onChange={(node) => {
            patch('shortEntry', node);
          }}
        />
      ) : null}

      <RulePanel
        title={COPY_BUILDER.rules.exitTitle}
        subtitle={COPY_BUILDER.rules.exitSubtitle}
        node={draft.exitRule}
        columns={view.columns}
        operators={view.operatorOptions}
        idPrefix="exit-rule"
        isAddDisabled={view.isAddDisabled}
        addLabel={COPY_BUILDER.rules.addExit}
        removeLabel={COPY_BUILDER.rules.removeExit}
        onAdd={() => {
          patch('exitRule', emptyRuleGroup(BOOLEAN_OR));
        }}
        onRemove={() => {
          patch('exitRule', null);
        }}
        onChange={(node) => {
          patch('exitRule', node);
        }}
      />

      <AsyncSection
        isPending={indicators.isPending}
        error={indicators.error}
        data={indicators.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY_BUILDER.indicators.empty}
        onRetry={() => void indicators.refetch()}
      >
        {(page) => (
          <IndicatorSelectionPanel
            entries={page.items}
            selected={draft.indicators}
            onChange={onSelectIndicators}
            isStalePinned={view.isStalePinned}
          />
        )}
      </AsyncSection>

      <p className="note">{view.warmupNote}</p>
    </>
  );
};
