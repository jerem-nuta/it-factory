// 2.7b: what IT Factory changes in NKP (itfactory/nkpmake.py): the answers of the server, and the words of the pages.
import type { CheckLine } from './images';
export type Kind = 'nodes' | 'pool' | 'upgrade' | 'cluster' | 'first';
export type KubeSt = 'wait' | 'planned' | 'running' | 'done' | 'failed' | 'refused' | 'cancelled';
export type KubeForm = Record<string, string | number | boolean | undefined>;
export interface KubeLook {
  kind: Kind;
  title: string;
  cluster: string;
  env: string;
  lines: CheckLine[];
  steps: { t: string; more: string }[];
  ok: boolean;
  gate: boolean;
  undo: string;
  cmd?: string;
  objects?: string;
  allow?: string;
}
export interface KubeChange {
  id: string;
  num: string;
  kind: Kind;
  title: string;
  cluster: string;
  env: string;
  st: KubeSt;
  who: string;
  at: string;
  done: string;
  start: string;
  by: string;
  reason: string;
  gate: boolean;
  answer: boolean;
  back: boolean;
}
export interface KubeChangeOne extends KubeChange {
  why: string;
  steps: { t: string; more: string; st: '' | 'run' | 'ok' | 'bad'; say: string; from?: string; to?: string }[];
  undo: string;
  cmd: string;
  lines: string[];
  made: { id?: string; url?: string; said?: string[]; todo?: string[] };
  clean: boolean;
}
export interface KubeLike {
  name: string;
  ws: string;
  pcHost: string;
  pe: string;
  subnet: string;
  image: string;
  project: string;
  ctr: string;
  cp: number;
  cpCpu: number;
  cpMem: number;
  cpDisk: number;
  workers: number;
  wCpu: number;
  wMem: number;
  wDisk: number;
}
export interface KubeChoices {
  to?: string; // an upgrade
  k8s?: string;
  images?: string[];
  why?: string;
  bosses?: { id: string; name: string; nkp: string; ok: boolean; writer: boolean; ws: string[]; like: KubeLike[] }[]; // a new cluster
  pcs?: { id: string; name: string; clusters: { name: string; boxes: string[]; subnets: string[]; projects: string[] }[] }[];
  accounts?: { id: string; name: string }[];
  machines?: { id: string; name: string; pcs: string[]; busy: boolean; job: string }[]; // 2.7d: the machines for nkp that are ready
  envs?: string[];
  registry?: { on: boolean; address: string; versions: Record<string, boolean> };
  others?: { id: string; name: string; versions: Record<string, boolean> }[];
  hub?: boolean;
  programs?: string[];
  first?: boolean;
}
export interface KubeRight {
  group: string;
  cluster: string;
  may: string[];
}
export interface KubeAdminView {
  bosses: {
    id: string;
    name: string;
    nkp: string;
    ok: boolean;
    clusters: string[];
    rows: KubeRight[];
    reader: string;
    readAt: string;
    writer: string;
    has: boolean;
    writerAt: string;
  }[];
  may: Record<string, string>;
  approve: Record<string, boolean>;
  yaml: string;
  cmd: string;
}

export const ST: Record<KubeSt, string> = {
  wait: 'Waits for another person',
  planned: 'Planned',
  running: 'Running',
  done: 'Done',
  failed: 'Stopped',
  refused: 'Refused',
  cancelled: 'Taken back',
};

/** The step a change is at: Step 2 of 3. */
export const stepOf = (steps: { st: string }[]): string => {
  const i = steps.findIndex((s) => s.st !== 'ok');
  return `Step ${i < 0 ? steps.length : i + 1} of ${steps.length}`;
};

/** How long a step took, or takes: 12 min. */
export const lasted = (from?: string, to?: string, now = Date.now()): string => {
  if (!from) return '';
  const s = Math.max(0, Math.round(((to ? Date.parse(to) : now) - Date.parse(from)) / 1000));
  return s >= 60 ? `${Math.round(s / 60)} min` : `${s} s`;
};

/** The form of a new cluster at first: sizes that work for a lab. */
export const FRESH: KubeForm = { cp: 3, cpCpu: 4, cpMem: 16, cpDisk: 80, workers: 4, wCpu: 8, wMem: 32, wDisk: 80, pods: '192.168.0.0/16', services: '10.96.0.0/12', from: 'own' };

// 2.7d: the machines for nkp (Administration, Kubernetes)
export interface BoxLine {
  lv: 'ok' | 'look' | 'bad';
  t: string;
  more: string;
}
export interface BoxRow {
  id: string;
  name: string;
  host: string;
  st: 'new' | 'ready' | 'failed' | 'lost';
  why: string;
  pcs: { id: string; name: string }[];
  busy: boolean;
  job: string;
  free: number;
  disk: number;
  cpu: number;
  mem: number;
  system: string;
  tool: string;
  versions: string[];
  seen: string;
  lines: BoxLine[];
  steps: { t: string; st: '' | 'run' | 'ok' | 'bad'; say: string }[];
  ran: { at: string; t: string; ok: boolean; say: string }[];
}
export interface BoxView {
  rows: BoxRow[];
  pcs: { id: string; name: string }[];
  versions: string[];
  user: string;
  server: boolean;
}
export interface BoxLook {
  system: string;
  name: string;
  sudo: string;
  lines: BoxLine[];
  ok: boolean;
  kit: boolean;
  versions: string[];
}
export interface BoxForm {
  name?: string;
  host?: string;
  port?: number;
  user?: string;
  password?: string;
  key?: string;
  fp?: string;
  pcs?: string[];
  version?: string;
  from?: string;
}

// 2.7d: what the form of a new cluster finds by itself (GET /api/kubernetes/found)
export interface KubeImage {
  name: string;
  nkp: string;
  k8s: string;
  system: string;
  made: string;
  by: 'category' | 'name';
  here: boolean;
  fits: boolean;
}
export interface KubeNet {
  subnet: string;
  why: string;
  free: number;
  of: number;
  api: string;
  lbFrom: string;
  lbTo: string;
  kept: boolean;
  none: string;
  ctr: string;
  project: string;
}
export interface KubeFound {
  versions: { v: string; ok: boolean; why: string }[];
  images: KubeImage[];
  library: { id: string; name: string; system: string; k8s: string; made: string }[];
  why: string;
  pick: string;
  to: { lb: number; subnet: boolean; type: boolean };
  net?: KubeNet;
}
export interface KubeUsual {
  clusters: Record<string, { subnet?: string; from?: string; to?: string; ctr?: string; project?: string }>;
  lb: number;
  subnet: boolean;
  type: boolean;
  pcs?: NonNullable<KubeChoices['pcs']>;
}
