import { CFG, mainIn, me, uniq } from './state';
import type { Subnet } from './answers';
export interface Cidr {
  lo: number;
  hi: number;
  size: number;
  ok: boolean;
  text: string;
}

// the cluster types offered in Network: the types under the main type Clusters, then Application and Other
export const netKinds = () => {
  const t = CFG.type,
    all = t.all();
  return uniq(
    all
      .filter((k) => mainIn(t, k) === 'Clusters')
      .concat(
        ['Application', 'Other'].filter((k) => all.includes(k)),
        ['Other'],
      ),
  );
};

export const isV4 = (x: string): boolean => /^\d{1,3}(\.\d{1,3}){3}$/.test(x) && x.split('.').every((n) => +n < 256 && String(+n) === n);

export const isV6 = (x: string): boolean => {
  try {
    return x.includes(':') && /^[0-9a-f:.]+$/i.test(x) && !!new URL('http://[' + x + ']/');
  } catch (e) {
    return false;
  }
};

export const isIp = (x: string): boolean => isV4(x) || isV6(x);

export const notIp = (x: string): string => (isIp(x) ? '' : x + ' is not an IP address.');

export const LABEL = '[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?';

export const isName = (x: string): boolean => x.length < 254 && new RegExp('^' + LABEL + '(\\.' + LABEL + ')*$', 'i').test(x) && !/^[0-9.]+$/.test(x);

export const isFqdn = (x: string): boolean => isName(x) && /\..*[a-z]/i.test(x);

export const split = (t: string): string[] => t.split(/[\s,;]+/).filter(Boolean);

export const ip2n = (x: string): number => x.split('.').reduce((t, b) => t * 256 + Number(b), 0);

export const n2ip = (n: number): string => [16777216, 65536, 256, 1].map((k) => Math.floor(n / k) % 256).join('.');

export function cidrOf(t?: string | null): Cidr | null {
  const m = /^(\d+\.\d+\.\d+\.\d+)\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isV4(m[1]) || +m[2] < 16 || +m[2] > 30) return null;
  const size = 2 ** (32 - (m as any)[2]),
    n = ip2n(m[1]),
    lo = Math.floor(n / size) * size;
  return { lo, hi: lo + size - 1, size, ok: n === lo, text: n2ip(lo) + '/' + m[2] };
}

// 'manage', 'take' or null
export const rightOn = (x: Subnet) => x.my;
// decided by the server
export const gName = (k: string): string => k.split('|').slice(1).join('|');

export const RNAME: Record<string, string> = { reserved: 'Reserved', dhcp: 'DHCP', ipam: 'IPAM' };

export function scan(x: Pick<Subnet, 'cidr' | 'scan' | 'ips' | 'ranges' | 'gw'>) {
  // status lookup for one subnet
  const c = cidrOf(x.cidr),
    seen = new Map((x.scan?.results || []).map((r) => [ip2n(r.ip), r])),
    rec = new Map(x.ips.map((i) => [ip2n(i.ip), i])),
    rs = x.ranges.filter((r) => isV4(r.from) && isV4(r.to)).map((r) => ({ ...r, a: ip2n(r.from), b: ip2n(r.to) })),
    gw = isV4(x.gw || '') ? ip2n(x.gw) : -1;
  const at = (n: number) => {
    const i = rec.get(n),
      r = rs.find((k) => n >= k.a && n <= k.b);
    if (n === c!.lo || n === c!.hi) return { t: 'sys', why: n === c!.lo ? 'Network address' : 'Broadcast address' };
    if (i) return { t: i.owner === me() ? 'mine' : 'taken', i, r };
    if (n === gw) return { t: 'sys', why: 'Gateway' };
    if (r) return { t: r.type, r };
    if (seen.has(n)) return { t: 'seen', s: seen.get(n), why: 'in use, found by scan' };
    return { t: 'free' };
  };
  return { c, at };
}

export const usage = (x: Pick<Subnet, 'cidr' | 'scan' | 'ips' | 'ranges' | 'gw'>): Record<string, number> => {
  const { c, at } = scan(x),
    k = { free: 0, mine: 0, taken: 0, seen: 0, reserved: 0, dhcp: 0, ipam: 0, sys: 0 };
  for (let n = c!.lo; n <= c!.hi; n++) (k as any)[at(n).t]++;
  return k;
};

// 2.1: sizes as Prism shows them, in binary units
export const gib = (n?: number | null): string =>
  !n ? '0 GiB' : n >= 1024 ** 4 ? (n / 1024 ** 4).toFixed(1) + ' TiB' : n >= 1024 ** 3 ? Math.round(n / 1024 ** 3) + ' GiB' : Math.round(n / 1024 ** 2) + ' MiB';

export const freeInfo = (x: Pick<Subnet, 'cidr' | 'scan' | 'ips' | 'ranges' | 'gw'>) => {
  const c = cidrOf(x.cidr),
    k = usage(x);
  return { free: k.free + ' of ' + (c!.size - 2), pct: Math.round((1 - k.free / (c!.size - 2)) * 100) + '%' };
};

// Reads quoted cells, commas or semicolons (whichever the first line uses more), and remembers the line of each row.
export function parseCsv(text: string) {
  text = text.replace(/^\uFEFF/, ''); // a byte order mark at the start of a CSV file from Excel
  const first = text.split(/\r?\n/, 1)[0],
    sep = first.split(';').length > first.split(',').length ? ';' : ',';
  const rows: any[] = [];
  let cells: string[] = [],
    cell = '',
    q = false,
    line = 1,
    start = 1;
  const end = () => {
    cells.push(cell);
    if (cells.some((c: any) => c.trim())) rows.push({ cells, line: start });
    cells = [];
    cell = '';
  };
  for (let i = 0; i < text.length; i++) {
    const ch = text.charAt(i);
    if (q) {
      if (ch === '"') {
        if (text.charAt(i + 1) === '"') {
          cell += '"';
          i++;
        } else q = false;
      } else {
        if (ch === '\n') line++;
        cell += ch;
      }
    } else if (ch === '"') q = true;
    else if (ch === sep) {
      cells.push(cell);
      cell = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text.charAt(i + 1) === '\n') i++;
      end();
      line++;
      start = line;
    } else cell += ch;
  }
  if (cell || cells.length) end();
  return { sep, rows };
}

// The cluster, network and switch parts of a component page
export const plainNum = (a: string, b: string): number => a.localeCompare(b, undefined, { numeric: true });
