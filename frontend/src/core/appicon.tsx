import { S } from './state';

// 2.6j (Jerem, 22 December 2026, 18:43): "add and automaticaly resize the application icons (jpeg, png for Ansible, awx , terraform, posgresql".
// IT Factory ships no logo: an icon is a picture an admin chose, else the initials of the name.
export const SIDE = 128;
const MOST = 10 * 1024 * 1024; // the picture as it is chosen
const TINTS = ['#e3e9ff', '#e0f3e8', '#fff0c2', '#f3e6fb', '#dff1f7', '#fde8e6'],
  INKS = ['#1c3bb8', '#14532d', '#5c3d00', '#5b2182', '#0f4c5c', '#7a0f15'];

/** AWX stays AWX, Argo CD is AC, GitLab is Gi. */
export function initials(name: string): string {
  const w = name
    .replace(/\(.*?\)/g, ' ')
    .split(/[\s,./_-]+/)
    .filter(Boolean);
  if (!w.length) return '?';
  if (/^[A-Z0-9]{2,3}$/.test(w[0])) return w[0];
  return w.length > 1 ? (w[0][0] + w[1][0]).toUpperCase() : w[0].slice(0, 2);
}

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

type Box = { x: number; y: number; w: number; h: number };
/** Where the drawing is, without the empty border around it: transparent, or almost white. A tile of another colour stays whole. */
export function inside(d: Uint8ClampedArray, w: number, h: number): Box {
  const at = (x: number, y: number) => (y * w + x) * 4,
    empty = (i: number) => d[i + 3] < 16 || (d[i] > 243 && d[i + 1] > 243 && d[i + 2] > 243);
  let l = w,
    t = h,
    r = -1,
    b = -1;
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++)
      if (!empty(at(x, y))) {
        if (x < l) l = x;
        if (x > r) r = x;
        if (y < t) t = y;
        if (y > b) b = y;
      }
  return r < 0 ? { x: 0, y: 0, w, h } : { x: l, y: t, w: r - l + 1, h: b - t + 1 };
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

/** Which icon a file is for, from its name: awx.png, Ansible-logo.jpg, postgresql_elephant.webp. */
export function guess(file: string, all: { key: string; label: string }[]): string {
  const flat = (t: string) => t.toLowerCase().replace(/[^a-z0-9]/g, ''),
    n = flat(file.replace(/\.[^.]+$/, '')),
    also: Record<string, string> = {
      postgres: 'postgresql',
      pgsql: 'postgresql',
      tofu: 'opentofu',
      argo: 'argocd',
      openbao: 'vault',
      forgejo: 'gitea',
      kubernetes: 'kubectl',
      k8s: 'kubectl',
      mssql: 'sqlserver',
    };
  const names = all.flatMap((x) => [flat(x.key), flat(x.label)].map((t) => [t, x.key] as const)).concat(Object.entries(also).filter(([, k]) => all.some((x) => x.key === k)));
  return names.filter(([t]) => t.length > 1 && n.includes(t)).sort((a, b) => b[0].length - a[0].length)[0]?.[1] || '';
}
