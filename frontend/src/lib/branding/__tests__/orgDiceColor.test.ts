import {
  DEFAULT_D20_FACE_FILLS,
  d20SvgDataUrl,
  getD20FaceFills,
} from '../orgDiceColor';

describe('orgDiceColor', () => {
  it('returns platform blue fills when seed is absent', () => {
    expect(getD20FaceFills()).toEqual([...DEFAULT_D20_FACE_FILLS]);
    expect(getD20FaceFills(null)).toEqual([...DEFAULT_D20_FACE_FILLS]);
    expect(getD20FaceFills(undefined)).toEqual([...DEFAULT_D20_FACE_FILLS]);
  });

  it('returns stable fills for the same org id', () => {
    const a = getD20FaceFills('org-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa');
    const b = getD20FaceFills('org-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa');
    expect(a).toEqual(b);
    expect(a).not.toEqual([...DEFAULT_D20_FACE_FILLS]);
  });

  it('returns different fills for ids that map to different hues', () => {
    let idA = '';
    let idB = '';
    for (let i = 0; i < 200; i += 1) {
      const candidateA = `org-distinct-a-${i}`;
      const candidateB = `org-distinct-b-${i}`;
      const fillsA = getD20FaceFills(candidateA);
      const fillsB = getD20FaceFills(candidateB);
      if (fillsA[0] !== fillsB[0]) {
        idA = candidateA;
        idB = candidateB;
        break;
      }
    }
    expect(idA).not.toBe('');
    expect(getD20FaceFills(idA)[0]).not.toBe(getD20FaceFills(idB)[0]);
  });

  it('builds a data-url SVG containing org fill colours', () => {
    const seed = 'org-favicon-test-id';
    const url = d20SvgDataUrl(seed);
    expect(url.startsWith('data:image/svg+xml,')).toBe(true);
    const decoded = decodeURIComponent(url.replace('data:image/svg+xml,', ''));
    expect(decoded).toContain(getD20FaceFills(seed)[0]);
  });
});