/**
 * AC-ext-5 (R-18): an entry the frontend has never seen is selectable, and one
 * control renders per parameter the entry declares.
 *
 * Nothing in the test names a key the frontend knows: the catalog answer is
 * the only source, which is what makes registering an implementation on the
 * backend a backend-only change.
 */
import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { renderScreen } from '@/test/render-screen';
import { CatalogSelect } from '@/components/catalog-select';
import { ParameterControl } from '@/components/parameter-control';
import { PARAMETER_KIND_FLOAT } from '@/constants/config';
import { listCatalog } from '@/services/catalog-service';
import type { CatalogEntry, Page } from '@/types/domain';

vi.mock('@/services/catalog-service', () => ({ listCatalog: vi.fn() }));

const UNSEEN_ENTRY: CatalogEntry = {
  key: 'kelly_fraction',
  label: 'Kelly fraction',
  parameters: [
    {
      name: 'confidence',
      label: 'Confidence',
      kind: PARAMETER_KIND_FLOAT,
      default: 0.5,
      minimum: 0,
      maximum: 1,
    },
  ],
  extra: {},
};

const pageOf = (entry: CatalogEntry): Page<CatalogEntry> => ({
  items: [entry],
  total: 1,
  limit: 50,
  offset: 0,
});

const SIZER_LABEL = 'Position sizer';

describe('a catalog select', () => {
  it('offers an entry the frontend has never seen and renders its parameters', async () => {
    vi.mocked(listCatalog).mockResolvedValue(pageOf(UNSEEN_ENTRY));
    renderScreen(
      <>
        <CatalogSelect
          catalog="position-sizers"
          value={UNSEEN_ENTRY.key}
          onChange={vi.fn()}
          label={SIZER_LABEL}
        />
        {UNSEEN_ENTRY.parameters.map((spec) => (
          <ParameterControl
            key={spec.name}
            spec={spec}
            value={spec.default}
            isModified={false}
            onChange={vi.fn()}
            onReset={vi.fn()}
          />
        ))}
      </>,
    );

    const option = await screen.findByRole('option', { name: UNSEEN_ENTRY.label });
    expect(option).toBeInTheDocument();
    expect(screen.getByLabelText(SIZER_LABEL)).toHaveValue(UNSEEN_ENTRY.key);

    const first = UNSEEN_ENTRY.parameters[0];
    expect(first).toBeDefined();
    const control = screen.getByLabelText(first?.label ?? '');
    expect(control).toHaveValue(Number(first?.default));
    expect(control).toHaveAttribute('max', String(first?.maximum));
  });

  it('adopts the one registered entry when nothing is chosen yet', async () => {
    vi.mocked(listCatalog).mockResolvedValue(pageOf(UNSEEN_ENTRY));
    const onChange = vi.fn();
    renderScreen(
      <CatalogSelect
        catalog="position-sizers"
        value=""
        onChange={onChange}
        label={SIZER_LABEL}
      />,
    );
    await screen.findByRole('option', { name: UNSEEN_ENTRY.label });
    expect(onChange).toHaveBeenCalledWith(UNSEEN_ENTRY.key);
  });
});
