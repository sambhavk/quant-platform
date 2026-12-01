/** A screen's title, its one explaining sentence, and its actions (S-12). */
import type { ReactNode } from 'react';

interface ScreenHeadProps {
  title: string;
  lead?: string;
  actions?: ReactNode;
}

export const ScreenHead = ({ title, lead, actions }: ScreenHeadProps) => (
  <div className="head">
    <div>
      <h1>{title}</h1>
      {lead === undefined ? null : <p className="sub">{lead}</p>}
    </div>
    {actions === undefined ? null : <div className="acts">{actions}</div>}
  </div>
);
