/**
 * The design's colours as a canvas can use them (S-12.1).
 *
 * Every other surface on the platform writes `var(--signal)` and lets the
 * stylesheet answer. A canvas chart cannot: it is handed strings and paints
 * them. So the custom properties are resolved against the document once, and
 * again whenever the colour scheme changes, which is the only way the theme
 * moves - the design follows the system and is never toggled in the app.
 */
import { useEffect, useMemo, useState } from 'react';
import { CHART_COLOUR_VARIABLES, UNRESOLVED_COLOUR } from '@/constants/plot';

const DARK_SCHEME_QUERY = '(prefers-color-scheme: dark)';

type ChartColourRole = keyof typeof CHART_COLOUR_VARIABLES;

export type ChartPalette = Record<ChartColourRole, string> & {
  /** One layer's own colour, which the roles above cannot know in advance. */
  resolve: (variableName: string) => string;
};

const readVariable = (variableName: string): string => {
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(variableName)
    .trim();
  return value === '' ? UNRESOLVED_COLOUR : value;
};

const readRoles = (): Record<ChartColourRole, string> => ({
  background: readVariable(CHART_COLOUR_VARIABLES.background),
  text: readVariable(CHART_COLOUR_VARIABLES.text),
  grid: readVariable(CHART_COLOUR_VARIABLES.grid),
  border: readVariable(CHART_COLOUR_VARIABLES.border),
  rising: readVariable(CHART_COLOUR_VARIABLES.rising),
  falling: readVariable(CHART_COLOUR_VARIABLES.falling),
});

export const useChartPalette = (): ChartPalette => {
  const [roles, setRoles] = useState(readRoles);

  useEffect(() => {
    const scheme = window.matchMedia(DARK_SCHEME_QUERY);
    const reread = () => {
      setRoles(readRoles());
    };
    scheme.addEventListener('change', reread);
    return () => {
      scheme.removeEventListener('change', reread);
    };
  }, []);

  /** A new object only when the scheme moved, so the chart redraws then and not on every render. */
  return useMemo(() => ({ ...roles, resolve: readVariable }), [roles]);
};
