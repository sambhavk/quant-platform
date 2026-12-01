/**
 * The one table every screen's list is an instance of (S-12).
 *
 * Columns declare their own alignment and how to render a cell, so no screen
 * writes `<td className="n">` by hand and the mono/right-aligned figure
 * convention of the design cannot drift between screens.
 */
import type { ReactNode } from 'react';

export type ColumnAlign = 'text' | 'key' | 'number';

export interface TableColumn<TRow> {
  header: string;
  align?: ColumnAlign;
  render: (row: TRow) => ReactNode;
}

interface DataTableProps<TRow> {
  columns: readonly TableColumn<TRow>[];
  rows: readonly TRow[];
  rowKey: (row: TRow) => string;
  caption?: string;
}

const CELL_CLASS: Record<ColumnAlign, string | undefined> = {
  text: undefined,
  key: 'k',
  number: 'n',
};

/** Two columns may share a header, or carry none, so the position is part of
 * the key: a duplicate key would drop a cell. */
const columnKey = <TRow,>(column: TableColumn<TRow>, index: number): string =>
  `${String(index)}-${column.header}`;

const headerClass = (align: ColumnAlign | undefined) => (align === 'number' ? 'n' : undefined);

export const DataTable = <TRow,>({ columns, rows, rowKey, caption }: DataTableProps<TRow>) => (
  <div className="scroll">
    <table>
      {caption === undefined ? null : <caption>{caption}</caption>}
      <thead>
        <tr>
          {columns.map((column, index) => (
            <th key={columnKey(column, index)} className={headerClass(column.align)}>
              {column.header}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={rowKey(row)}>
            {columns.map((column, index) => (
              <td key={columnKey(column, index)} className={CELL_CLASS[column.align ?? 'text']}>
                {column.render(row)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);
