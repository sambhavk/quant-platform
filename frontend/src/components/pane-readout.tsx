/**
 * One pane's figures for the session under the crosshair (S-12.1).
 *
 * It sits inside the pane it describes, top-left, the way every price
 * terminal writes it: the alternative is one readout above the chart, which
 * makes the reader carry a number down three panes to the line it belongs to.
 *
 * The pointer passes straight through it, so it never takes a hover away from
 * the chart underneath.
 */
import type { PaneReadout } from '@/types/chart';

interface PaneReadoutProps {
  readout: PaneReadout;
}

export const PaneReadoutRow = ({ readout }: PaneReadoutProps) => (
  <div className="paneread">
    <span className="ttl">{readout.title}</span>
    {readout.values.map((value) => (
      <span className="fig" key={value.key}>
        {value.label === '' ? null : <span className="lbl">{value.label}</span>}
        <span {...(value.colour === undefined ? {} : { style: { color: value.colour } })}>
          {value.value}
        </span>
      </span>
    ))}
  </div>
);
