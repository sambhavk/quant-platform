/**
 * Which session the pointer is over, for a chart drawn as inline SVG (S-12).
 *
 * The chart knows where its plot area is; this knows what a position inside
 * it means. A fraction rather than a pixel, so the mapping holds whatever
 * size the SVG is scaled to, and an index rather than a date, because the
 * aligned axis of a comparison may be ordinals and not dates at all.
 */
import { useState } from 'react';

const FIRST_INDEX = 0;
const LAST_OFFSET = 1;
const START_FRACTION = 0;
const END_FRACTION = 1;

export interface ChartCrosshair {
  hoveredIndex: number | null;
  follow: (fraction: number) => void;
  clear: () => void;
}

export const useChartCrosshair = (pointCount: number): ChartCrosshair => {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  return {
    hoveredIndex: hoveredIndex === null || hoveredIndex >= pointCount ? null : hoveredIndex,
    follow: (fraction: number) => {
      if (pointCount <= FIRST_INDEX) return;
      const clamped = Math.min(Math.max(fraction, START_FRACTION), END_FRACTION);
      setHoveredIndex(Math.round(clamped * (pointCount - LAST_OFFSET)));
    },
    clear: () => {
      setHoveredIndex(null);
    },
  };
};
