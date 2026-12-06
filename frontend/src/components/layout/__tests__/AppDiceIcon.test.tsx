import { render } from '@testing-library/react';
import { getD20FaceFills } from '@/lib/branding/orgDiceColor';
import { AppDiceIcon } from '../AppDiceIcon';

describe('AppDiceIcon', () => {
  it('renders a 40×40 SVG d20 mark without numerals', () => {
    const { container } = render(<AppDiceIcon />);
    const svg = container.querySelector('svg');
    expect(svg).toHaveAttribute('width', '40');
    expect(svg).toHaveAttribute('height', '40');
    expect(svg).toHaveClass('h-10', 'w-10');
    expect(container.querySelectorAll('polygon')).toHaveLength(10);
    expect(container.textContent?.trim()).toBe('');
  });

  it('applies seeded face fills when org id is provided', () => {
    const seed = 'org-icon-render-test';
    const { container } = render(<AppDiceIcon seed={seed} />);
    const fills = getD20FaceFills(seed);
    const polygons = container.querySelectorAll('polygon');
    polygons.forEach((poly, i) => {
      expect(poly.getAttribute('fill')).toBe(fills[i]);
    });
  });
});