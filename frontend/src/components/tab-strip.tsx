/**
 * The tab control every tabbed screen uses (S-12).
 *
 * It renders the tablist only, never the panes: a pane's content belongs to
 * the screen. The two id helpers are exported beside it so the screen's
 * `role="tabpanel"` and this strip's `aria-controls` cannot drift apart.
 */
export interface TabDefinition {
  id: string;
  label: string;
  badge?: string;
}

interface TabStripProps {
  tabs: readonly TabDefinition[];
  activeId: string;
  onSelect: (tabId: string) => void;
  label: string;
}

export const tabButtonId = (tabId: string): string => `${tabId}-tab`;

export const tabPanelId = (tabId: string): string => `${tabId}-panel`;

export const TabStrip = ({ tabs, activeId, onSelect, label }: TabStripProps) => (
  <div className="tabbar">
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          className="tab"
          role="tab"
          id={tabButtonId(tab.id)}
          aria-selected={tab.id === activeId}
          aria-controls={tabPanelId(tab.id)}
          {...(tab.badge === undefined ? {} : { 'aria-label': `${tab.label}, ${tab.badge}` })}
          onClick={() => {
            onSelect(tab.id);
          }}
        >
          {tab.label}
          {tab.badge === undefined ? null : <u>{tab.badge}</u>}
        </button>
      ))}
    </div>
  </div>
);
