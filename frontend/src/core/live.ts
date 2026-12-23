// 2.7c: live monitoring: what the server answers, and the small words its pages share.
import { AMBER, BLUE, CHIP, GREEN, RED } from './library';

export type Sev = 'crit' | 'warn' | 'info' | '';
export interface LiveSource {
  id: string;
  name: string;
  by: string;
  at: string;
  err: string;
  errAt?: string;
  no: Record<string, string>;
  took?: number | null;
  calls?: number | null;
}
export interface LiveHead {
  on: boolean;
  admin: boolean;
  at: string;
  started: boolean;
  store: number[]; // from how full a storage is a warning, then critical
  sources: LiveSource[];
}
export interface LiveAlert {
  id: string;
  sev: Sev;
  title: string;
  more: string;
  cl: string;
  cluster: string;
  obj: string;
  name: string;
  env: string;
  by: string;
  kind: string;
  first: string;
  ended: string;
  ack: boolean;
  seen: { by: string; at: string } | null;
  mine: boolean;
  many?: number;
  prod?: boolean;
  words?: string;
}
export interface LiveEvent {
  at: string;
  what: string;
  more: string;
  who: string;
  name: string;
  obj: string;
  cluster: string;
  by: string;
  sev: Sev;
}
export interface LiveNow extends LiveHead {
  alerts: LiveAlert[];
  old: LiveAlert[];
  events: LiveEvent[];
  clusters?: { n: number; bad: string[] };
  backups?: LiveCounts;
}
export interface LiveCounts {
  failed: number;
  n: number;
  runs: number;
  waits: number;
}
export interface LiveCluster {
  id: string;
  name: string;
  kind: string;
  env: string;
  nodes: number | null;
  level: 'ok' | 'warn' | 'bad' | '';
  n: number;
  state: string[];
  cpu: number | null;
  mem: number | null;
  lat: number | null;
  iops: number | null;
  sto: number | null;
  used: number | null;
  size: number | null;
  vms: number;
  by: string[];
  at: string;
  alone?: boolean;
}
export type LiveClusters = LiveHead & { rows: LiveCluster[] };
export interface Series {
  f: string[];
  p: (number | null)[][];
}
export type Rules = Record<string, number[]>;
export interface LiveStore {
  name: string;
  type: string;
  vms: number;
  max: number | null;
  used: number | null;
  pct: number | null;
  level: string;
  rf: number | null;
  shared: boolean | null;
  nas: string;
  also: string[];
  ok: boolean;
  from: string;
  disk: number | null;
  full: number | null;
}
export interface LiveRoom {
  sto: number | null;
  used: number | null;
  free: number | null;
  pct: number | null;
  from: string;
  lost?: number;
  phys: { sto: number; used: number; free: number | null; pct: number | null } | null;
}
export interface LiveOne extends LiveHead {
  id: string;
  name: string;
  kind: string;
  env: string;
  state: string[];
  now: Record<string, number>;
  side: Record<string, number> | null;
  reads: { name: string; by: string; at: string }[];
  hosts: { id: string; n: string; cpu: number | null; mem: number | null; lat?: number | null; state: string[]; vms: number }[];
  stores: LiveStore[];
  room: LiveRoom | null;
  full: number | null;
  hours: number;
  series: Series;
  beside: Series | null;
  alerts: LiveAlert[];
  events: LiveEvent[];
  rules: Rules;
  own: Rules;
  vms: number;
}
export interface LiveVm {
  ref: string;
  n: string;
  env: string;
  team: string;
  on: boolean;
  p: string;
  cpus: number | null;
  memory: number | null;
  cluster: string;
  cl: string;
  host: string;
  v: number[] | null;
  by: string;
  big: number | null;
  alert: { sev: Sev; k: string[]; what: string; more: string; first: string } | null;
  last: { what: string; at: string; who: string } | null;
}
export type LiveVms = LiveHead & { n: Record<string, number>; total: number; page: number; rows: LiveVm[] };
export interface Reason {
  k: string;
  what: string;
  now: string | null;
  limit: string;
  yes: boolean;
  over: boolean;
}
export interface LiveVmOne extends LiveHead {
  ref: string;
  n: string;
  env: string;
  team: string;
  owner: string;
  on: boolean;
  cpus: number | null;
  memory: number | null;
  cluster: string;
  cl: string;
  host: string;
  h: string;
  nd: number;
  v: number[] | null;
  by: string;
  hours: number;
  series: Series;
  rules: Rules;
  reasons: Reason[];
  alerts: LiveAlert[];
  slow: string;
  events: LiveEvent[];
  around: { title: string; at: string; sev: Sev; by: string }[];
  same: number;
  backup: { src: string; policy: string; prot: boolean; good: string; comp: string } | null;
  big: number | null;
}
export interface LiveVmNow {
  v: number[] | null;
  disks: { n: string; size: number | null; lat: number; iops: number }[];
  err: string;
  at: string;
  by?: string;
  reasons?: Reason[];
}
export interface LiveJob {
  id: string;
  title: string;
  kind: string;
  vm: string;
  ref: string;
  st: string;
  at: string;
  end: string;
  far: number | null;
  size: number | null;
  policy: string;
  src: string;
}
export interface LiveBackup {
  src: string;
  ref: string;
  n: string;
  env: string;
  policy: string;
  prot: boolean;
  comp: string;
  good: string;
  st: string;
  late: boolean;
  asked: number;
}
export interface LiveTarget {
  id: string;
  n: string;
  kind: string;
  size: number | null;
  used: number | null;
  pct: number | null;
  on: boolean;
  bad: boolean;
  why: string;
  src: string;
  level: Sev;
}
export interface LiveBackups extends LiveHead {
  counts: LiveCounts | null;
  runs: LiveJob[];
  failed: { src: string; ref: string; n: string; env: string; policy: string; good: string; why: string; at: string; late: boolean; asked: number }[];
  vms: LiveBackup[];
  targets: LiveTarget[];
  policies: { n: string; vms: number | null; ok: number | null; src: string }[];
  hycu: { name: string; at: string; ver: string; lic: { end?: string; days?: number | null } }[];
  has: boolean;
}
export type LivePast = LiveHead & { rows: (LiveEvent & { end: string; alert: boolean })[]; total: number; days: number };
export interface LiveAdminRow extends LiveSource {
  on: boolean;
  hycu?: { url: string; acc: string; env: string; way: string; ends: string };
}
export interface LiveSettings {
  on: boolean;
  rules: Rules;
  days: { m: number; h: number };
  backup: Record<string, number>;
  own: string[];
  rows: LiveAdminRow[];
  room: number;
  lines?: string[];
}

