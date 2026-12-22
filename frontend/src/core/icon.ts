// 2.6j: what an icon needs that is only words and pixels (test/icon.test.mjs); the picture itself is in appicon.tsx.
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
