import { initials, inside } from './icon';
import { S } from './state';

// 2.6j (Jerem, 22 December 2026, 18:43): "add and automaticaly resize the application icons (jpeg, png for Ansible, awx , terraform, posgresql".
// IT Factory ships no logo: an icon is a picture an admin chose, else the initials of the name.
export const SIDE = 128;
const MOST = 10 * 1024 * 1024; // the picture as it is chosen
const TINTS = ['#e3e9ff', '#e0f3e8', '#fff0c2', '#f3e6fb', '#dff1f7', '#fde8e6'],
  INKS = ['#1c3bb8', '#14532d', '#5c3d00', '#5b2182', '#0f4c5c', '#7a0f15'];

/** The icon of a tool, a database or a product: beside its name, so it says nothing to a screen reader. */
export function AppIcon({ of, name, size = 40 }: { of: string | string[]; name: string; size?: number }) {
  const key = (Array.isArray(of) ? of : [of]).find((k) => S.icons?.[k]),
    n = [...name].reduce((a, c) => a + c.charCodeAt(0), 0) % TINTS.length,
    box = { width: size, height: size, borderRadius: Math.round(size / 4), flex: 'none' as const };
  if (key) return <img src={`/api/icon/${key}?v=${S.icons[key]}`} alt="" width={size} height={size} style={{ ...box, borderRadius: Math.round(size / 12), objectFit: 'contain' }} />;
  const t = initials(name);
  return (
    <span aria-hidden className="row middle centered" style={{ ...box, background: TINTS[n], color: INKS[n], fontWeight: 700, fontSize: Math.round(size * (t.length > 2 ? 0.34 : 0.42)) }}>
      {t}
    </span>
  );
}

const canvas = (w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] => {
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(w));
  c.height = Math.max(1, Math.round(h));
  const x = c.getContext('2d', { willReadFrequently: true });
  if (!x) throw Error('This browser cannot resize a picture.');
  x.imageSmoothingQuality = 'high';
  return [c, x];
};

export interface Small {
  png: Blob;
  url: string; // to show it before it is sent
  was: string; // 1200 × 600
  note: string;
}
/** A picture of any size, as an icon: turned as the camera held it, without its empty border, SIDE by SIDE, PNG. All in this browser. */
export async function shrink(file: File): Promise<Small> {
  if (!/^image\/(png|jpeg|webp)$/.test(file.type)) throw Error(`${file.name}: choose a PNG, a JPEG or a WebP. An SVG can carry a script: export it as a PNG first.`);
  if (file.size > MOST) throw Error(`${file.name} is larger than 10 MB.`);
  const pic = await createImageBitmap(file, { imageOrientation: 'from-image' }).catch(() => {
    throw Error(`${file.name} is not a picture this browser can read.`);
  });
  const fit = Math.min(1, 1600 / Math.max(pic.width, pic.height));
  const [c, x] = canvas(pic.width * fit, pic.height * fit);
  x.drawImage(pic, 0, 0, c.width, c.height);
  const was = `${pic.width} × ${pic.height}`;
  pic.close();
  let at = inside(x.getImageData(0, 0, c.width, c.height).data, c.width, c.height),
    from = c;
  const wide = Math.max(at.w, at.h) / Math.min(at.w, at.h),
    tiny = Math.max(at.w, at.h) < SIDE / 2;
  while (Math.max(at.w, at.h) > SIDE * 2) {
    const [half, y] = canvas(at.w / 2, at.h / 2); // by halves: thin lines stay
    y.drawImage(from, at.x, at.y, at.w, at.h, 0, 0, half.width, half.height);
    from = half;
    at = { x: 0, y: 0, w: half.width, h: half.height };
  }
  const k = SIDE / Math.max(at.w, at.h),
    [out, z] = canvas(SIDE, SIDE);
  z.drawImage(from, at.x, at.y, at.w, at.h, (SIDE - at.w * k) / 2, (SIDE - at.h * k) / 2, at.w * k, at.h * k);
  const png = await new Promise<Blob | null>((ok) => out.toBlob(ok, 'image/png'));
  if (!png) throw Error('This browser cannot make the icon.');
  return {
    png,
    url: out.toDataURL('image/png'),
    was,
    note: wide > 2.4 ? 'A wide logo: a square one reads better at this size.' : tiny ? 'A small picture: it may look blurred.' : '',
  };
}