// ---------- words

export const pct = (x?: number | null): string => (x === null || x === undefined || x < 0 ? '–' : Math.round(x / 10) + '%');
export const ms = (us?: number | null): string => (us === null || us === undefined || us < 0 ? '–' : us >= 10000 ? Math.round(us / 1000) + ' ms' : (us / 1000).toFixed(1).replace('.0', '') + ' ms');
export const rate = (kb?: number | null): string => (kb === null || kb === undefined || kb < 0 ? '–' : kb >= 1024 ? (kb / 1024).toFixed(kb >= 10240 ? 0 : 1) + ' MB/s' : kb + ' KB/s');
export const room = (b?: number | null): string =>
  b === null || b === undefined ? '–' : b >= 1024 ** 4 ? (b / 1024 ** 4).toFixed(1) + ' TB' : b >= 1024 ** 3 ? Math.round(b / 1024 ** 3) + ' GB' : Math.round(b / 1024 ** 2) + ' MB';
/** The value of a point as people read it: the fields of itfactory/live.py. */
export const show: Record<string, (x?: number | null) => string> = {
  cpu: pct,
  mem: pct,
  sto: pct,
  pct,
  ready: (x) => (x === null || x === undefined || x < 0 ? '–' : (x / 10).toFixed(1).replace('.0', '') + '%'),
  lat: ms,
  iops: (x) => (x === null || x === undefined || x < 0 ? '–' : x.toLocaleString('en-GB')),
  bw: rate,
  net: rate,
  back: (x) => (x === null || x === undefined || x < 0 ? '–' : room(x * 1024 ** 2)),
  drop: (x) => (x === null || x === undefined || x < 0 ? '–' : x + ' a minute'),
};
export const VMF = ['cpu', 'mem', 'lat', 'iops', 'bw', 'net', 'ready', 'back', 'drop'];
/** One number of a VM by its name, or nothing when the source did not say it. */
export const val = (v: number[] | null | undefined, k: string): number | null => (v && v[VMF.indexOf(k)] >= 0 ? v[VMF.indexOf(k)] : null);
export const sevWord: Record<string, string> = { crit: 'Critical', warn: 'Warning', info: 'To know' };
export const SEV: Record<string, ReturnType<typeof CHIP>> = { crit: RED, warn: AMBER, info: BLUE, '': GREEN };
/** Where a number comes from: each source has its colour, and always its name. */
export const FROM: Record<string, ReturnType<typeof CHIP>> = { Prism: CHIP('#e6eaf5', '#26335c'), vCenter: CHIP('#e4f4dc', '#265418'), HYCU: CHIP('#e2f3fd', '#0b4a6f') };
/** The hour today, else the day. */
export const at = (iso: string, now: number = Date.now()): string => {
  const d = new Date(iso);
  return new Date(now).toDateString() === d.toDateString()
    ? d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(now - d.getTime() > 3e10 ? { year: 'numeric' } : {}) });
};
/** How long since then: 23 min, 4 h, 3 days. */
export const since = (iso: string, now: number = Date.now()): string => {
  const m = Math.max(0, Math.round((now - new Date(iso).getTime()) / 6e4));
  return m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 2880 ? Math.round(m / 60) + ' h' : Math.round(m / 1440) + ' days';
};
export const full = (days: number | null): string => (days === null ? '' : days < 1 ? 'full today at this pace' : `full in about ${days} day${days === 1 ? '' : 's'}`);
export const many = (n: number, one: string, more = one + 's'): string => `${n.toLocaleString('en-GB')} ${n === 1 ? one : more}`;
