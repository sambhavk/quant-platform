/**
 * A destructive action that takes two clicks (S-12).
 *
 * Deleting a ticker's bars or an orphaned artifact cannot be undone, and these
 * controls sit in a dense table where a mis-click is easy. The first click
 * arms the button and says what will happen; the second does it. An armed
 * button announces itself, so the change is not carried by colour alone.
 */
import { useState } from 'react';
import { COPY } from '@/constants/copy';

interface ConfirmButtonProps {
  label: string;
  confirmLabel: string;
  /** What will be deleted, read out when the button arms. */
  subject: string;
  isDisabled?: boolean;
  /**
   * The name a screen reader reads, where the visible label alone would not
   * say which row's thing is being deleted.
   */
  ariaLabel?: string;
  onConfirm: () => void;
}

export const ConfirmButton = ({
  label,
  confirmLabel,
  subject,
  isDisabled = false,
  ariaLabel,
  onConfirm,
}: ConfirmButtonProps) => {
  const [isArmed, setIsArmed] = useState(false);

  return (
    <span className="row">
      <button
        type="button"
        className={isArmed ? 'btn quiet bad' : 'btn quiet'}
        disabled={isDisabled}
        {...(ariaLabel === undefined ? {} : { 'aria-label': ariaLabel })}
        onClick={() => {
          if (!isArmed) {
            setIsArmed(true);
            return;
          }
          setIsArmed(false);
          onConfirm();
        }}
      >
        {isArmed ? confirmLabel : label}
      </button>
      {isArmed ? (
        <>
          <span className="hint" role="status">
            {COPY.states.confirmOnce(subject)}
          </span>
          <button
            type="button"
            className="btn quiet"
            onClick={() => {
              setIsArmed(false);
            }}
          >
            {COPY.states.cancelConfirm}
          </button>
        </>
      ) : null}
    </span>
  );
};
