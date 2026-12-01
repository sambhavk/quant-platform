/**
 * The one choice the gate exists to take (S-12.10).
 *
 * Presentation only: the band, the order and the reason per candidate are
 * decided before they arrive here, because the list must not be able to say
 * anything the search response did not carry. The last row is always the
 * manual choice, so the person can step outside the search without leaving
 * the gate.
 */
import { MANUAL_CANDIDATE } from '@/constants/config';
import { COPY_GATE } from '@/constants/copy-gate';

/** One row of the list, already written out by the screen that derived it. */
export interface CandidateChoice {
  trialId: number;
  hyperparameters: string;
  why: string;
  score: string;
  standardError: string;
}

interface CandidateListProps {
  candidates: readonly CandidateChoice[];
  /** The chosen trial's id, or `MANUAL_CANDIDATE` for values entered by hand. */
  selected: number;
  onSelect: (selected: number) => void;
  labelledBy: string;
}

const RADIO_GROUP_NAME = 'gate-candidate';

const classOf = (isSelected: boolean) => (isSelected ? 'cand on' : 'cand');

export const CandidateList = ({
  candidates,
  selected,
  onSelect,
  labelledBy,
}: CandidateListProps) => (
  <div
    className="cands"
    role="radiogroup"
    aria-label={COPY_GATE.candidatesLabel}
    aria-labelledby={labelledBy}
  >
    {candidates.map((candidate) => (
      <label key={candidate.trialId} className={classOf(selected === candidate.trialId)}>
        <input
          type="radio"
          name={RADIO_GROUP_NAME}
          checked={selected === candidate.trialId}
          onChange={() => {
            onSelect(candidate.trialId);
          }}
        />
        <span>
          <span className="hp">{candidate.hyperparameters}</span>
          <span className="why">{candidate.why}</span>
        </span>
        <span className="sc">
          {candidate.score}
          <em>{candidate.standardError}</em>
        </span>
      </label>
    ))}
    <label className={classOf(selected === MANUAL_CANDIDATE)}>
      <input
        type="radio"
        name={RADIO_GROUP_NAME}
        checked={selected === MANUAL_CANDIDATE}
        onChange={() => {
          onSelect(MANUAL_CANDIDATE);
        }}
      />
      <span>
        <span className="hp">{COPY_GATE.manual.label}</span>
        <span className="why">{COPY_GATE.manual.why}</span>
      </span>
      <span className="sc">{COPY_GATE.manual.score}</span>
    </label>
  </div>
);
