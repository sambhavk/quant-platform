/**
 * The one modal card on this app: a titled dialog over a closing backdrop.
 *
 * Extracted from the trials dialog, which was the only modal in the codebase
 * and so was also the only place that knew how one has to behave - Escape
 * closes it, a click on the backdrop closes it and a click on the card does
 * not, and focus moves into the card so the keyboard is inside what just
 * opened. A second screen needing a modal would have copied all four, and a
 * copy is where one of them goes missing.
 *
 * It carries no copy of its own: the title, the subtitle and the whole footer
 * come from the screen that opens it, because what a dialog is for is the one
 * thing it cannot know.
 */
import { useEffect, useId, useRef, type ReactNode } from 'react';

interface ModalDialogProps {
  title: string;
  /**
   * Opt-in: a dialog that holds a form of short fields rather than a table
   * reads at a narrower width. Left off, the card keeps the wide default, so
   * no existing dialog changes.
   */
  isNarrow?: boolean;
  subtitle?: string | undefined;
  footer?: ReactNode;
  children: ReactNode;
  onClose: () => void;
}

const ESCAPE_KEY = 'Escape';
const NOT_IN_TAB_ORDER = -1;
const CARD_CLASS = 'gate plain';
const NARROW_CARD_CLASS = `${CARD_CLASS} narrow`;

export const ModalDialog = ({
  title,
  isNarrow = false,
  subtitle,
  footer,
  children,
  onClose,
}: ModalDialogProps) => {
  const card = useRef<HTMLDivElement>(null);
  /**
   * The heading labels the dialog, so the id has to exist and has to be unique
   * without the opening screen inventing one.
   */
  const headingId = useId();

  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === ESCAPE_KEY) onClose();
    };
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('keydown', close);
    };
  }, [onClose]);

  /** Focus moves into the dialog, so the keyboard is inside what just opened. */
  useEffect(() => {
    card.current?.focus();
  }, []);

  return (
    /* The backdrop closes on its own clicks and not on the card's, which is
       what the stopped propagation below is for. */
    <div
      className="modal"
      role="presentation"
      onClick={() => {
        onClose();
      }}
    >
      <div
        className={isNarrow ? NARROW_CARD_CLASS : CARD_CLASS}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        tabIndex={NOT_IN_TAB_ORDER}
        ref={card}
        onClick={(event) => {
          event.stopPropagation();
        }}
      >
        <header>
          <h2 id={headingId}>{title}</h2>
          {subtitle === undefined ? null : <p>{subtitle}</p>}
        </header>
        <div className="body">{children}</div>
        {footer === undefined ? null : <footer>{footer}</footer>}
      </div>
    </div>
  );
};
