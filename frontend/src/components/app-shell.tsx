/**
 * The fixed left rail and the working surface (S-12).
 *
 * The rail doubles as the product pipeline - research now, paper and live
 * later - so the two phases that do not exist yet are shown as dormant rather
 * than hidden: what the platform will be is part of reading what it is.
 */
import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import { COPY } from '@/constants/copy';
import { ROUTES } from '@/constants/routes';
import { HostStatus } from './host-status';

interface AppShellProps {
  children: ReactNode;
}

interface RailLink {
  to: string;
  label: string;
}

/**
 * The ticker plot is deliberately absent: it is a view of one ticker, reached
 * from that ticker's Plot button, and a rail entry led to a screen that could
 * only ask which ticker you meant.
 */
const RESEARCH_LINKS: readonly RailLink[] = [
  { to: ROUTES.tickers, label: COPY.shell.tickers },
  { to: ROUTES.indicators, label: COPY.shell.indicators },
  { to: ROUTES.strategies, label: COPY.shell.strategies },
];

const BACKTEST_LINKS: readonly RailLink[] = [
  { to: ROUTES.runs, label: COPY.shell.runs },
  { to: ROUTES.compare, label: COPY.shell.compare },
  { to: ROUTES.system, label: COPY.shell.system },
];

const navClass = ({ isActive }: { isActive: boolean }) => (isActive ? 'on' : undefined);

const Stage = ({
  title,
  phase,
  links,
}: {
  title: string;
  phase: string;
  links: readonly RailLink[];
}) => (
  <div className="stage">
    <p>
      {title} <em>{phase}</em>
    </p>
    <div className="nav">
      {links.map((link) => (
        <NavLink key={link.to} to={link.to} className={navClass}>
          {link.label}
        </NavLink>
      ))}
    </div>
  </div>
);

const DormantStage = ({ title, phase }: { title: string; phase: string }) => (
  <div className="stage dormant">
    <p>
      {title} <em>{phase}</em>
    </p>
    <div className="nav">
      <span className="muted">{COPY.shell.notBuilt}</span>
    </div>
  </div>
);

export const AppShell = ({ children }: AppShellProps) => (
  <div className="shell">
    <nav className="rail" aria-label={COPY.shell.sections}>
      <div className="wordmark">
        <b>{COPY.shell.wordmark}</b>
        <span>{COPY.shell.version}</span>
      </div>
      <HostStatus />
      <div className="stages">
        <Stage title={COPY.shell.research} phase={COPY.shell.phaseOne} links={RESEARCH_LINKS} />
        <Stage title={COPY.shell.backtest} phase={COPY.shell.phaseOne} links={BACKTEST_LINKS} />
        <DormantStage title={COPY.shell.paper} phase={COPY.shell.phaseTwo} />
        <DormantStage title={COPY.shell.live} phase={COPY.shell.phaseThree} />
      </div>
    </nav>
    <main className="main">{children}</main>
  </div>
);
