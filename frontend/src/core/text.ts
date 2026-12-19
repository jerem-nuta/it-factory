import { S } from './state';
export interface TextLook {
  font?: string;
  size?: number | string;
}

// ---------- Text size and font, for each person: a font (Onest, Atkinson Hyperlegible, the computer's own, fixed-width) and a size.
// Kept with the person (prefs.text), the default of everyone set by an admin (setting text). The size enlarges the whole page, so nothing overlaps.
export const TEXT_FONTS = [
  ['onest', 'Onest', "'Onest', 'Segoe UI', sans-serif", 'The font of IT Factory.'],
  [
    'atkinson',
    'Atkinson Hyperlegible',
    "'Atkinson Hyperlegible', 'Segoe UI', sans-serif",
    'Made by the Braille Institute to be easy to read with low vision: letters that look alike are drawn apart.',
  ],
  ['system', 'The font of your computer', "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif", 'Segoe UI on Windows, San Francisco on a Mac.'],
  ['mono', 'JetBrains Mono', "'JetBrains Mono', Consolas, monospace", 'Every letter the same width, as in a terminal.'],
];

export const TEXT_SIZES = [90, 100, 112, 125, 150];

export const textOf = (o?: TextLook | null): { font: string; size: number } => {
  const f = TEXT_FONTS.some((x) => x[0] === o?.font) ? (o?.font as string) : 'onest',
    z = TEXT_SIZES.includes(+(o?.size ?? 0)) ? +(o?.size ?? 0) : 100;
  return { font: f as any, size: z };
};

export const TEXT: { tried: TextLook | null } = { tried: null };
// what the Text page shows before it is saved
export function applyText() {
  if (typeof document === 'undefined') return;
  const t = textOf(TEXT.tried || (S.prefs && S.prefs.text) || S.textDef),
    el = document.documentElement,
    f = TEXT_FONTS.find((x) => x[0] === t.font);
  if (t.font === 'onest') {
    delete el.dataset.font;
    el.style.removeProperty('--ufont');
  } else {
    el.dataset.font = t.font;
    el.style.setProperty('--ufont', f![2]);
  }
  const z = t.size === 100 ? '' : String(t.size / 100);
  if (document.body && document.body.style.zoom !== z) document.body.style.zoom = z;
}
