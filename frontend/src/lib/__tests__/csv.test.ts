import { csvEscape, rowsToCsvContent } from '@/lib/csv';

describe('csv helpers', () => {
  it('escapes quotes and commas', () => {
    expect(csvEscape('a,b')).toBe('"a,b"');
    expect(csvEscape('say "hi"')).toBe('"say ""hi"""');
  });

  it('builds BOM-prefixed content with header', () => {
    const content = rowsToCsvContent(['name'], [['Alice']]);
    expect(content.startsWith('\ufeff')).toBe(true);
    expect(content).toContain('name');
    expect(content).toContain('Alice');
  });
});