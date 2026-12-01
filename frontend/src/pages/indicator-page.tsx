/**
 * Indicator detail (s-indicator, S-12.4, S-25.2 G-1, R-6).
 *
 * The screen reads what an indicator means, what its active configuration is,
 * and who is pinned to which version. Its one write is "save as a new
 * version": a configuration is immutable, so a parameter change never edits
 * the version a strategy was built against.
 *
 * The body is keyed on the indicator key, because react-router reuses the
 * component instance across `:indicatorKey` and a draft must not follow the
 * person from one indicator to the next.
 */
import { useParams } from 'react-router-dom';
import { IndicatorDetailView } from '@/components/indicator-detail-view';

export const IndicatorPage = () => {
  const { indicatorKey = '' } = useParams<{ indicatorKey: string }>();

  return (
    <section className="screen">
      <IndicatorDetailView key={indicatorKey} indicatorKey={indicatorKey} />
    </section>
  );
};
