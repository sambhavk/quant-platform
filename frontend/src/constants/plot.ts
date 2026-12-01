/**
 * How a plot layer is coloured and which axis it reads on (S-12).
 *
 * The palette is the design's own plot ramp, applied in registry order so a
 * layer keeps its colour between visits. Which axis a layer belongs on is the
 * indicator's own `plot_axis`, never a guess here.
 */
export const PLOT_COLOURS = [
  'var(--signal)',
  'var(--plot2)',
  'var(--plot3)',
  'var(--seal)',
  'var(--warn)',
  'var(--held)',
] as const;

export const PRICE_COLOUR = 'var(--ink)';

/** A benchmark curve is drawn quietly: it is the thing being beaten, not read. */
export const BENCHMARK_COLOUR = 'var(--muted)';
export const PRICE_LAYER_KEY = 'close';
export const CLOSE_COLUMN = 'close';

/** The axis an indicator declares, as the backend's own vocabulary. */
export const PLOT_AXIS_PRICE = 'price';
export const PLOT_AXIS_OSCILLATOR = 'oscillator';

export const colourFor = (index: number): string =>
  PLOT_COLOURS[index % PLOT_COLOURS.length] ?? PRICE_COLOUR;
