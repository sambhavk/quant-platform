/**
 * Every search run of one version, newest first.
 *
 * The Search tab used to show the newest search alone, which made each search
 * erase the one before it on screen: the method a person tried last week, and
 * what it scored, were in the database and nowhere else. The list is the
 * record, and selecting a row is what the trials below read - so comparing two
 * grids is reading two rows rather than remembering one.
 *
 * Opening is a button rather than a click handler on the row, so the list is
 * reachable from the keyboard and each row says which search it opens.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { formatMoment, formatRatio } from '@/constants/formats';
import { metricLabelOf } from '@/constants/metrics';
import type { SearchRunSummary } from '@/types/domain';

interface SearchHistoryTableProps {
  searches: readonly SearchRunSummary[];
  selectedId: number | null;
  onSelect: (searchRunId: number) => void;
}

const stateChipOf = (search: SearchRunSummary) => {
  if (search.abandoned_early) {
    return <span className="chip warn">{COPY_ML.history.state.abandoned}</span>;
  }
  if (search.recommended_trial_id === null || search.recommended_trial_id === undefined) {
    return <span className="chip bad">{COPY_ML.history.state.nothingScored}</span>;
  }
  return <span className="chip ok">{COPY_ML.history.state.scored}</span>;
};

export const SearchHistoryTable = ({
  searches,
  selectedId,
  onSelect,
}: SearchHistoryTableProps) => (
  <div className="scroll">
    <table>
      <caption>{COPY_ML.history.caption}</caption>
      <thead>
        <tr>
          <th>{COPY_ML.history.columns.search}</th>
          <th>{COPY_ML.history.columns.method}</th>
          <th>{COPY_ML.history.columns.objective}</th>
          <th className="n">{COPY_ML.history.columns.candidates}</th>
          <th className="n">{COPY_ML.history.columns.best}</th>
          <th>{COPY_ML.history.columns.state}</th>
          <th className="k">{COPY_ML.history.columns.started}</th>
        </tr>
      </thead>
      <tbody>
        {searches.map((search) => (
          <tr className={search.id === selectedId ? 'sel' : undefined} key={search.id}>
            <td>
              <button
                type="button"
                className="btn sm quiet"
                aria-haspopup="dialog"
                onClick={() => {
                  onSelect(search.id);
                }}
              >
                {COPY_ML.history.selectLabel(search.id)}
              </button>
            </td>
            <td>{search.search_key}</td>
            <td>{metricLabelOf(search.objective_key)}</td>
            <td className="n">{String(search.candidate_count)}</td>
            <td className="n">{formatRatio(search.recommended_objective_mean)}</td>
            <td>{stateChipOf(search)}</td>
            <td className="k">{formatMoment(search.created_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);
