/** Visible faces of a vertex-up icosahedron (d20), back to front. No numerals. */
export const D20_FACE_POINTS = [
  '50.0,94.0 50.0,82.5 10.6,73.6',
  '50.0,94.0 89.4,73.6 50.0,82.5',
  '10.6,73.6 25.7,40.7 10.6,26.4',
  '74.3,40.7 89.4,73.6 89.4,26.4',
  '10.6,26.4 25.7,40.7 50.0,6.0',
  '74.3,40.7 89.4,26.4 50.0,6.0',
  '50.0,82.5 25.7,40.7 10.6,73.6',
  '50.0,82.5 89.4,73.6 74.3,40.7',
  '74.3,40.7 50.0,6.0 25.7,40.7',
  '50.0,82.5 74.3,40.7 25.7,40.7',
] as const;

/** Platform-default blue fills (one per face). */
export const DEFAULT_D20_FACE_FILLS: readonly string[] = [
  '#2a65e5',
  '#2a65e5',
  '#3273ed',
  '#3273ed',
  '#377bf2',
  '#377bf2',
  '#5f9df8',
  '#5f9df8',
  '#74aefa',
  '#91c3fc',
];

/** Shade steps taken from the default blue die (hue-independent S/L). */
const D20_SHADE_LEVELS: { s: number; l: number }[] = [
  { s: 78, l: 53 },
  { s: 83, l: 56 },
  { s: 87, l: 58 },
  { s: 92, l: 67 },
  { s: 93, l: 72 },
  { s: 95, l: 78 },
];

/** Which shade level each face uses (matches DEFAULT_D20_FACE_FILLS). */
const FACE_SHADE_INDEX = [0, 0, 1, 1, 2, 2, 3, 3, 4, 5];

/** Twelve hues spaced for distinct org marks at a glance. */
const ORG_DICE_HUES = [12, 34, 55, 95, 145, 175, 210, 265, 295, 330, 50, 120] as const;

function hashOrgId(seed: string): number {
  let h = 0;
  for (let i = 0; i < seed.length; i += 1) {
    h = Math.imul(31, h) + seed.charCodeAt(i);
    h |= 0;
  }
  return Math.abs(h);
}

function hslToHex(h: number, s: number, l: number): string {
  const sNorm = s / 100;
  const lNorm = l / 100;
  const c = (1 - Math.abs(2 * lNorm - 1)) * sNorm;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = lNorm - c / 2;
  let r = 0;
  let g = 0;
  let b = 0;
  if (h < 60) {
    r = c;
    g = x;
  } else if (h < 120) {
    r = x;
    g = c;
  } else if (h < 180) {
    g = c;
    b = x;
  } else if (h < 240) {
    g = x;
    b = c;
  } else if (h < 300) {
    r = x;
    b = c;
  } else {
    r = c;
    b = x;
  }
  const toByte = (v: number) => Math.round((v + m) * 255)
    .toString(16)
    .padStart(2, '0');
  return `#${toByte(r)}${toByte(g)}${toByte(b)}`;
}

function fillsForHue(hue: number): string[] {
  return FACE_SHADE_INDEX.map((shadeIdx) => {
    const { s, l } = D20_SHADE_LEVELS[shadeIdx];
    return hslToHex(hue, s, l);
  });
}

/** Stable face fill colours for an org id, or platform blue when seed is absent. */
export function getD20FaceFills(seed?: string | null): string[] {
  if (!seed) {
    return [...DEFAULT_D20_FACE_FILLS];
  }
  const hue = ORG_DICE_HUES[hashOrgId(seed) % ORG_DICE_HUES.length];
  return fillsForHue(hue);
}

export function getD20Faces(seed?: string | null): { fill: string; points: string }[] {
  const fills = getD20FaceFills(seed);
  return D20_FACE_POINTS.map((points, i) => ({ fill: fills[i], points }));
}

/** Inline SVG as a data URL (e.g. tab favicon when org has no custom icon). */
export function d20SvgDataUrl(seed?: string | null): string {
  const faces = getD20Faces(seed);
  const polygons = faces
    .map((f) => `<polygon fill="${f.fill}" points="${f.points}"/>`)
    .join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><g stroke="#0f172a" stroke-width="1.6" stroke-linejoin="round">${polygons}</g></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}