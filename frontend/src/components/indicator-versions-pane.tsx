/**
 * The Versions tab of the indicator detail screen (S-12.4).
 *
 * One version is active at a time and the rest stay readable, because a
 * strategy pinned to an older one still means what it meant. The delete
 * control stays visible on every row: the server's refusal of an active or
 * pinned version is the answer, and it is shown.
 *
 * Deleting takes two clicks and names the version in both the armed sentence
 * and the button's accessible name, because every row's button would
 * otherwise be called just "Delete".
 */
import { AsyncSection } from './async-section';
import { ConfirmButton } from './confirm-button';
import { DataTable, type TableColumn } from './data-table';
import { Panel } from './panel';
import { INDICATOR_CONFIG_STATE_ACTIVE, NO_ITEMS } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { formatCount, formatDate, formatParameterMap } from '@/constants/formats';
import type { IndicatorConfigVersion, Page } from '@/types/domain';
import type { UseQueryResult } from '@tanstack/react-query';

/** Active is the one state with a colour, so it is also the one with a dot. */
const stateChipClass = (state: string) =>
  state === INDICATOR_CONFIG_STATE_ACTIVE ? 'chip ok' : 'chip';

const versionColumns = (
  onDelete: (versionNumber: number) => void,
  deletingVersion: number | undefined,
): readonly TableColumn<IndicatorConfigVersion>[] => [
  {
    header: COPY.indicators.columns.version,
    align: 'key',
    render: (row) => COPY_INDICATORS.versionLabel(row.version_number),
  },
  {
    header: COPY_INDICATORS.columns.parameters,
    align: 'key',
    render: (row) => formatParameterMap(row.parameters),
  },
  {
    header: COPY_INDICATORS.columns.pinnedBy,
    align: 'number',
    render: (row) => formatCount(row.pinned_by_count),
  },
  {
    header: COPY_INDICATORS.columns.saved,
    align: 'key',
    render: (row) => formatDate(row.created_at),
  },
  {
    header: COPY_INDICATORS.columns.state,
    render: (row) => (
      <span className={stateChipClass(row.state)}>
        {row.state === INDICATOR_CONFIG_STATE_ACTIVE ? <i className="dot" /> : null}
        {row.state}
      </span>
    ),
  },
  {
    header: COPY_INDICATORS.columns.action,
    render: (row) => (
      <ConfirmButton
        label={
          deletingVersion === row.version_number
            ? COPY_INDICATORS.versions.deleting
            : COPY_INDICATORS.versions.deleteAction
        }
        confirmLabel={COPY_INDICATORS.versions.confirmDelete}
        subject={COPY_INDICATORS.versions.deleteSubject(row.version_number)}
        ariaLabel={COPY_INDICATORS.versions.deleteVersionLabel(row.version_number)}
        isDisabled={deletingVersion === row.version_number}
        onConfirm={() => {
          onDelete(row.version_number);
        }}
      />
    ),
  },
];

interface IndicatorVersionsPaneProps {
  versions: UseQueryResult<Page<IndicatorConfigVersion>>;
  deletingVersion: number | undefined;
  onDelete: (versionNumber: number) => void;
}

export const IndicatorVersionsPane = ({
  versions,
  deletingVersion,
  onDelete,
}: IndicatorVersionsPaneProps) => (
  <AsyncSection<Page<IndicatorConfigVersion>>
    isPending={versions.isPending}
    error={versions.error}
    data={versions.data}
    isEmpty={(page) => page.items.length === NO_ITEMS}
    emptyMessage={COPY_INDICATORS.versions.empty}
    onRetry={() => void versions.refetch()}
  >
    {(page) => (
      <Panel
        title={COPY_INDICATORS.versions.title}
        subtitle={COPY_INDICATORS.versions.subtitle}
      >
        <DataTable
          columns={versionColumns(onDelete, deletingVersion)}
          rows={page.items}
          rowKey={(row) => String(row.id)}
          caption={COPY_INDICATORS.versions.caption}
        />
      </Panel>
    )}
  </AsyncSection>
);
