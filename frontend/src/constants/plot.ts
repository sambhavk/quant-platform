/**
 * How a plot layer is coloured and which pane it is drawn in (S-12).
 *
 * The palette is the design's own plot ramp, applied in registry order so a
 * layer keeps its colour between visits. Which pane a layer belongs in is the
 * indicator's own `plot_axis`, never a guess here.
 *
 * Colours are named twice on purpose. A stylesheet reads `var(--signal)`, and
 * a canvas cannot: the chart resolves the custom property itself, so the
 * variable names are the single source and the `var()` forms are derived from
 * them rather than written out a second time.
 */
const PLOT_COLOUR_VARIABLES = [
  '--signal',
  '--plot2',
  '--plot3',
  '--seal',
  '--warn',
  '--held',
] as const;

export const cssVariable = (name: string): string => `var(${name})`;

export const PRICE_COLOUR_VARIABLE = '--ink';
export const PRICE_COLOUR = cssVariable(PRICE_COLOUR_VARIABLE);

/** A benchmark curve is drawn quietly: it is the thing being beaten, not read. */
export const BENCHMARK_COLOUR = cssVariable('--muted');

/** The columns a bar series carries, as the backend names them. */
export const OPEN_COLUMN = 'open';
export const HIGH_COLUMN = 'high';
export const LOW_COLUMN = 'low';
export const CLOSE_COLUMN = 'close';
export const VOLUME_COLUMN = 'volume';

/**
 * The axis an indicator declares, as the backend's own vocabulary. Anything
 * that is not the price axis gets a pane of its own, so `price` is the only
 * value anything here has to recognise.
 */
export const PLOT_AXIS_PRICE = 'price';

/**
 * The custom properties the canvas chart resolves before it can draw. A
 * rising and a falling session are told apart by the design's own live and
 * seal colours, so the chart agrees with every badge on the platform.
 */
export const CHART_COLOUR_VARIABLES = {
  background: '--surface',
  text: '--muted',
  grid: '--rule-soft',
  border: '--rule',
  rising: '--live',
  falling: '--seal',
} as const;

/** What a custom property resolves to when the document has not defined it. */
export const UNRESOLVED_COLOUR = '#808080';

export const colourVariableFor = (index: number): string =>
  PLOT_COLOUR_VARIABLES[index % PLOT_COLOUR_VARIABLES.length] ?? PRICE_COLOUR_VARIABLE;

export const colourFor = (index: number): string => cssVariable(colourVariableFor(index));
