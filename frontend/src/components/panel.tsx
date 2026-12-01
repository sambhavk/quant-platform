/** A titled surface, which is how every screen groups one thing (S-12). */
import type { ReactNode } from 'react';

interface PanelProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
}

export const Panel = ({ title, subtitle, actions, children }: PanelProps) => (
  <div className="panel">
    <header>
      <h2>{title}</h2>
      {subtitle === undefined ? null : <p>{subtitle}</p>}
      {actions}
    </header>
    {children}
  </div>
);
