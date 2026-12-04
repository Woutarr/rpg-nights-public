import { render, screen } from '@testing-library/react';
import { FilterBar, FilterBarActions, FilterField } from '../FilterBar';

describe('FilterBar', () => {
  it('renders with items-end and gap utility classes', () => {
    const { container } = render(
      <FilterBar>
        <span>child</span>
      </FilterBar>
    );
    const bar = container.firstChild as HTMLElement;
    expect(bar.className).toContain('flex');
    expect(bar.className).toContain('flex-wrap');
    expect(bar.className).toContain('items-end');
    expect(bar.className).toContain('gap-3');
    expect(screen.getByText('child')).toBeInTheDocument();
  });
});

describe('FilterBarActions', () => {
  it('renders an invisible label spacer for alignment', () => {
    const { container } = render(
      <FilterBarActions>
        <button type="button">Export</button>
      </FilterBarActions>
    );
    expect(container.querySelector('[aria-hidden="true"]')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Export' })).toBeInTheDocument();
  });
});

describe('FilterField', () => {
  it.each([
    ['search', 'sm:max-w-xs'],
    ['select', 'sm:w-48'],
    ['date', 'sm:w-40'],
    ['short', 'sm:w-44'],
  ] as const)('applies size classes for %s', (size, expected) => {
    const { container } = render(
      <FilterField size={size}>
        <input aria-label="field" />
      </FilterField>
    );
    expect((container.firstChild as HTMLElement).className).toContain(expected);
  });
});