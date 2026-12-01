/**
 * The panel one tab controls (S-12).
 *
 * `TabStrip` draws the tabs and points each one's `aria-controls` at a panel
 * id; this is that panel. It stays in the tree while another tab is active -
 * hidden, not unmounted - because a tab whose panel does not exist is a
 * dangling reference for a screen reader, while its content is only rendered
 * when the tab is active so a hidden pane starts no requests of its own.
 */
import type { ReactNode } from 'react';
import { tabButtonId, tabPanelId } from './tab-strip';

interface TabPaneProps {
  tabId: string;
  activeId: string;
  children: ReactNode;
}

export const TabPane = ({ tabId, activeId, children }: TabPaneProps) => (
  <div
    className="tabpane"
    role="tabpanel"
    id={tabPanelId(tabId)}
    aria-labelledby={tabButtonId(tabId)}
    hidden={tabId !== activeId}
  >
    {tabId === activeId ? children : null}
  </div>
);
