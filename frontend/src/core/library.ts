// 2.6g: the Software library: what the server answers, and small words the three pages share.
export interface LibProduct {
  key: string;
  label: string;
  group: string;
  about: string;
  kinds: string[];
  note: string;
  who: string[];
  fetch: string[];
  own?: boolean; // 2.7b: added by the lab
  like: string; // 2.6j: a version as this project writes it
}
export interface LibFile {
  id: string;
  product: string;
  version: string;
  kind: string;
  platform: string;
  name: string;
  size: number;
  sha: string;
  state: 'part' | 'checking' | 'kept' | 'retired' | 'refused';
  way: string;
  by: string;
  at: string;
  downloads: number;
  sum: string;
  first: boolean;
  release: string;
  patch: string;
  from: string;
  on: { pc: string; name: string; at: string }[];
  missing: string;
  image: boolean;
  url?: string;
  have?: number;
  parts?: number;
  why?: string;
  ask?: { by: string; name: string } | null;
  used?: string[];
}
export interface LibSet {
  key: string;
  label: string;
  profile: string;
  holds: string;
  note: string;
  systems: { key: string; label: string; ver: string; listed: boolean; says: string }[];
}
export interface LibBuild {
  id: string;
  kit: string;
  engine: string;
  system: string;
  label: string;
  vm: string;
  state: 'running' | 'good' | 'failed' | 'stopped';
  at: string;
  end: string;
  by: string;
  byName: string;
  for: string;
  phase: string;
  why: string;
  seconds: number;
  key: boolean;
  file: string;
}
export interface Lib {
  manage: boolean;
  images?: boolean; // 2.7b: this person sees the container images
  hours: number;
  warn: number;
  disk: { ok: boolean; why: string; total?: number; free?: number; used?: number };
  groups: Record<string, string>;
  distros: string[]; // 2.7b: the families of the view Distributions
  products: LibProduct[];
  files: LibFile[];
  builds: LibBuild[];
  ndb: string;
  sets: LibSet[];
}
export interface LibBuildOne extends LibBuild {
  manage: boolean;
  steps: { k: string; t: string; why: string; sec?: number | null }[];
  cur: string;
  since?: number | null;
  tail: string[];
  log: string;
  disks: Record<string, string[]>;
  os: string;
  cpu: number;
  fp: string;
  user: string;
  after: string;
  packed: string;
  packWhy: string;
  script: string;
  runbook: string;
}
export interface LibKit {
  kit: string;
  system: string;
  label: string;
  name: string;
  engine: string;
  profile: string;
  home: string;
  data: string;
  logs: string;
  server: boolean;
  time: string;
  listed: boolean;
  says: { t: string; ok: boolean; note: string }[];
  file: string;
  script: string;
  steps: { k: string; t: string; why: string; cmd: string }[];
  packs: { id: string; name: string; at: string; size: number }[];
  proxy: string;
  manage: boolean;
}
export interface LibCheck {
  system: string;
  os: string;
  hostname: string;
  cpu: number;
  memory: number;
  gcc: string;
  python: string;
  sudo: string;
  disks: { name: string; size: number; use: 'system' | 'empty' | 'used' }[];
  lines: { s: 'ok' | 'bad' | 'look'; t: string }[];
  ready: boolean;
  busy: boolean;
  says: { t: string; ok: boolean; note: string }[];
  listed: boolean;
  steps: { k: string; t: string; why: string }[];
  plan: { software: string[]; data: string[]; logs: string[] };
}
export interface LibRules {
  disk: { ok: boolean; why: string; total: number; free: number; used: number };
  folder: string;
  hours: number;
  keep: number;
  warn: number;
  proxy: string;
  ndb: string;
  sites: { host: string; for: string }[];
  products: { key: string; label: string; group: string; groups: string[]; note: string }[];
}
/** 2.6j: the versions there are, by major version, and the ones NDB lists. */
export interface LibVersions {
  majors: { v: string; listed: boolean; best: string; tested: string; minors: { v: string; ndb: '' | 'yes' | 'no' | 'major' | 'ask'; on: string[]; set: string[] }[] }[];
  ndb: string;
  note: string;
  err: string;
}
export type LibForm = { form: Record<string, unknown> };

export const size = (n: number): string =>
  n >= 1e12 ? `${(n / 1e12).toFixed(1)} TB` : n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`;
export const gib = (n: number): string => `${Math.round(n / 1024 ** 3)} GB`;
export const time = (s: number): string => (s >= 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s} s`);
export const day = (at: string): string => new Date(at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
export const who = (by: string): string => by.split('@')[0];
export const why = (e: unknown): string => (e instanceof Error ? e.message : String(e));

export const ALERT = { padding: '12px 14px', borderRadius: 12, background: '#fde8e6', color: '#7a0f15', margin: 0 };
export const LOOK = { padding: '12px 14px', borderRadius: 12, background: '#fff4d6', color: '#5c3d00', margin: 0 };
export const GOOD = { padding: '12px 14px', borderRadius: 12, background: '#e0f3e8', color: '#14532d', margin: 0 };
export const CODE = {
  margin: 0,
  padding: '12px 14px',
  borderRadius: 12,
  background: '#101a3a',
  color: '#e8eefc',
  fontSize: 13,
  whiteSpace: 'pre-wrap' as const,
  wordBreak: 'break-word' as const,
  overflowX: 'auto' as const,
};
export const TABLE = { width: '100%', borderCollapse: 'collapse' as const };
export const TH = { textAlign: 'left' as const, padding: '8px 12px', fontSize: 13 },
  TD = { padding: '10px 12px', verticalAlign: 'top' as const };
export const CHIP = (bg: string, ink: string) => ({ display: 'inline-block', alignSelf: 'flex-start', padding: '2px 9px', borderRadius: 7, fontSize: 13, fontWeight: 600, background: bg, color: ink });
export const GREEN = CHIP('#e0f3e8', '#14532d'),
  AMBER = CHIP('#fff0c2', '#5c3d00'),
  RED = CHIP('#fde8e6', '#7a0f15'),
  BLUE = CHIP('var(--pick)', 'var(--ink)');
export const SEG = { display: 'inline-flex', alignSelf: 'flex-start', flexWrap: 'wrap' as const, gap: 2, padding: 3, borderRadius: 12, background: 'var(--soft)', border: '1px solid var(--line)' };
export const SEGB = (on: boolean) => ({ minHeight: 40, padding: '0 14px', border: 0, borderRadius: 9, background: on ? '#ffffff' : 'transparent', fontWeight: on ? 650 : 500, color: 'var(--ink)' });
