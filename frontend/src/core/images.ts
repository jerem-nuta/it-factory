// 2.7b: what /api/library/images and /api/admin/library/registry say (itfactory/routes/registry.py).
export interface ImgLoad {
  id?: string;
  v?: string;
  where?: string;
  st?: 'running' | 'done' | 'failed' | 'stopped';
  at?: string;
  end?: string;
  name?: string;
  why?: string;
  gone?: boolean;
  lines?: string[];
  n?: number;
  all?: number;
  steps?: { t: string; st: '' | 'run' | 'ok' | 'bad'; say: string; sec: number | null }[];
}
export interface ImgVersion {
  v: string;
  to: string;
  where: string;
  parts: string[];
  n: number;
  size: number;
  at: string;
  by: string;
  ok: boolean;
  used: string[];
}
export interface Images {
  on: boolean;
  address: string;
  may: { see: boolean; load: boolean; copy: boolean; folders: string[]; del: string[]; boss: boolean };
  hub: { on: boolean; user: string; ok: boolean; at: string };
  folders: string[];
  disk: { total: number; free: number; used: number };
  why: string;
  versions: ImgVersion[];
  images: { name: string; tags: string[]; size: number; from: string; used: string[]; del: boolean }[];
  teams: { folder: string; user: string }[];
  used: string[];
  load: ImgLoad;
  bundles: { id: string; name: string; v: string; size: number; by: string; at: string }[];
  parts: { key: string; label: string; more: string }[];
  room: number;
  others: { id: string; name: string; host: string; project: string }[];
}
export type Lv = 'ok' | 'look' | 'bad';
export interface CheckLine {
  lv: Lv;
  t: string;
  more: string;
}
export interface ImgCheck {
  v: string;
  name: string;
  size: number;
  parts: string[];
  lines: CheckLine[];
  ok: boolean;
  where: string;
}
export interface RegRight {
  group: string;
  folder: string;
  load?: boolean;
  del?: boolean;
}
export interface RegOther {
  id: string;
  name: string;
  host: string;
  project: string;
  push: string;
  pull: string;
  pushName?: string;
  pullName?: string;
}
export interface RegAdmin {
  on: boolean;
  address: string;
  disk: { total: number; free: number; used: number };
  works: { ok?: boolean; why?: string; at?: string };
  hub: { user: string; registry: boolean; clusters: boolean; server: boolean; at: string; ok: boolean };
  folders: string[];
  rbac: RegRight[];
  others: RegOther[];
  accounts: { name: string; may: string; for: string }[];
  used: string[];
  maint: boolean;
  runs: boolean;
}

/** 11 min, 40 s: how long a step took. */
export const took = (sec: number | null): string => (sec === null ? '' : sec >= 60 ? `${Math.round(sec / 60)} min` : `${sec} s`);

/** The commands to send an image to the folder of a team. */
export const pushLines = (address: string, folder: string, user: string): string =>
  [`docker login ${address} --username ${user}`, `docker tag web:1.0 ${address}/${folder}/web:1.0`, `docker push ${address}/${folder}/web:1.0`].join('\n');
